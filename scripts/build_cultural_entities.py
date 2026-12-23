"""Tạo và kiểm tra danh mục thực thể ảnh tại máy cục bộ."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if __package__ in (None, ""):
    sys.path.insert(0, str(ROOT))

from SourceCode.preprocessing.vqa_entity_pipeline import build_cultural_entity_catalog
from SourceCode.retrieval.entity_space import EntityCatalogIndex


def main() -> int:
    """Xác minh từng bảng theo manifest trước khi báo kết quả."""
    parser = argparse.ArgumentParser(description="Build canonical CS406 cultural entity JSONL catalog.")
    parser.add_argument(
        "--dataset",
        type=Path,
        default=Path(
            os.environ.get("VIET_CULTURAL_VQA_DIR", str(ROOT / "data" / "Viet-Cultural-VQA"))
        ),
        help="Thư mục Viet-Cultural-VQA tại phiên bản đã khóa, hoặc đặt VIET_CULTURAL_VQA_DIR.",
    )
    parser.add_argument(
        "--out",
        type=Path,
        required=True,
        help="Thư mục chứa các bảng JSONL và manifest.",
    )
    parser.add_argument("--verify-only", action="store_true", help="Chỉ kiểm tra danh mục hiện có.")
    parser.add_argument("--reuse-assets", action="store_true", help="Tái dùng metadata khi SHA-256 và kích thước khớp.")
    parser.add_argument("--min-support", type=int, default=3, help="Số lần xuất hiện tối thiểu ngoài KB và tên thư mục.")
    args = parser.parse_args()

    if not args.verify_only:
        prior = (args.out / "image_assets.jsonl") if args.reuse_assets else None
        summary = build_cultural_entity_catalog(
            args.dataset,
            args.out,
            min_entity_support=args.min_support,
            prior_assets_path=prior,
        )
    else:
        summary = json.loads((args.out / "SUMMARY.json").read_text(encoding="utf-8"))

    index = EntityCatalogIndex.from_directory(args.out, verify_hashes=True)
    result = {
        "status": "READY",
        "output_dir": str(args.out.resolve()),
        "entities_verified": len(index.entities),
        "gallery_items_verified": len(index.gallery_items),
        "general_info_rows": len(index.general_info),
        "summary": summary,
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
