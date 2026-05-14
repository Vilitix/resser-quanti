# Local model weights

Large checkpoints are **not** committed to git. Populate this directory on the host, then bind-mount it into the backend container as `/models`.

Expected layout (same as inside the GPU image when `INSTALL_MODELS=1` at build time):

| Path | Model |
|------|--------|
| `LightOnOCR-2-1B/` | `lightonai/LightOnOCR-2-1B` (full snapshot) |
| `Ministral/Ministral-3-8B-Instruct-2512-Q4_K_M.gguf` | `unsloth/Ministral-3-8B-Instruct-2512-GGUF` |
| `Qwen3-Embedding-4B/` | `Qwen/Qwen3-Embedding-4B` (**full** text embedding, ~8 GiB on disk) |

From the **repository root**:

```bash
pip install "huggingface_hub>=0.20"
python scripts/download_models.py
```

Optional: `--root /other/path`, `--only lighton ministral qwen`.

**Smaller Qwen (GGUF only, ~2.5 GiB)** for tight disk or experiments:

```bash
export QWEN_GGUF_DOWNLOAD_DIR="$PWD/models/Qwen3-Embedding-4B-GGUF"
python backend/src/docker_scripts/download_qwen_embedding_gguf.py
```

Then set `QWEN_EMBEDDING_MODEL_PATH` to that folder (and expect GGUF load behaviour in the API).

Docker Compose mounts `./models:/models` and sets `OCR_MODEL_PATH`, `LLM_MODEL_PATH`, and `QWEN_EMBEDDING_MODEL_PATH` accordingly—see the root [README.md](../README.md).
