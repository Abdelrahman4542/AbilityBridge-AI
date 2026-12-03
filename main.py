"""Local web entry point for AbilityBridge."""
import argparse
import json
import logging
import math
import os
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Lock, Timer
from urllib.parse import parse_qs, urlsplit
import webbrowser

ROOT = Path(__file__).resolve().parent
STATIC = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/styles.css": ("styles.css", "text/css; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
}
MAX_IMAGE_BYTES = 8 * 1024 * 1024
MAX_IMAGE_PIXELS = 24_000_000


class Models:
    def __init__(self):
        self.locks = {name: Lock() for name in ("sign", "vision", "ocr")}
        self.instances = {}

    def analyze(self, mode, frame, query):
        with self.locks[mode]:
            if mode == "sign":
                from app.services.sign_service import SignLanguageService
                if mode not in self.instances:
                    self.instances[mode] = SignLanguageService()
                service = self.instances[mode]
                confidence = float(query.get("confidence", ["0.4"])[0])
                if not math.isfinite(confidence) or not 0.30 <= confidence <= 0.80:
                    raise ValueError("Choose a sign confidence between 30% and 80%.")
                return {"detections": service.detect(frame, confidence)[:3]}
            if mode == "vision":
                from app.services.vision_service import VisionService
                if mode not in self.instances:
                    self.instances[mode] = VisionService()
                service = self.instances[mode]
                prompts = [item.strip() for item in query.get("objects", [""])[0].split(",") if item.strip()]
                if len(prompts) > 8 or any(len(item) > 60 for item in prompts):
                    raise ValueError("Enter up to eight object names, 60 characters each.")
                if prompts:
                    detections = service.detect_open_vocabulary(frame, prompts)
                else:
                    detections = service.detect(frame)
                return {"detections": detections}
            from app.services.ocr_service import OCRService
            if mode not in self.instances:
                self.instances[mode] = OCRService()
            return {"lines": self.instances[mode].read(frame)}


MODELS = Models()


def decode_image(data):
    from io import BytesIO
    from PIL import Image, ImageOps, UnidentifiedImageError
    import numpy as np

    try:
        with Image.open(BytesIO(data), formats=("JPEG", "PNG", "WEBP")) as source:
            if source.width * source.height > MAX_IMAGE_PIXELS:
                raise ValueError("Image is too large. Choose an image under 24 megapixels.")
            image = ImageOps.exif_transpose(source).convert("RGB")
            image.thumbnail((1600, 1600), Image.Resampling.LANCZOS)
            return np.ascontiguousarray(np.asarray(image)[:, :, ::-1])
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as error:
        raise ValueError("Upload a readable JPG, PNG or WebP image.") from error


class Handler(BaseHTTPRequestHandler):
    def send_data(self, status, content_type, body):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass

    def json(self, status, value):
        self.send_data(status, "application/json; charset=utf-8", json.dumps(value, ensure_ascii=False).encode("utf-8"))

    def local_host(self):
        allowed = {f"127.0.0.1:{self.server.server_port}", f"localhost:{self.server.server_port}"}
        return self.headers.get("Host", "").lower() in allowed

    def do_GET(self):
        if not self.local_host():
            return self.json(HTTPStatus.FORBIDDEN, {"error": "Open the local AbilityBridge address."})
        path = urlsplit(self.path).path
        if path == "/api/status":
            return self.json(HTTPStatus.OK, {
                "sign": (ROOT / "models/arabic_sign_yolo/arabic_sign_best.pt").is_file(),
                "vision": (ROOT / "yolo11n.pt").is_file(),
            })
        if path in STATIC:
            name, mime = STATIC[path]
            return self.send_data(HTTPStatus.OK, mime, (ROOT / "frontend" / name).read_bytes())
        self.json(HTTPStatus.NOT_FOUND, {"error": "Page not found."})

    def read_body(self, maximum):
        try:
            size = int(self.headers.get("Content-Length", "0"))
        except ValueError as error:
            raise ValueError("Invalid request size.") from error
        if not 0 < size <= maximum:
            raise ValueError("The request is empty or too large.")
        return self.rfile.read(size)

    def do_POST(self):
        if not self.local_host() or self.headers.get("X-AbilityBridge") != "1":
            return self.json(HTTPStatus.FORBIDDEN, {"error": "Open the local AbilityBridge address."})
        url = urlsplit(self.path)
        mode = url.path.removeprefix("/api/")
        if url.path not in {"/api/sign", "/api/vision", "/api/ocr", "/api/speech"}:
            return self.json(HTTPStatus.NOT_FOUND, {"error": "Tool not found."})
        try:
            if mode == "speech":
                from app.services.tts_service import synthesize
                data = json.loads(self.read_body(32 * 1024))
                if not isinstance(data, dict):
                    raise ValueError("Invalid speech request.")
                self.send_data(HTTPStatus.OK, "audio/mpeg", synthesize(data.get("text")))
                return
            frame = decode_image(self.read_body(MAX_IMAGE_BYTES))
            result = MODELS.analyze(mode, frame, parse_qs(url.query))
            height, width = frame.shape[:2]
            result.update(width=width, height=height)
            self.json(HTTPStatus.OK, result)
        except ValueError as error:
            self.json(HTTPStatus.BAD_REQUEST, {"error": str(error)})
        except (ImportError, RuntimeError) as error:
            logging.warning("%s: %s", mode, error)
            self.json(HTTPStatus.SERVICE_UNAVAILABLE, {"error": str(error)})
        except Exception:
            logging.exception("Could not run %s", mode)
            self.json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": "Analysis failed. Check the terminal for details."})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()
    cache = ROOT / ".cache"
    os.environ.setdefault("YOLO_CONFIG_DIR", str(cache / "ultralytics"))
    existing_ocr = Path.home() / ".EasyOCR"
    ocr_models = ("craft_mlt_25k.pth", "arabic.pth")
    if not all((existing_ocr / "model" / name).is_file() for name in ocr_models):
        os.environ.setdefault("EASYOCR_MODULE_PATH", str(cache / "easyocr"))
    if not (Path.home() / ".cache" / "huggingface" / "hub" / "models--google--owlvit-base-patch32").is_dir():
        os.environ.setdefault("HF_HOME", str(cache / "huggingface"))
    with ThreadingHTTPServer(("127.0.0.1", args.port), Handler) as server:
        url = f"http://127.0.0.1:{server.server_port}/"
        print(f"AbilityBridge is running at {url}", flush=True)
        if not args.no_browser:
            Timer(0.25, webbrowser.open, args=(url,)).start()
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
