"""Arabic/English printed-text OCR using EasyOCR."""
from pathlib import Path
from unicodedata import bidirectional


def group_lines(results):
    boxes = []
    for polygon, text, confidence in results:
        if not text.strip():
            continue
        left, top = (min(point[axis] for point in polygon) for axis in (0, 1))
        bottom = max(point[1] for point in polygon)
        boxes.append((left, (top + bottom) / 2, bottom - top, text.strip(), float(confidence)))

    rows = []
    for box in sorted(boxes, key=lambda item: item[1]):
        previous = rows[-1][0] if rows else None
        if previous is None or abs(previous[1] - box[1]) > min(previous[2], box[2]) / 2:
            rows.append([])
        rows[-1].append(box)

    lines = []
    for row in rows:
        directions = [bidirectional(char) for item in row for char in item[3]]
        rtl = directions.count("AL") + directions.count("R") > directions.count("L")
        row.sort(key=lambda item: item[0], reverse=rtl)
        lines.append({
            "text": " ".join(item[3] for item in row),
            "confidence": sum(item[4] for item in row) / len(row),
        })
    return lines


class OCRService:
    def __init__(self, languages=("ar", "en"), gpu=None):
        self.languages = list(languages)
        self.gpu = gpu
        self.reader = None

    def _load(self):
        if self.reader is not None:
            return
        try:
            import easyocr
            import torch

            use_gpu = torch.cuda.is_available() if self.gpu is None else self.gpu
            self.reader = easyocr.Reader(self.languages, gpu=use_gpu, verbose=False)
        except Exception as error:
            raise RuntimeError(
                f"EasyOCR could not start. Its first run may need to download model files. {error}"
            ) from error

    def read(self, image):
        self._load()
        if isinstance(image, Path):
            image = str(image)
        return group_lines(self.reader.readtext(image, detail=1, paragraph=False))
