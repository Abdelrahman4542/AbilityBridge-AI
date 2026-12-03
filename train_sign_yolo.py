"""Train the ArSL 2022 32-class Arabic sign detector from a local YOLO dataset."""
from __future__ import annotations
import argparse
from collections import Counter
from pathlib import Path
import os
import shutil
from tempfile import NamedTemporaryFile
import yaml

ROOT = Path(__file__).resolve().parent
DEFAULT_DATASET = ROOT / "datasets" / "sign_language" / "datasets"
DEFAULT_WEIGHTS = ROOT / "yolo11n.pt"
OUTPUT_DIR = ROOT / "models" / "arabic_sign_yolo"
EXPECTED_NAMES = [
    "ain", "al", "aleff", "bb", "dal", "dha", "dhad", "fa", "gaaf", "ghain",
    "ha", "haa", "jeem", "kaaf", "khaa", "la", "laam", "meem", "nun", "ra",
    "saad", "seen", "sheen", "ta", "taa", "thaa", "thal", "toot", "waw", "ya",
    "yaa", "zay",
]
IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}

def parse_args():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset-dir", type=Path, default=DEFAULT_DATASET)
    parser.add_argument("--model", type=Path, default=DEFAULT_WEIGHTS)
    parser.add_argument("--epochs", type=int, default=100)
    parser.add_argument("--imgsz", type=int, default=640)
    parser.add_argument("--batch", type=int, default=8)
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--device", default="", help="0 for first NVIDIA GPU, cpu, or auto")
    parser.add_argument("--name", default="arsl2022")
    return parser.parse_args()

def validate_dataset(dataset: Path):
    yaml_file = dataset / "sign.yaml"
    if not yaml_file.is_file():
        raise SystemExit(f"Dataset YAML missing: {yaml_file}")
    config = yaml.safe_load(yaml_file.read_text(encoding="utf-8-sig")) or {}
    names = config.get("names")
    nc = int(config.get("nc", 0))
    if not isinstance(names, list) or nc != len(names):
        raise SystemExit("sign.yaml must define nc and a names list of equal length.")
    names = [str(n).strip() for n in names]
    if names != EXPECTED_NAMES:
        raise SystemExit(
            "Class order in sign.yaml does not match this app's Arabic label mapping.\n"
            f"Expected: {EXPECTED_NAMES}\nFound:    {names}"
        )
    class_counts = Counter()
    split_stats = {}
    for split in ("train", "valid"):
        image_dir = dataset / split / "images"
        label_dir = dataset / split / "labels"
        if not image_dir.is_dir() or not label_dir.is_dir():
            raise SystemExit(f"Missing {split}/images or {split}/labels under {dataset}")
        images = [p for p in image_dir.rglob("*") if p.is_file() and p.suffix.lower() in IMAGE_SUFFIXES]
        labels = list(label_dir.rglob("*.txt"))
        if not images or not labels:
            raise SystemExit(f"{split}: found {len(images)} images and {len(labels)} label files.")
        label_stems = {p.stem for p in labels}
        matched = sum(1 for p in images if p.stem in label_stems)
        if matched == 0:
            raise SystemExit(f"{split}: no image filenames match label filenames.")
        for label in labels:
            for line_no, line in enumerate(label.read_text(encoding="utf-8-sig").splitlines(), 1):
                if not line.strip():
                    continue
                fields = line.split()
                if len(fields) != 5:
                    raise SystemExit(f"{label}:{line_no}: expected YOLO detection row: class x_center y_center width height")
                try:
                    cid = int(fields[0]); x, y, w, h = map(float, fields[1:])
                except ValueError:
                    raise SystemExit(f"{label}:{line_no}: non-numeric YOLO annotation")
                if not 0 <= cid < len(names):
                    raise SystemExit(f"{label}:{line_no}: class id {cid} outside 0..31")
                if not (0 <= x <= 1 and 0 <= y <= 1 and 0 < w <= 1 and 0 < h <= 1):
                    raise SystemExit(f"{label}:{line_no}: invalid normalized bounding box")
                class_counts[cid] += 1
        split_stats[split] = (len(images), len(labels), matched)
    if not class_counts:
        raise SystemExit("No non-empty detection annotations found.")
    absent = [names[i] for i in range(len(names)) if class_counts[i] == 0]
    if absent:
        raise SystemExit("No training/validation boxes for classes: " + ", ".join(absent))
    return names, split_stats, class_counts

def main():
    args = parse_args()
    dataset = args.dataset_dir.resolve()
    names, stats, counts = validate_dataset(dataset)
    weights = args.model if args.model.is_absolute() else (ROOT / args.model).resolve()
    if not weights.is_file():
        raise SystemExit(f"Base YOLO weights missing: {weights}")
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    config = yaml.safe_dump({
        "path": str(dataset),
        "train": str(dataset / "train" / "images"),
        "val": str(dataset / "valid" / "images"),
        "nc": len(names), "names": names,
    }, sort_keys=False, allow_unicode=True)
    print("=" * 68)
    print("ABILITYBRIDGE AI — ArSL 2022 YOLO TRAINING")
    print(f"Dataset: {dataset}")
    for split, (nimg, nlab, matched) in stats.items():
        print(f"{split}: {nimg} images | {nlab} label files | {matched} matching image-label names")
    print(f"Classes: {len(names)} | annotated boxes: {sum(counts.values())}")
    print(f"Base weights: {weights}")
    print("=" * 68, flush=True)
    try:
        from ultralytics import YOLO
    except Exception as exc:
        raise SystemExit(f"Could not import Ultralytics: {exc}. Run setup_windows.bat first.")
    model = YOLO(str(weights))
    with NamedTemporaryFile(mode="w", encoding="utf-8", suffix=".yaml", dir=OUTPUT_DIR, delete=False) as config_file:
        config_file.write(config)
    data_yaml = Path(config_file.name)
    try:
        model.train(
            data=str(data_yaml), epochs=args.epochs, imgsz=args.imgsz,
            batch=args.batch, workers=args.workers, device=args.device or None,
            project=str(OUTPUT_DIR / "runs"), name=args.name, exist_ok=False,
            patience=20, pretrained=True, plots=True, cache=False, amp=True,
            verbose=True,
        )
        best = Path(model.trainer.best)
    finally:
        data_yaml.unlink(missing_ok=True)
    if not best.is_file():
        raise SystemExit(f"Training ended but best.pt was not found at {best}")
    final = OUTPUT_DIR / "arabic_sign_best.pt"
    with NamedTemporaryFile(dir=OUTPUT_DIR, suffix=".pt", delete=False) as pending_file:
        pending = Path(pending_file.name)
    try:
        shutil.copy2(best, pending)
        os.replace(pending, final)
    finally:
        pending.unlink(missing_ok=True)
    print("\nTRAINING COMPLETE")
    print(f"Application checkpoint: {final}")
    print("Restart run_app.bat to load the trained model.")

if __name__ == "__main__":
    main()
