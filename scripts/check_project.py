"""Verify the AbilityBridge package and its runtime dependencies."""
import argparse
import ast
import importlib
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
REQUIRED = (
    "main.py", "frontend/index.html", "frontend/styles.css", "frontend/app.js",
    "setup_windows.bat", "run_app.bat", "requirements.txt", "train_sign_yolo.bat",
    "train_sign_yolo.py", "yolo11n.pt", "models/arabic_sign_yolo/arabic_sign_best.pt",
)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--core-only", action="store_true")
    args = parser.parse_args()
    failures = []
    missing = [name for name in REQUIRED if not (ROOT / name).is_file()]
    if missing:
        failures.append("Missing files: " + ", ".join(missing))
    for folder in ("app", "scripts", "tests", ""):
        for file in (ROOT / folder).glob("**/*.py" if folder else "*.py"):
            try:
                ast.parse(file.read_text(encoding="utf-8-sig"), filename=str(file))
            except (OSError, SyntaxError) as error:
                failures.append(str(error))
    suite = unittest.defaultTestLoader.discover(str(ROOT / "tests"))
    if not unittest.TextTestRunner(verbosity=1).run(suite).wasSuccessful():
        failures.append("Unit tests failed")
    if not args.core_only:
        for name in ("cv2", "numpy", "PIL", "yaml", "ultralytics", "easyocr", "edge_tts"):
            try:
                importlib.import_module(name)
            except Exception as error:
                failures.append(f"Dependency {name}: {error}")
    for failure in failures:
        print(f"FAIL {failure}", file=sys.stderr)
    if not failures:
        print("AbilityBridge diagnostics passed.")
    return int(bool(failures))


if __name__ == "__main__":
    raise SystemExit(main())
