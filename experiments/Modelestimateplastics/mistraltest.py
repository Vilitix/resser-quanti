import os
import base64
from io import BytesIO

# Import Mistral 
try:
    from mistralai import Mistral
except ImportError:
    from mistralai.client import Mistral

try:
    from PIL import Image
    HAS_PIL = True
except ImportError:
    HAS_PIL = False

# Initialize the Mistral client 
api_key = os.environ.get("MISTRAL_API_KEY")
if not api_key:
    raise ValueError("Please set the MISTRAL_API_KEY environment variable.")

client = Mistral(api_key=api_key)

def process_and_encode_image(image_path, max_dimension=1024):
    """Resize image to reduce tokens and encode to base64."""
    if not HAS_PIL:
        with open(image_path, "rb") as image_file:
            return base64.b64encode(image_file.read()).decode('utf-8')
            
    with Image.open(image_path) as img:
        if img.mode in ("RGBA", "P"):
            img = img.convert("RGB")
            
        if max(img.size) > max_dimension:
            ratio = max_dimension / max(img.size)
            new_size = (int(img.width * ratio), int(img.height * ratio))
            img = img.resize(new_size, Image.Resampling.LANCZOS)
            
        buffered = BytesIO()
        img.save(buffered, format="JPEG", quality=85)
        return base64.b64encode(buffered.getvalue()).decode('utf-8')

# List of images to process
images_to_process = [
    {"name": "CROUTONS", "path": "/home/arthur/Desktop/resser-quanti/backend/data/image_to_plastic/PXL_20260402_111933262.jpg"},
    {"name": "CEREAL", "path": "/home/arthur/Desktop/resser-quanti/backend/data/image_to_plastic/PXL_20260402_112018528.jpg"},
    {"name": "WRAP DOS", "path": "/home/arthur/Desktop/resser-quanti/backend/data/image_to_plastic/PXL_20260402_111952701.jpg"},
    {"name": "PAIN DE MIE", "path": "/home/arthur/Desktop/resser-quanti/backend/data/image_to_plastic/PXL_20260402_111908553.jpg"},
]

# Prompt focused on concise data and confidence levels
prompt_text = (
    "Analyze the plastic in this image. For each plastic item, provide:\n"
    "- Plastic Name\n"
    "- Plastic Type (e.g. LDPE, PP, PET)\n"
    "- Estimated Weight (exact estimate in grams)\n"
    "- Weight Fork (range in grams)\n"
    "- Confidence Level (%)\n\n"
    "Finally, provide the Total Weight of all plastic. "
    "Do not elaborate or use long sentences. Stick to the list format."
)

model_name = "pixtral-large-2411" 

print(f"Starting analysis using {model_name}...")

for item in images_to_process:
    name = item["name"]
    path = item["path"]
    
    print(f"\n--- Processing {name} ({path}) ---")
    
    try:
        base64_image = process_and_encode_image(path)
        image_url = f"data:image/jpeg;base64,{base64_image}"
        
        messages = [
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": prompt_text},
                    {"type": "image_url", "image_url": image_url}
                ]
            }
        ]
        
        chat_response = client.chat.complete(
            model=model_name,
            messages=messages
        )
        
        print(f"Response for {name}:")
        print(chat_response.choices[0].message.content)
        
    except FileNotFoundError:
        print(f"Error: Could not find image at {path}")
    except Exception as e:
        print(f"API Error processing {name}: {e}")
