# Plastic Weight Embedding Pipeline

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
python experiments/Modelestimateplastics/embedding_pipeline/embed_siglip_images.py
python experiments/Modelestimateplastics/embedding_pipeline/embed_dinov2_images.py
python experiments/Modelestimateplastics/embedding_pipeline/embed_qwen_vl_images.py
```

`embed_qwen_vl_images.py` is image-only by default. Add `--include-text` only if you want Qwen-VL text+image embeddings.

## Merge Embeddings

```bash
python experiments/Modelestimateplastics/embedding_pipeline/merge_embeddings.py \
  experiments/Modelestimateplastics/embedding_pipeline/embeddings/qwen3_text__Qwen__Qwen3-Embedding-4B.npz \
  experiments/Modelestimateplastics/embedding_pipeline/embeddings/siglip_image__google__siglip-base-patch16-224.npz \
  --output qwen3_text_plus_siglip.npz
```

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
