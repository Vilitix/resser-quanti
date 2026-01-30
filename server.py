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
        
        # Parse JSON string back to dict for FastAPI response
        result_data = json.loads(json_output_str)
        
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
