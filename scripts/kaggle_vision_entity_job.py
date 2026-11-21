"""CLI dieu phoi Kaggle T4 Vision Entity Extraction va keo output hop nhat ve local."""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "SourceCode"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from preprocessing.vision_entity_merger import merge_vision_entities  # noqa: E402
from retrieval.entity_space import EntityCatalogIndex  # noqa: E402

IMAGE_DATASET_REF = "mnhlfuch/viet-cultural-vqa"
LEXICON_DATASET_SLUG = "cs406-entity-lexicon-v1"
KERNEL_PREFIX = "cs406-vision-entities"


def _kaggle_username() -> str:
    """Doc username Kaggle tu ~/.kaggle/kaggle.json ma khong in secret."""
    cfg = Path.home() / ".kaggle" / "kaggle.json"
    if not cfg.is_file():
        raise FileNotFoundError("Thieu ~/.kaggle/kaggle.json")
    return json.loads(cfg.read_text(encoding="utf-8"))["username"]


def _run_cmd(cmd: list[str]) -> str:
    """Chay lenh he thong va tra ve stdout."""
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if proc.returncode != 0:
        raise RuntimeError(f"Command failed ({proc.returncode}): {' '.join(cmd)}\n{proc.stdout}\n{proc.stderr}")
    return proc.stdout.strip()


def prepare_and_push_dataset(catalog_dir: Path, stage_dir: Path) -> str:
    """Dong goi 4 file JSONL nhe (~15-30 MB) len Kaggle Dataset de kernel T4 doc."""
    user = _kaggle_username()
    ds_ref = f"{user}/{LEXICON_DATASET_SLUG}"
    ds_dir = stage_dir / "dataset"
    if ds_dir.exists():
        shutil.rmtree(ds_dir)
    ds_dir.mkdir(parents=True, exist_ok=True)

    for fname in ("entities.jsonl", "image_assets.jsonl", "gallery_items.jsonl", "audit_queue.jsonl"):
        src = catalog_dir / fname
        if not src.is_file():
            raise FileNotFoundError(f"Thieu {src}")
        shutil.copy2(src, ds_dir / fname)

    meta = {
        "title": "CS406 Entity Lexicon V1",
        "id": ds_ref,
        "licenses": [{"name": "Apache-2.0"}],
    }
    (ds_dir / "dataset-metadata.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")

    # Kiem xem dataset da ton tai hay chua
    probe = subprocess.run(["kaggle", "datasets", "status", ds_ref], capture_output=True, text=True)
    if probe.returncode == 0:
        out = _run_cmd(["kaggle", "datasets", "version", "-p", str(ds_dir), "-m", "Sync cleaned CS406 entity catalog", "-q"])
    else:
        out = _run_cmd(["kaggle", "datasets", "create", "-p", str(ds_dir), "-q"])
    print(f"[Dataset] {ds_ref} -> {out}", flush=True)
    import time
    for _ in range(18):
        st = subprocess.run(["kaggle", "datasets", "status", ds_ref], capture_output=True, text=True)
        txt = (st.stdout or "").lower()
        if st.returncode == 0 and ("ready" in txt or txt.strip()):
            break
        time.sleep(3)
    return ds_ref


