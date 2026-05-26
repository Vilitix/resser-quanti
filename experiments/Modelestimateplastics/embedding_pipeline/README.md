# Plastic Weight Embedding Pipeline

Offline ``embed_qwen3_text.py`` preset ``4b`` uses the **full** ``Qwen3-Embedding-4B`` weights (bf16): it prefers your HF hub cache ``hub/models--Qwen--Qwen3-Embedding-4B``, then ``QWEN_EMBEDDING_MODEL_PATH``, then ``Qwen/Qwen3-Embedding-4B``. The repo script ``scripts/download_models.py`` installs the same full checkpoint under ``models/Qwen3-Embedding-4B``. For a **GGUF-only** folder, set ``QWEN_EMBEDDING_MODEL_PATH`` or ``--model-path`` to that directory (see ``backend/src/docker_scripts/download_qwen_embedding_gguf.py``).

This folder separates feature generation from model training.

## Embedding Files

Each embedder writes an aligned `.npz` file under `embeddings/` with:

- `X_train`, `y_train`, `train_ids`, `train_texts`
- `X_test`, `y_test`, `test_ids`, `test_texts`
- `metadata`

All scripts use:

- train collection: `off.packagings_with_weights`
- test collection: `off.packagings_with_weights_cleaned`
- corrected material parsing from `experiments/plastic_predictions/load_dataset.py`
- the same p99 target filter as the previous Qwen script

## Generate Embeddings

```bash
conda activate gemma4

python experiments/Modelestimateplastics/embedding_pipeline/embed_qwen3_text.py
# 8B compressed (FP8 / NVFP4): with default --run-on auto, GPUs under ~22 GiB use CPU (avoids decompress OOM).
python experiments/Modelestimateplastics/embedding_pipeline/embed_qwen3_text.py --preset 8b-fp8 --force
# Force CUDA anyway (likely OOM on 16 GB):
python experiments/Modelestimateplastics/embedding_pipeline/embed_qwen3_text.py --preset 8b-fp8 --run-on cuda --force
# NVFP4 on CPU if you have enough system RAM:
python experiments/Modelestimateplastics/embedding_pipeline/embed_qwen3_text.py --preset 8b-nvfp4 --run-on cpu --force
python experiments/Modelestimateplastics/embedding_pipeline/embed_siglip_images.py
python experiments/Modelestimateplastics/embedding_pipeline/embed_dinov2_images.py
python experiments/Modelestimateplastics/embedding_pipeline/embed_qwen_vl_images.py
```

`embed_qwen_vl_images.py` is image-only by default. Add `--include-text` only if you want Qwen-VL text+image embeddings.

### CUDA out-of-memory (`embed_qwen3_text.py`)

**8B compressed (`8b-fp8`, `8b-nvfp4`):** the first CUDA forward decompresses quantized weights on GPU and
typically needs **well over 16 GiB VRAM**. With default `--run-on auto`, the script **selects CPU** when
total GPU memory is below `QWEN_EMBED_AUTO_CPU_VRAM_THRESHOLD_GB` (default 22). Lowering `--n-ctx` or
`--max-memory-gpu` does **not** fix that decompress spike on CUDA.

**4B bf16:** normal activation OOM — use a clean GPU process, then `PYTORCH_CUDA_ALLOC_CONF`, lower
`--n-ctx`, `--max-memory-gpu`, `--use-sdpa`, `--empty-cuda-cache-before-load`.

Example (4B):

```bash
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
python experiments/Modelestimateplastics/embedding_pipeline/embed_qwen3_text.py \
  --preset 4b --n-ctx 4096 --max-memory-gpu 10GiB --use-sdpa --empty-cuda-cache-before-load --force
```

## Merge Embeddings

```bash
python experiments/Modelestimateplastics/embedding_pipeline/merge_embeddings.py \
  experiments/Modelestimateplastics/embedding_pipeline/embeddings/qwen3_text__Qwen__Qwen3-Embedding-4B.npz \
  experiments/Modelestimateplastics/embedding_pipeline/embeddings/siglip_image__google__siglip-base-patch16-224.npz \
  --output qwen3_text_plus_siglip.npz
```

## Receipt-level error (simulated basket size 15)

Always uses the clean holdout from Mongo `packagings_with_weights_cleaned` (~120 audited products—the same split as the paper). Synthetic receipts sample 15 lines with replacement from that pool:

```bash
python measure_receipt_error.py --predictions-csv reports/xgb_<run>_predictions.csv
# or
python measure_receipt_error.py embeddings/qwen3_text__....npz --model saved_models/xgb_....joblib
```

Reports **signed** ``sum(pred-true)``, **|signed sum|``, and **sum(|error|)** per receipt (grams), averaged over 1000 simulations (``--n-receipts``, ``--receipt-size``).

## Train XGBoost

```bash
python experiments/Modelestimateplastics/embedding_pipeline/train_xgboost.py \
  experiments/Modelestimateplastics/embedding_pipeline/embeddings/qwen3_text_plus_siglip.npz
```

Useful experiments:

- Qwen text only
- SigLIP image only
- DINOv2 image only
- Qwen-VL image only
- Qwen text + SigLIP
- Qwen text + DINOv2
- Qwen text + Qwen-VL image
