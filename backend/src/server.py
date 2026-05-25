from fastapi import FastAPI, UploadFile, File, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
import shutil
import os
import tempfile
import json
import time

# Import the graph pipeline (single entry point)
import graph_pipeline as Graphpipeline  # alias kept for minimal diff
import dictionnary_ticket
import dbtoplastic
import ocr
import pipelinellm
import gpu_residency


app = FastAPI(title="RESSER Quanti API")

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Detect hardware to decide on LLM usage
USE_LLM = ocr.device != "cpu" and pipelinellm.Llama is not None
if not USE_LLM:
    print("WARNING: No GPU detected. Falling back to Regex-based extraction (extract_from_ocr).")

# Initialize mapping table (kept for the confirm endpoint)
mapping_table = dictionnary_ticket.load_from_csv()


@app.on_event("startup")
def _startup_warm_gpu_models() -> None:
    """Warm GPU once per worker (avoids uvicorn --reload parent/child double-load)."""
    if not USE_LLM:
        return
    try:
        if gpu_residency.warm_idle_enabled():
            gpu_residency.warm_idle_gpu_models()
        else:
            print("Pre-loading LLM model...", flush=True)
            pipelinellm.get_llm()
    except Exception as e:
        print(f"Warning: startup GPU warm-up failed: {e}", flush=True)

@app.post("/api/mapping/confirm")
async def confirm_mapping(item_name: str, chain: str, barcode: str):
    """
    Manually confirm a mapping and save it to the CSV.
    Returns the enriched product info for this barcode.
    """
    global mapping_table
    # 1. Save to CSV
    dictionnary_ticket.add_to_table(mapping_table, item_name, chain, barcode)
    dictionnary_ticket.save_to_csv(mapping_table)
    Graphpipeline.invalidate_mapping_cache()  # keep pipeline cache in sync

    # 2. Get enriched info immediately
    is_bulk = barcode.upper() == "VRAC"
    info = dbtoplastic.get_plastic_info(barcode) if not is_bulk else {}
    
    return {
        "status": "success", 
        "message": f"Mapping saved for {item_name}",
        "item_update": {
            "code": barcode if not is_bulk else None,
            "db_name": info.get("product_name") if "error" not in info else ( "VRAC" if is_bulk else None),
            "plastic_info": info if "error" not in info else None,
            "source": "mapping", # User just manually mapped it
            "is_bulk": is_bulk
        }
    }

# Define the expected JSON payload structure from the frontend
class PlasticDataInput(BaseModel):
    barcode: str
    material: str
    weight: float
    units: int = 1

@app.post("/api/plastic/add")
async def add_plastic_data(data: PlasticDataInput, background_tasks: BackgroundTasks):

    # Endpoint for users to manually add plastic data when they deny a proposed product.
    # Writes to the DB dynamically and triggers a background DB dump.

    #Dynamically write into DB
    success = dbtoplastic.add_user_plastic_data(
        barcode=data.barcode, 
        material=data.material, 
        weight=data.weight, 
        units=data.units
    )
    
    if not success:
        raise HTTPException(status_code=400, detail="Failed to update product. Barcode might not exist.")
    
    #Trigger the dump in the background so the user doesn't have to wait
    background_tasks.add_task(dbtoplastic.dump_off_database)
    
    # Optional: Retrieve the updated info to send back to the frontend
    updated_info = dbtoplastic.get_plastic_info(data.barcode)
    
    return {
        "status": "success", 
        "message": "Plastic data added and DB dump initiated.",
        "plastic_info": updated_info
    }

