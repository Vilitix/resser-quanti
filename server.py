from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
import shutil
import os
import tempfile
import json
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

@app.post("/api/upload")
async def upload_file(file: UploadFile = File(...)):
    """
    Endpoint to upload a receipt image (PDF, JPG, PNG).
    Returns extracted food item details.
    """
    if not file.filename:
        raise HTTPException(status_code=400, detail="No filename provided")

    # Determine file extension to ensure we save it correctly for the OCR tool
    valid_extensions = {".pdf", ".jpg", ".jpeg", ".png"}
    ext = os.path.splitext(file.filename)[1].lower()
    
    if ext not in valid_extensions:
        raise HTTPException(status_code=400, detail=f"Unsupported file type. Supported: {', '.join(valid_extensions)}")

    # Create a temporary file to save the uploaded content
    with tempfile.NamedTemporaryFile(delete=False, suffix=ext) as tmp_file:
        try:
            # Copy uploaded file content to temp file
            shutil.copyfileobj(file.file, tmp_file)
            tmp_path = tmp_file.name
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Failed to save uploaded file: {str(e)}")
        finally:
            file.file.close()

    try:
        # Run OCR
        print(f"Processing file: {tmp_path}")
        ocr_text = ocr.get_ocr_text(tmp_path)
        
        # Extract structured data
        print("Extracting items from OCR text...")
        json_output_str = extract_from_ocr.extract_to_json(ocr_text)
        
        # Parse JSON string back to dict
        result_data = json.loads(json_output_str)
        items = result_data.get("items", [])
        
        enriched_items = []
        for item_name in items:
            # 1. Fuzzy search for the product code
            print(f"Fuzzy searching for: {item_name}")
            matches = fuzzy_search.fuzzy_find_product(item_name, limit=1)
            
            enrichment = {
                "ocr_name": item_name,
                "db_name": None,
                "code": None,
                "plastic_info": None
            }
            
            if matches:
                best_match = matches[0]
                enrichment["db_name"] = best_match.get("product_name_fr") or best_match.get("product_name")
                enrichment["code"] = best_match.get("code")
                
                # 2. Get plastic info using the code
                print(f"Getting plastic info for: {enrichment['code']}")
                plastic_info = dbtoplastic.get_plastic_info(enrichment["code"])
                if "error" not in plastic_info:
                    enrichment["plastic_info"] = plastic_info
            
            enriched_items.append(enrichment)
        
        # Update result data with enriched items
        result_data["items"] = enriched_items
        
        return result_data

    except Exception as e:
        print(f"Error processing file: {e}")
        raise HTTPException(status_code=500, detail=f"Processing failed: {str(e)}")
    finally:
        # Clean up the temp file
        if os.path.exists(tmp_path):
            os.remove(tmp_path)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
