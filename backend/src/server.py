from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
import shutil
import os
import tempfile
import json
import time
from typing import List

# Import modules
import ocr
import pipelinellm
import extract_from_ocr # Fallback method
import fuzzy_search
import dbtoplastic
import dictionnary_ticket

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

# Initialize mapping table
mapping_table = dictionnary_ticket.load_from_csv()

@app.post("/api/mapping/confirm")
async def confirm_mapping(item_name: str, chain: str, barcode: str):
    """
    Manually confirm a mapping and save it to the CSV.
    """
    global mapping_table
    dictionnary_ticket.add_to_table(mapping_table, item_name, chain, barcode)
    dictionnary_ticket.save_to_csv(mapping_table)
    return {"status": "success", "message": f"Mapping saved for {item_name}"}

@app.post("/api/upload")
async def upload_file(file: UploadFile = File(...)):
    """
    Endpoint to upload a receipt image (PDF, JPG, PNG).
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
        global mapping_table
        try:
            # 1. OCR Step
            yield json.dumps({"type": "log", "message": "1/3 Analyse de l'image (OCR)..."}) + "\n"
            t0 = time.time()
            ocr_text = ocr.get_ocr_text(tmp_path)
            ocr_duration = time.time() - t0
            yield json.dumps({"type": "log", "message": f"OCR terminé en {ocr_duration:.2f}s."}) + "\n"

            # 2. Extraction Step
            t_extract_start = time.time()
            if USE_LLM:
                yield json.dumps({"type": "log", "message": "2/3 Extraction et normalisation (LLM - GPU)..."}) + "\n"
                llm_result = pipelinellm.extract_info_from_ticket(ocr_text)
                extracted_items = llm_result.get("items", [])
                chain = llm_result.get("chain", "unknown")
            else:
                yield json.dumps({"type": "log", "message": "2/3 Extraction et normalisation (Regex - CPU Fallback)..."}) + "\n"
                # Old method returns a JSON with "chain" and "items" (list of strings)
                old_result_str = extract_from_ocr.extract_to_json(ocr_text)
                old_result = json.loads(old_result_str)
                chain = old_result.get("chain", "unknown")
                raw_items = old_result.get("items", [])
                
                # Convert simple strings to the object format expected by enrichment
                extracted_items = []
                for item_name in raw_items:
                    extracted_items.append({
                        "raw_line": item_name,
                        "normalized_name": item_name,
                        "brand": None,
                        "quantity": 1,
                        "unit_price": 0.00
                    })
            
            extract_duration = time.time() - t_extract_start
            yield json.dumps({"type": "log", "message": f"Extraction terminée en {extract_duration:.2f}s. {len(extracted_items)} articles identifiés."}) + "\n"

            # 3. Enrichment Step (Mapping Table + Fuzzy + Plastic)
            yield json.dumps({"type": "log", "message": "3/3 Recherche des informations produits..."}) + "\n"
            enriched_items = []
            
            for index, item in enumerate(extracted_items):
                raw_name = item.get("raw_line")
                norm_name = item.get("normalized_name")
                
                # Check Mapping Table first
                barcode = dictionnary_ticket.is_in_table(mapping_table, norm_name, chain)
                if not barcode and raw_name != norm_name:
                    barcode = dictionnary_ticket.is_in_table(mapping_table, raw_name, chain)
                
                enrichment = {
                    "raw_line": raw_name,
                    "ocr_name": norm_name,
                    "brand": item.get("brand"),
                    "quantity": item.get("quantity"),
                    "unit_price": item.get("unit_price"),
                    "db_name": None,
                    "code": barcode,
                    "plastic_info": None,
                    "source": "mapping" if barcode else "fuzzy"
                }
                
                if not barcode:
                    # Fuzzy Search
                    matches = fuzzy_search.fuzzy_find_product(norm_name, limit=1)
                    if matches:
                        enrichment["code"] = matches[0].get("code")

                if enrichment["code"]:
                    info = dbtoplastic.get_plastic_info(enrichment["code"])
                    if "error" not in info:
                        enrichment["plastic_info"] = info
                        enrichment["db_name"] = info.get("product_name")
                
                enriched_items.append(enrichment)
                yield json.dumps({"type": "log", "message": f"[{index+1}/{len(extracted_items)}] {norm_name} traité."}) + "\n"

            # Final Result
            final_result = {
                "chain": chain,
                "items": enriched_items,
                "stats": {
                    "ocr_duration": ocr_duration,
                    "extraction_duration": extract_duration,
                    "using_gpu": USE_LLM,
                    "total_duration": time.time() - t0
                }
            }
            yield json.dumps({"type": "result", "data": final_result}) + "\n"

        except Exception as e:
            yield json.dumps({"type": "error", "message": f"Erreur fatale: {str(e)}"}) + "\n"
        finally:
            if os.path.exists(tmp_path):
                os.remove(tmp_path)

    return StreamingResponse(process_receipt(), media_type="application/x-ndjson")

if __name__ == "__main__":
    import uvicorn
    # Use 0.0.0.0 for Docker
    uvicorn.run(app, host="0.0.0.0", port=8000)
