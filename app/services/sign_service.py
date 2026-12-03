"""Recognize Arabic static signs with the supplied ArSL 2022 checkpoint."""
from pathlib import Path

ARABIC_LABELS = {
    "ain": "ع", "al": "ال", "aleff": "ا", "bb": "ب", "dal": "د",
    "dha": "ظ", "dhad": "ض", "fa": "ف", "gaaf": "ق",
    "ghain": "غ", "ha": "ه", "haa": "ح", "jeem": "ج",
    "kaaf": "ك", "khaa": "خ", "la": "لا", "laam": "ل", "meem": "م",
    "nun": "ن", "ra": "ر", "saad": "ص", "seen": "س",
    "sheen": "ش", "ta": "ت", "taa": "ط", "thaa": "ث", "toot": "ة",
    "thal": "ذ", "waw": "و", "ya": "ئ", "yaa": "ي", "zay": "ز",
}


class SignLanguageService:
    def __init__(self, model_path="models/arabic_sign_yolo/arabic_sign_best.pt"):
        root = Path(__file__).resolve().parents[2]
        self.model_path = root / model_path
        self.yolo_model = None
        self.load_error = None
        self._load_model()

    def _load_model(self):
        if not self.model_path.is_file():
            self.load_error = "The trained ArSL model is missing. Run train_sign_yolo.bat first."
            return
        try:
            from ultralytics import YOLO
            detector = YOLO(str(self.model_path))
            names = detector.names
            labels = names.values() if isinstance(names, dict) else names
            labels = list(labels)
            if len(labels) != 32 or set(labels) != set(ARABIC_LABELS):
                raise ValueError("Checkpoint must contain the expected 32 ArSL 2022 classes")
            self.yolo_model = detector
        except Exception as error:
            self.load_error = f"Could not load the ArSL checkpoint: {type(error).__name__}: {error}"

    def detect(self, frame, confidence=0.4):
        if self.yolo_model is None:
            raise RuntimeError(self.load_error)
        result = self.yolo_model.predict(source=frame, conf=confidence, verbose=False)[0]
        detections = []
        if result.boxes is not None:
            for box in result.boxes:
                name = result.names[int(box.cls.item())]
                detections.append({
                    "class_name": name,
                    "label": ARABIC_LABELS[name],
                    "confidence": float(box.conf.item()),
                    "bbox": [int(value) for value in box.xyxy[0].tolist()],
                })
        return sorted(detections, key=lambda item: item["confidence"], reverse=True)
