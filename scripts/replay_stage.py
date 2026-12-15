"""Tái lập ví dụ Tuồng từ bảy ảnh nhúng trong PDF bài trình bày của nhóm."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import pymupdf

from SourceCode.gallery import build, digest, load, retrieve

PDF_SHA = "5c660690e72e4bab6e7cbdf80aa3ad047d21d219f3ed2323680f94249093b867"


def replay(pdf: Path) -> dict[str, list[tuple[str, float]]]:
    """Cố định bản xuất vì chỉ số đối tượng PDF thay đổi khi xuất lại."""
    if digest(pdf) != PDF_SHA:
        raise ValueError("Sai phiên bản PDF")
    with TemporaryDirectory() as temp:
        folder = Path(temp)
        with pymupdf.open(pdf) as doc:
            for ref in (6, 90, 93, 191, 195, 196, 212):
                raw = doc.extract_image(ref)
                (folder / f"{ref}.jpeg").write_bytes(raw["image"])
        build(folder, folder / "index")
        engine, files = load(folder, folder / "index")
        key = digest(folder / "196.jpeg")
        result = {}
        for metric in ("euclidean", "cosine"):
            hits = retrieve(engine, files, key, metric, 6)["retrieved_evidence"]
            result[metric] = [(h["image_path"], h["distance"]) for h in hits]
        return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", type=Path)
    print(json.dumps(replay(parser.parse_args().pdf), indent=2))