def push_kernels(shards: int, mode: str, batch_size: int, stage_dir: Path, kernel_script: Path) -> list[str]:
    """Day cac Kaggle T4 script kernels va tra ve danh sach kernel ref."""
    user = _kaggle_username()
    ds_ref = f"{user}/{LEXICON_DATASET_SLUG}"
    src_script = kernel_script.read_text(encoding="utf-8")

    refs: list[str] = []
    for sid in range(shards):
        slug = f"{KERNEL_PREFIX}-shard-{sid}"
        kref = f"{user}/{slug}"
        kdir = stage_dir / f"kernel_s{sid}"
        if kdir.exists():
            shutil.rmtree(kdir)
        kdir.mkdir(parents=True, exist_ok=True)

        header_env = (
            "import os\n"
            f"os.environ['CS406_SHARD_ID'] = '{sid}'\n"
            f"os.environ['CS406_NUM_SHARDS'] = '{shards}'\n"
            f"os.environ['CS406_MODE'] = '{mode}'\n"
            f"os.environ['CS406_BATCH_SIZE'] = '{batch_size}'\n\n"
        )
        code_file = f"{slug}.py"
        generated_code = header_env + src_script
        compile(generated_code, code_file, "exec")
        (kdir / code_file).write_text(generated_code, encoding="utf-8")
        meta = {
            "id": kref,
            "title": f"CS406 Vision Entities Shard {sid}",
            "code_file": code_file,
            "language": "python",
            "kernel_type": "script",
            "is_private": True,
            "enable_gpu": True,
            "enable_tpu": False,
            "enable_internet": True,
            "dataset_sources": [IMAGE_DATASET_REF, ds_ref],
            "competition_sources": [],
            "kernel_sources": [],
            "model_sources": [],
            "machine_shape": "NvidiaTeslaT4",
        }
        (kdir / "kernel-metadata.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
        out = _run_cmd(["kaggle", "kernels", "push", "-p", str(kdir)])
        print(f"[Push] {kref} -> {out}")
        refs.append(kref)
    return refs


def check_status(shards: int) -> dict[str, str]:
    """Kiem tra trang thai cac kernel Kaggle dang chay."""
    user = _kaggle_username()
    statuses: dict[str, str] = {}
    for sid in range(shards):
        kref = f"{user}/{KERNEL_PREFIX}-shard-{sid}"
        proc = subprocess.run(["kaggle", "kernels", "status", kref], capture_output=True, text=True)
        statuses[kref] = (proc.stdout or proc.stderr).strip()
        print(f"[Status] {kref}: {statuses[kref]}")
    return statuses


def pull_and_merge(shards: int, catalog_dir: Path, raw_out: Path, merged_out: Path) -> None:
    """Tai file JSONL tu Kaggle T4 va hop nhat bang ID chuan hoa tai local."""
    user = _kaggle_username()
    raw_out.mkdir(parents=True, exist_ok=True)
    jsonl_files: list[Path] = []
    for sid in range(shards):
        kref = f"{user}/{KERNEL_PREFIX}-shard-{sid}"
        sdir = raw_out / f"s{sid}"
        sdir.mkdir(parents=True, exist_ok=True)
        out = _run_cmd(["kaggle", "kernels", "output", kref, "-p", str(sdir)])
        print(f"[Pull] {kref} -> {out}")
        jsonl_files.extend(sorted(sdir.glob("vision_entities_shard_*.jsonl")))

    if not jsonl_files:
        raise FileNotFoundError(f"Khong tim thay file vision_entities_shard_*.jsonl trong {raw_out}")

    summary = merge_vision_entities(
        base_catalog_dir=catalog_dir,
        vision_jsonl_paths=jsonl_files,
        output_dir=merged_out,
    )
    index = EntityCatalogIndex.from_directory(merged_out, verify_hashes=True)
    print(
        json.dumps(
            {
                "status": "READY",
                "merged_entities": len(index.entities),
                "merged_items": len(index.gallery_items),
                "summary": summary,
            },
            ensure_ascii=False,
            indent=2,
        )
    )


def main() -> int:
    """Diem vao CLI quan ly Kaggle Vision Entity Extraction."""
    parser = argparse.ArgumentParser(description="Orchestrate Kaggle T4 vision entity extraction.")
    parser.add_argument("action", choices=("launch", "status", "pull-merge"))
    parser.add_argument("--shards", type=int, default=2)
    parser.add_argument("--mode", choices=("full", "audit_only"), default="full")
    parser.add_argument("--batch-size", type=int, default=8)
    parser.add_argument("--skip-dataset", action="store_true", help="Khong upload lai dataset lexicon neu da ready.")
    parser.add_argument("--catalog", type=Path)
    parser.add_argument("--stage-dir", type=Path)
    parser.add_argument("--kernel-script", type=Path)
    parser.add_argument("--raw-out", type=Path)
    parser.add_argument("--merged-out", type=Path)
    args = parser.parse_args()

    if args.action == "launch":
        if args.stage_dir is None or (args.catalog is None and not args.skip_dataset):
            parser.error("launch cần --stage-dir và --catalog khi tạo dataset")
        if args.kernel_script is None or not args.kernel_script.is_file():
            parser.error("launch cần --kernel-script trỏ đến tệp Python")
        if not args.skip_dataset:
            prepare_and_push_dataset(args.catalog, args.stage_dir)
        push_kernels(args.shards, args.mode, args.batch_size, args.stage_dir, args.kernel_script)
    elif args.action == "status":
        check_status(args.shards)
    elif args.action == "pull-merge":
        if args.catalog is None or args.raw_out is None or args.merged_out is None:
            parser.error("pull-merge cần --catalog, --raw-out và --merged-out")
        pull_and_merge(args.shards, args.catalog, args.raw_out, args.merged_out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