from fastapi import Form
@app.post("/api/product/image")
async def upload_product_image(barcode: str = Form(...), file: UploadFile = File(...)):
    """Upload a custom image for a product that doesn't have a good one on OFF."""
    try:
        project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
        upload_dir = os.path.join(project_root, "backend", "data", "image_to_plastic", "user_uploads")
        os.makedirs(upload_dir, exist_ok=True)
        
        ext = os.path.splitext(file.filename)[1]
        save_path = os.path.join(upload_dir, f"{barcode}{ext}")
        
        with open(save_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
            
        return {"status": "success", "message": "Image saved successfully.", "path": save_path}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to save product image: {str(e)}")

@app.post("/api/upload")
async def upload_file(file: UploadFile = File(...)):
    """
    Endpoint to upload a receipt image (PDF, JPG, PNG).
    Delegates all processing to the LangGraph pipeline.
    Returns a stream of progress updates and finally the extracted data.
    """
    if not file.filename:
        raise HTTPException(status_code=400, detail="No filename provided")

    valid_extensions = {".pdf", ".jpg", ".jpeg", ".png"}
    ext = os.path.splitext(file.filename)[1].lower()
    
    if ext not in valid_extensions:
        raise HTTPException(status_code=400, detail=f"Unsupported file type. Supported: {', '.join(valid_extensions)}")

    with tempfile.NamedTemporaryFile(delete=False, suffix=ext) as tmp_file:
        try:
            shutil.copyfileobj(file.file, tmp_file)
            tmp_path = tmp_file.name
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Failed to save uploaded file: {str(e)}")
        finally:
            file.file.close()

    async def process_receipt():
        try:
            yield json.dumps({"type": "log", "message": "Lancement de la pipeline d'analyse..."}) + "\n"
            t0 = time.time()

            # Human-readable labels for each node
            node_messages = {
                "ocr":              "1/7 Analyse de l'image (OCR)...",
                "clean":            "2/7 Nettoyage du texte OCR...",
                "extract":          "3/7 Extraction & lookup des articles...",
                "clean_post_llm":   "4/7 Nettoyage post-extraction...",
                "mapping_lookup":   "5/7 Recherche dans la base locale...",
                "brand_detection":  "5/7 Détection des marques...",
                "fuzzy_enrich":     "6/7 Recherche floue des produits...",
                "get_plastic_info": "7/7 Récupération des infos plastiques...",
                "barcode_to_plastic": "7/7 Estimation du poids plastique...",
                "image_to_plastic": "7/7 Analyse visuelle du plastique (CV)...",
            }


            # Accumulate the full state from stream events
            accumulated_state = {}

            for event in Graphpipeline.app_graph.stream(
                {
                    "path": tmp_path,
                    "ocr_text": None,
                    "chain": None,
                    "items": [],
                    "stats": {"start_time": time.time()},
                    "error": None,
                    "use_llm": USE_LLM,
                },
            ):
                for node_name, state_update in event.items():
                    # Merge updates into accumulated state
                    accumulated_state.update(state_update)

                    # Send a progress log
                    msg = node_messages.get(node_name, f"Étape {node_name} terminée.")
                    duration = ""
                    stats = state_update.get("stats", {})
                    for key, val in stats.items():
                        if "duration" in key:
                            duration = f" ({val}s)"
                            # No break to get the last added duration

                    print(f"[{time.strftime('%H:%M:%S')}] {node_name} finished{duration}", flush=True)
                    yield json.dumps({"type": "log", "message": f"✓ {msg}{duration}"}) + "\n"
                    
                    # Check for errors
                    if state_update.get("error"):
                        yield json.dumps({"type": "error", "message": state_update["error"]}) + "\n"
                        return

            # Build final result from accumulated state
            items = accumulated_state.get("items", [])
            chain = accumulated_state.get("chain", "unknown")
            total_duration = round(time.time() - t0, 2)

            final_result = {
                "chain": chain,
                "items": [item.to_frontend_dict() for item in items],
                "stats": {
                    **accumulated_state.get("stats", {}),
                    "using_gpu": USE_LLM,
                    "total_duration": total_duration,
                }
            }
            yield json.dumps({"type": "result", "data": final_result}) + "\n"

        except Exception as e:
            yield json.dumps({"type": "error", "message": f"Erreur fatale: {str(e)}"}) + "\n"
        finally:
            gpu_residency.restore_idle_after_pipeline()
            if os.path.exists(tmp_path):
                os.remove(tmp_path)

    return StreamingResponse(process_receipt(), media_type="application/x-ndjson")

if __name__ == "__main__":
    import uvicorn
    # Use 0.0.0.0 for Docker
    uvicorn.run(app, host="0.0.0.0", port=8000)
