"""CLI chay pipeline tao bo Entity chuan va bang JSONL co ID tai local."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for sub in ("src", "SourceCode"):
    p = ROOT / sub
    if p.exists() and str(p) not in sys.path:
        sys.path.insert(0, str(p))

try:
    from cs406_visual_retrieval.preprocessing.vqa_entity_pipeline import (  # noqa: E402
        build_cultural_entity_catalog,
    )
    from cs406_visual_retrieval.retrieval.entity_space import EntityCatalogIndex  # noqa: E402
except ImportError:
    from preprocessing.vqa_entity_pipeline import (  # noqa: E402
        build_cultural_entity_catalog,
    )
    from retrieval.entity_space import EntityCatalogIndex  # noqa: E402


def main() -> int:
    """Chay pipeline va xac minh toan ven tat ca bang JSONL dau ra."""
    parser = argparse.ArgumentParser(description="Build canonical CS406 cultural entity JSONL catalog.")
    parser.add_argument(
        "--dataset",
        type=Path,
        default=Path(
            os.environ.get("VIET_CULTURAL_VQA_DIR", str(ROOT / "data" / "Viet-Cultural-VQA"))
        ),
        help="Thu muc dataset Viet-Cultural-VQA da pin revision (hoac dat bien VIET_CULTURAL_VQA_DIR).",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=ROOT / "artifacts" / "entity_catalog_v1",
        help="Thu muc xuat cac bang JSONL va MANIFEST.",
    )
    parser.add_argument("--verify-only", action="store_true", help="Chi kiem tra catalog da ton tai.")
    parser.add_argument("--reuse-assets", action="store_true", help="Tai dung SHA-256 va metadata anh da kiem o luot truoc.")
    parser.add_argument("--min-support", type=int, default=3, help="Nguong xuat hien toi thieu cua thuc the ngoai KB/folder.")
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
