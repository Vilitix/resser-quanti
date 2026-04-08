import os
import base64
import json
from io import BytesIO

try:
    from PIL import Image
    HAS_PIL = True
except ImportError:
    HAS_PIL = False

# OpenRouter / OpenAI
try:
    from openai import OpenAI
    HAS_OPENAI_LIB = True
except ImportError:
    HAS_OPENAI_LIB = False

# Mistral
try:
    from mistralai import Mistral
except ImportError:
    from mistralai.client import Mistral

# Local Llama-cpp
try:
    from llama_cpp import Llama
    HAS_LLAMA_CPP = True
except ImportError:
    HAS_LLAMA_CPP = False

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

# --- CONFIGURATION ---
# PROVIDERS: "mistral", "openrouter", "local"
# PROVIDER = "openrouter" 
PROVIDER = "local" 

# Model choices for OpenRouter:
# "nvidia/nemotron-nano-12b-v2-vl:free" (Currently selected)
# "anthropic/claude-3.5-sonnet" (Top tier reasoning)
# "google/gemini-flash-1.5" (Fast and very cheap)
# "openai/gpt-4o" (Classic)
MODEL = "nvidia/nemotron-nano-12b-v2-vl:free" 

# Local Model Path
LOCAL_MODEL_PATH = "/home/arthur/models/llama-cpp/Qwen_Qwen3.5-27B-IQ3_XS.gguf"

# Static globals for the local client to avoid reloading between images
local_client = None

# --- API KEYS ---
MISTRAL_API_KEY = os.environ.get("MISTRAL_API_KEY")
OPENROUTER_API_KEY = os.environ.get("OPENROUTER_API_KEY")

# --- IMAGES ---
images_to_process = [
    {"name": "CROUTONS", "path": "/home/arthur/Desktop/resser-quanti/backend/data/image_to_plastic/PXL_20260402_111933262.jpg"},
    {"name": "CEREAL", "path": "/home/arthur/Desktop/resser-quanti/backend/data/image_to_plastic/PXL_20260402_112018528.jpg"},
    {"name": "WRAP DOS", "path": "/home/arthur/Desktop/resser-quanti/backend/data/image_to_plastic/PXL_20260402_111952701.jpg"},
    {"name": "PAIN DE MIE", "path": "/home/arthur/Desktop/resser-quanti/backend/data/image_to_plastic/PXL_20260402_111908553.jpg"},
]

prompt_text = (
    "Analyze the plastic in this image. For each plastic item, provide:\n"
    "- Plastic Name\n"
    "- Plastic Type (e.g. LDPE, PP, PET)\n"
    "- Estimated Weight (exact estimate in grams)\n"
    "- Weight Fork (range in grams)\n"
    "- Confidence Level (%)\n\n"
    "Finally, provide the Total Weight of all plastic items combined.\n"
    "Do not elaborate. Use a concise list format."
)

def run_mistral(client, model, image_url):
    messages = [{"role": "user", "content": [{"type": "text", "text": prompt_text}, {"type": "image_url", "image_url": image_url}]}]
    response = client.chat.complete(model=model, messages=messages)
    return response.choices[0].message.content

def run_openrouter(model, image_url):
    if not HAS_OPENAI_LIB:
        return "Error: 'openai' library not installed. run: pip install openai"
    client = OpenAI(base_url="https://openrouter.ai/api/v1", api_key=OPENROUTER_API_KEY)
    response = client.chat.completions.create(
        model=model,
        messages=[{"role": "user", "content": [{"type": "text", "text": prompt_text}, {"type": "image_url", "image_url": {"url": image_url}}]}]
    )
    return response.choices[0].message.content

def run_local(model_path, image_url):
    global local_client
    if not HAS_LLAMA_CPP:
        return "Error: 'llama-cpp-python' library not installed. run: pip install llama-cpp-python"
    
    if local_client is None:
        print(f"Loading local model {model_path} into VRAM...")
        # n_gpu_layers=-1 loads everything to GPU (RTX 5070 Ti 16GB can handle this 12GB GGUF)
        # Qwen 3.5 is a native multimodal model in 2026, so it doesn't need external handle logic often
        local_client = Llama(
            model_path=model_path,
            n_gpu_layers=-1, 
            n_ctx=4096,      # Context window for local inference
            chat_format="openai-v1" # Or native multimodal handler if available
        )
    
    # Standard OpenAI vision format often works with Llama-cpp-python's create_chat_completion
    response = local_client.create_chat_completion(
        messages=[
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": prompt_text},
                    {"type": "image_url", "image_url": {"url": image_url}}
                ]
            }
        ],
        max_tokens=500
    )
    return response["choices"][0]["message"]["content"]

# --- MAIN LOOP ---
current_model = LOCAL_MODEL_PATH if PROVIDER == "local" else MODEL
print(f"Starting analysis using {PROVIDER} model: {current_model}...")

for item in images_to_process:
    name = item["name"]
    path = item["path"]
    print(f"\n--- Processing {name} ---")
    
    try:
        base64_image = process_and_encode_image(path)
        image_url = f"data:image/jpeg;base64,{base64_image}"
        
        if PROVIDER == "mistral":
            output = run_mistral(Mistral(api_key=MISTRAL_API_KEY), MODEL, image_url)
        elif PROVIDER == "openrouter":
            output = run_openrouter(MODEL, image_url)
        elif PROVIDER == "local":
            output = run_local(LOCAL_MODEL_PATH, image_url)
            
        print(output)
        
    except Exception as e:
        print(f"Error processing {name}: {e}")
