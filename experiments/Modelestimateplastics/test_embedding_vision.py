#!/usr/bin/env python3
"""Test if vision information is actually being embedded."""

import sys
from pathlib import Path
import numpy as np

# Add parent to path
BASE_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = BASE_DIR.parent.parent
PLASTIC_PREDICTIONS_DIR = PROJECT_ROOT / "experiments" / "plastic_predictions"

if str(PLASTIC_PREDICTIONS_DIR) not in sys.path:
    sys.path.insert(0, str(PLASTIC_PREDICTIONS_DIR))

try:
    from llama_cpp import Llama
except ImportError:
    print("Error: llama-cpp-python not installed")
    sys.exit(1)

# Model paths
MODEL_PATH = Path(
    "/home/arthur/models/llama-cpp/models/Qwen3-VL-Embedding-8B-Q6_K.gguf"
)
TEST_IMAGE_DIR = PROJECT_ROOT / "cleandataset" / "data" / "final_dataset"

def test_embedding_mode():
    """Test if embeddings change with image input."""
    print("=" * 80)
    print("TEST 1: Embedding Mode (current broken approach)")
    print("=" * 80)
    
    if not MODEL_PATH.exists():
        print(f"Model not found: {MODEL_PATH}")
        return False
    
    # Load in embedding mode
    model = Llama(
        model_path=str(MODEL_PATH),
        embedding=True,  # Text-only embedding
        n_ctx=4096,
        n_batch=256,
        n_gpu_layers=-1,
        verbose=False,
    )
    
    # Test text
    text = "Product: Water Bottle | Materials: plastic, aluminum"
    
    # Embed text only
    emb_text_only = np.array(model.embed(text), dtype=np.float32).flatten()
    print(f"\nText-only embedding shape: {emb_text_only.shape}")
    print(f"Text-only embedding (first 5 dims): {emb_text_only[:5]}")
    
    # Find a test image
    test_images = list(TEST_IMAGE_DIR.glob("*.jpg"))[:1]
    
    if test_images:
        img_path = test_images[0]
        print(f"\nUsing test image: {img_path.name}")
        
        # Read image as base64
        import base64
        img_data = base64.b64encode(img_path.read_bytes()).decode("utf-8")
        
        # Embed text + image (base64 as text)
        combined = f"[IMAGE_START]{img_data}[IMAGE_END] {text}"
        print(f"Combined input length: {len(combined)} chars")
        
        emb_with_img = np.array(model.embed(combined), dtype=np.float32).flatten()
        print(f"Text+Image embedding shape: {emb_with_img.shape}")
        print(f"Text+Image embedding (first 5 dims): {emb_with_img[:5]}")
        
        # Compare
        cosine_sim = np.dot(emb_text_only, emb_with_img) / (
            np.linalg.norm(emb_text_only) * np.linalg.norm(emb_with_img)
        )
        print(f"\nCosine similarity (text vs text+base64): {cosine_sim:.6f}")
        
        if cosine_sim > 0.99:
            print("❌ PROBLEM: Embeddings are nearly identical!")
            print("   Base64 image is being treated as noise/text tokens")
            return False
        else:
            print("✓ Embeddings differ, but base64 is not proper vision processing")
    
    return True


def test_generation_mode():
    """Test if we can extract meaningful features in generation mode."""
    print("\n" + "=" * 80)
    print("TEST 2: Generation Mode (to enable vision processing)")
    print("=" * 80)
    
    if not MODEL_PATH.exists():
        print(f"Model not found: {MODEL_PATH}")
        return False
    
    # Load in generation mode (not embedding mode)
    model = Llama(
        model_path=str(MODEL_PATH),
        embedding=False,  # Enable generation/vision mode
        n_ctx=4096,
        n_batch=256,
        n_gpu_layers=-1,
        verbose=False,
    )
    
    text = "Describe this product packaging image:"
    print(f"Query: {text}")
    
    # Find a test image
    test_images = list(TEST_IMAGE_DIR.glob("*.jpg"))[:1]
    
    if test_images:
        img_path = test_images[0]
        print(f"Test image: {img_path.name}")
        
        # For Qwen3-VL in generation mode, we should be able to process images
        # Try a basic generation to see if model responds
        try:
            # This might fail if the model doesn't support proper vision in llama.cpp
            response = model.create_completion(
                prompt=f"{text}",
                max_tokens=50,
            )
            print(f"Model response: {response}")
            print("✓ Generation mode works (model can generate text)")
        except Exception as e:
            print(f"❌ Generation mode error: {e}")
            print("   May need different vision processing approach")
            return False
    
    return True


if __name__ == "__main__":
    try:
        test_embedding_mode()
        test_generation_mode()
    except Exception as e:
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
