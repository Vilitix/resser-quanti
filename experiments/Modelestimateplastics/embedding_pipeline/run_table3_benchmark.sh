#!/usr/bin/env bash
# Re-embed from Mongo and re-run every XGBoost evaluation that feeds Table~3
# (paper: tab:embedding-image-backbones).
#
# Prerequisites:
#   - MONGO_URI points at the Open Food Facts export (see README.md).
#   - GPU recommended; Qwen3 text + vision encoders are heavy.
#   - Use a Python env where experiments/plastic_predictions (pandas/numpy) imports cleanly.
#
# Usage:
#   export MONGO_URI='mongodb://...'
#   ./run_table3_benchmark.sh
#   ./run_table3_benchmark.sh --train-only   # skip embedding, reuse existing .npz
#   ./run_table3_benchmark.sh --with-eva02   # include EVA02 image-only benchmark
#   PYTHON=/path/to/python ./run_table3_benchmark.sh   # override interpreter
#
# If PYTHON is unset, the script prefers ~/anaconda3/envs/gemma4/bin/python (or miniconda3) when present.

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT"
mkdir -p embeddings reports

if [[ -z "${PYTHON:-}" ]]; then
  for _gemma4 in "${HOME}/anaconda3/envs/gemma4/bin/python" "${HOME}/miniconda3/envs/gemma4/bin/python"; do
    if [[ -x "${_gemma4}" ]]; then
      PYTHON="${_gemma4}"
      break
    fi
  done
fi
PY="${PYTHON:-python3}"

run_py () { "$PY" "$@"; }
run_train () { "$PY" train_xgboost.py "$@"; }

EMBED_QWEN3_TEXT=(
  embed_qwen3_text.py --force --output embeddings/qwen3_text__Qwen__Qwen3-Embedding-4B.npz
)
EMBED_SIGLIP=(
  embed_siglip_images.py --force --output embeddings/siglip_image__google__siglip-base-patch16-224.npz
)
EMBED_QWEN_VL=(
  embed_qwen_vl_images.py --force --output embeddings/qwen_vl_image__Qwen__Qwen3-VL-Embedding-2B.npz
)
EMBED_D2=(
  embed_dinov2_images.py --force --output embeddings/dinov2_image__facebook__dinov2-base.npz
)
EMBED_D3=(
  embed_dinov3_images.py --force --output embeddings/dinov3_image__facebook__dinov3-vitl16-pretrain-lvd1689m.npz
)
EMBED_EVA02=(
  embed_eva02_images.py --force --output embeddings/eva02_image__QuanSun__EVA-CLIP__EVA02-CLIP-bigE-14-plus_s9B.npz
)

NPZ_TEXT=embeddings/qwen3_text__Qwen__Qwen3-Embedding-4B.npz
NPZ_SIGLIP=embeddings/siglip_image__google__siglip-base-patch16-224.npz
NPZ_QWV=embeddings/qwen_vl_image__Qwen__Qwen3-VL-Embedding-2B.npz
NPZ_D2=embeddings/dinov2_image__facebook__dinov2-base.npz
NPZ_D3=embeddings/dinov3_image__facebook__dinov3-vitl16-pretrain-lvd1689m.npz
NPZ_EVA02=embeddings/eva02_image__QuanSun__EVA-CLIP__EVA02-CLIP-bigE-14-plus_s9B.npz

REPORT_TEXT=reports/table3_qwen3_text.json
REPORT_SIGLIP=reports/table3_siglip_zeros.json
REPORT_QWV=reports/table3_qwen_vl_zeros.json
REPORT_D2_Z=reports/table3_dinov2_keep_zeros.json
REPORT_D2_D=reports/table3_dinov2_drop_null.json
REPORT_D3=reports/table3_dinov3_zeros.json
REPORT_EVA02=reports/table3_eva02_zeros.json

TRAIN_ONLY=0
WITH_EVA02=0
while [[ "${1:-}" =~ ^-- ]]; do
  case "$1" in
    --train-only) TRAIN_ONLY=1 ;;
    --with-eva02) WITH_EVA02=1 ;;
    *) echo "Unknown option: $1" >&2; exit 2 ;;
  esac
  shift
done

if [[ "$TRAIN_ONLY" -eq 0 ]]; then
  run_py "${EMBED_QWEN3_TEXT[@]}"
  run_py "${EMBED_SIGLIP[@]}"
  run_py "${EMBED_QWEN_VL[@]}"
  run_py "${EMBED_D2[@]}"
  run_py "${EMBED_D3[@]}"
  if [[ "$WITH_EVA02" -eq 1 ]]; then
    run_py "${EMBED_EVA02[@]}"
  fi
fi

run_train "$NPZ_TEXT" --output-report "$REPORT_TEXT"
run_train "$NPZ_SIGLIP" --output-report "$REPORT_SIGLIP"
run_train "$NPZ_QWV" --output-report "$REPORT_QWV"
run_train "$NPZ_D2" --output-report "$REPORT_D2_Z"
run_train "$NPZ_D2" --drop-null-vectors --output-report "$REPORT_D2_D"
run_train "$NPZ_D3" --output-report "$REPORT_D3"
if [[ "$WITH_EVA02" -eq 1 ]]; then
  run_train "$NPZ_EVA02" --output-report "$REPORT_EVA02"
fi

echo >&2 ""
echo >&2 "Done. Summarize metrics for LaTeX with:"
echo >&2 "  $PY summarize_table3_reports.py"
