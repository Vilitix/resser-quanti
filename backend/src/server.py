from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
import shutil
import os
import tempfile
import json
import time
from typing import List

# Import existing OCR modules
import ocr
import extract_from_ocr
import fuzzy_search
import dbtoplastic

app = FastAPI(title="RESSER Quanti API")

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Allow all origins for development
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

from fastapi.responses import StreamingResponse

@app.post("/api/upload")
async def upload_file(file: UploadFile = File(...)):
    """
    Endpoint to upload a receipt image (PDF, JPG, PNG).
    Returns a stream of progress updates and finally the extracted data.
    """
    if not file.filename:
        raise HTTPException(status_code=400, detail="No filename provided")

    # Determine file extension
    valid_extensions = {".pdf", ".jpg", ".jpeg", ".png"}
    ext = os.path.splitext(file.filename)[1].lower()
    
    if ext not in valid_extensions:
        raise HTTPException(status_code=400, detail=f"Unsupported file type. Supported: {', '.join(valid_extensions)}")

    # Save to temp file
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
            # 1. OCR Step
            yield json.dumps({"type": "log", "message": "Analyse de l'image en cours..."}) + "\n"
            
            t0 = time.time()
            ocr_text = ocr.get_ocr_text(tmp_path)
            t1 = time.time()
            ocr_duration = t1 - t0
            yield json.dumps({"type": "log", "message": f"Image analysée en {ocr_duration:.2f} sec."}) + "\n"

            # 2. Extraction Step
            yield json.dumps({"type": "log", "message": "Extraction des articles..."}) + "\n"
            json_output_str = extract_from_ocr.extract_to_json(ocr_text)
            t2 = time.time()
            
            result_data = json.loads(json_output_str)
            items = result_data.get("items", [])
            yield json.dumps({"type": "log", "message": f"{len(items)} articles trouvés. Début de l'enrichissement..."}) + "\n"

            # 3. Enrichment Step (Fuzzy + Plastic)
            enriched_items = []
            t3 = time.time()
            
            for index, item_name in enumerate(items):
                t_item_start = time.time()
                yield json.dumps({"type": "log", "message": f"Traitement de : {item_name}..."}) + "\n"
                
                # Fuzzy Search
                matches = fuzzy_search.fuzzy_find_product(item_name, limit=1)
                t_fuzzy = time.time()
                
                enrichment = {
                    "ocr_name": item_name,
                    "db_name": None,
                    "code": None,
                    "plastic_info": None
                }
                
                match_msg = ""
                if matches:
                    best_match = matches[0]
                    enrichment["db_name"] = best_match.get("product_name_fr") or best_match.get("product_name")
                    enrichment["code"] = best_match.get("code")
                    match_msg = f" (Trouvé: {enrichment['db_name']})"
                    
                    # Plastic Info
                    plastic_info = dbtoplastic.get_plastic_info(enrichment["code"])
                    if "error" not in plastic_info:
                        enrichment["plastic_info"] = plastic_info
                
                enriched_items.append(enrichment)
                t_item_end = time.time()
                
                # Yield progress for this item
                yield json.dumps({
                    "type": "log", 
                    "message": f"Article {index+1}/{len(items)} traité en {t_item_end - t_item_start:.3f}s{match_msg}"
                }) + "\n"

            t4 = time.time()
            total_duration = t4 - t0
            yield json.dumps({"type": "log", "message": f"Analyse complète terminée en {total_duration:.2f} sec."}) + "\n"
            
            # Final Result
            result_data["items"] = enriched_items
            yield json.dumps({"type": "result", "data": result_data}) + "\n"

        except Exception as e:
            yield json.dumps({"type": "error", "message": str(e)}) + "\n"
        finally:
            if os.path.exists(tmp_path):
                os.remove(tmp_path)

    return StreamingResponse(process_receipt(), media_type="application/x-ndjson")



if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
