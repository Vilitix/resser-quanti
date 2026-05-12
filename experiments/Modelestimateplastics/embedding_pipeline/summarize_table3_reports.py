#!/usr/bin/env python3
"""Print Table~3 metrics from fixed report paths produced by run_table3_benchmark.sh."""

from __future__ import annotations

import json
from pathlib import Path

BASE = Path(__file__).resolve().parent

# Order matches paper rows (embedding-image-backbones).
REPORTS: list[tuple[str, Path]] = [
    ("Qwen3-Embedding-4B (text-only) | full rows", BASE / "reports/table3_qwen3_text.json"),
    ("SigLIP base (image-only) | keep zero vectors", BASE / "reports/table3_siglip_zeros.json"),
    ("Qwen3-VL-Embed 2B (image-only) | keep zero vectors", BASE / "reports/table3_qwen_vl_zeros.json"),
    ("DINOv2 ViT-base (image-only) | keep zero vectors", BASE / "reports/table3_dinov2_keep_zeros.json"),
    ("DINOv2 ViT-base (image-only) | drop null vectors", BASE / "reports/table3_dinov2_drop_null.json"),
    ("DINOv3 ViT-L/16 | keep zero vectors", BASE / "reports/table3_dinov3_zeros.json"),
    ("EVA02-CLIP-bigE-14-plus | keep zero vectors", BASE / "reports/table3_eva02_zeros.json"),
]


def main() -> None:
    print(f"{'label':<50} {'|D_train|':>10} {'tr_RMSE':>10} {'te_RMSE':>10} {'te_MAE':>10}  report")
    print("-" * 120)
    for label, path in REPORTS:
        if not path.is_file():
            print(f"{label[:50]:<50} {'MISSING':>10} {'-':>10} {'-':>10} {'-':>10}  {path}")
            continue
        data = json.loads(path.read_text())
        ntr = data.get("n_samples_train", "?")
        tm = data.get("train_metrics", {})
        sm = data.get("test_metrics", {})
        print(
            f"{label[:50]:<50} {str(ntr):>10} "
            f"{tm.get('rmse', float('nan')):>10.2f} {sm.get('rmse', float('nan')):>10.2f} "
            f"{sm.get('mae', float('nan')):>10.2f}  {path.name}"
        )


if __name__ == "__main__":
    main()
