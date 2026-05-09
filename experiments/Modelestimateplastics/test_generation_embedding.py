#!/usr/bin/env python3
"""Test generation-mode multimodal embeddings."""

import sys
from pathlib import Path
import numpy as np
import base64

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
EMBEDDING_DIM = 4096


def test_generation_mode_embeddings():
    """Test generation mode for consistent multimodal embeddings."""
    print("=" * 80)
    print("Testing Generation Mode for Multimodal Embeddings")
    print("=" * 80)
    
    if not MODEL_PATH.exists():
        print(f"Model not found: {MODEL_PATH}")
        return False
    
    # Load in generation mode (NOT embedding mode)
    print("\nLoading model in generation mode...", file=sys.stderr)
    model = Llama(
        model_path=str(MODEL_PATH),
        embedding=False,  # Generation mode enables vision processing
        n_ctx=4096,
        n_batch=256,
        n_gpu_layers=-1,
        verbose=False,
    )
    print("✓ Model loaded in generation mode")
    
    text = "Product: Water Bottle | Material: plastic, aluminum"
    
    # Test 1: Text-only embedding via generation
    print("\n--- Test 1: Text-only generation ---")
    prompt_text = f"Describe this product: {text}\n\nFeatures:"
    
    try:
        response_text = model.create_completion(
            prompt=prompt_text,
            max_tokens=100,
            temperature=0.1,
        )
        generated_text = response_text.get("choices", [{}])[0].get("text", "")
        print(f"Generated text: {generated_text[:100]}...")
        
        # Tokenize to get embedding
        tokens_text = model.tokenize(generated_text.encode())
        print(f"Token count: {len(tokens_text)}")
        
        # Convert to fixed-size embedding
        emb_text = np.array(tokens_text[:EMBEDDING_DIM], dtype=np.float32)
        if len(emb_text) < EMBEDDING_DIM:
            emb_text = np.pad(emb_text, (0, EMBEDDING_DIM - len(emb_text)), mode='constant')
        
        print(f"Embedding shape: {emb_text.shape}")
        print(f"Embedding (first 10 values): {emb_text[:10]}")
        
    except Exception as e:
        print(f"❌ Error in text-only generation: {e}")
        import traceback
        traceback.print_exc()
        return False
    
    # Test 2: With image
    print("\n--- Test 2: With image (generation mode) ---")
    test_images = list(TEST_IMAGE_DIR.glob("*.jpg"))[:1]
    
    if test_images:
        img_path = test_images[0]
        print(f"Test image: {img_path.name}")
        
        try:
            # Encode image
            img_data = base64.b64encode(img_path.read_bytes()).decode("utf-8")
            print(f"Image encoded: {len(img_data)} chars of base64")
            
            # Craft vision-aware prompt
            prompt_img = f"""<image>{img_data}</image>

Product: {text}

Describe key visual features of this packaging:"""
            
            response_img = model.create_completion(
                prompt=prompt_img,
                max_tokens=100,
                temperature=0.1,
            )
            generated_img = response_img.get("choices", [{}])[0].get("text", "")
            print(f"Generated from image: {generated_img[:100]}...")
            
            # Tokenize to get embedding
            tokens_img = model.tokenize(generated_img.encode())
            print(f"Token count: {len(tokens_img)}")
            
            # Convert to fixed-size embedding
            emb_img = np.array(tokens_img[:EMBEDDING_DIM], dtype=np.float32)
            if len(emb_img) < EMBEDDING_DIM:
                emb_img = np.pad(emb_img, (0, EMBEDDING_DIM - len(emb_img)), mode='constant')
            
            print(f"Embedding shape: {emb_img.shape}")
            print(f"Embedding (first 10 values): {emb_img[:10]}")
            
            # Compare
            print("\n--- Comparison ---")
            print(f"Text-only embedding shape: {emb_text.shape}")
            print(f"Image embedding shape: {emb_img.shape}")
            
            # Both should be consistent 1D arrays now
            if emb_text.shape != emb_img.shape:
                print("❌ ERROR: Shape mismatch!")
                return False
            
            # Check if they're different (image should add information)
            diff = np.abs(emb_text - emb_img).mean()
            print(f"Mean absolute difference: {diff:.6f}")
            
            if diff < 0.01:
                print("⚠ WARNING: Embeddings very similar (image may not be processed)")
            else:
                print("✓ Embeddings differ - image information is included")
            
            # Cosine similarity
            cosine_sim = np.dot(emb_text, emb_img) / (
                np.linalg.norm(emb_text) * np.linalg.norm(emb_img) + 1e-8
            )
            print(f"Cosine similarity: {cosine_sim:.6f}")
            
            if cosine_sim > 0.9:
                print("⚠ WARNING: High similarity suggests limited visual processing")
            
            return True
            
        except Exception as e:
            print(f"❌ Error with image: {e}")
            import traceback
            traceback.print_exc()
            return False
    
    return True


if __name__ == "__main__":
    try:
        success = test_generation_mode_embeddings()
        sys.exit(0 if success else 1)
    except Exception as e:
        print(f"Fatal error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
