from io import BytesIO
import unittest
from unittest.mock import Mock

from PIL import Image

from app.services.ocr_service import group_lines
from app.services.sign_service import ARABIC_LABELS, SignLanguageService
from main import decode_image


class SignModelTests(unittest.TestCase):
    def test_all_32_arsl_classes_are_mapped(self):
        self.assertEqual(len(ARABIC_LABELS), 32)
        self.assertEqual([ARABIC_LABELS[name] for name in ("al", "la", "toot", "ya", "yaa")], ["ال", "لا", "ة", "ئ", "ي"])

    def test_missing_checkpoint_reports_training_command(self):
        service = SignLanguageService(model_path="missing-test-checkpoint.pt")
        self.assertIsNone(service.yolo_model)
        with self.assertRaisesRegex(RuntimeError, "Run train_sign_yolo.bat"):
            service.detect(None)

    def test_detection_applies_threshold_and_returns_empty_list(self):
        service = SignLanguageService(model_path="missing-test-checkpoint.pt")
        service.yolo_model = Mock()
        service.yolo_model.predict.return_value = [Mock(boxes=[])]
        self.assertEqual(service.detect("frame", confidence=0.55), [])
        service.yolo_model.predict.assert_called_once_with(source="frame", conf=0.55, verbose=False)


class OCRTests(unittest.TestCase):
    def test_word_boxes_follow_each_line_reading_direction(self):
        def box(left, top, text):
            return ([(left, top), (left + 40, top), (left + 40, top + 20), (left, top + 20)], text, 0.9)

        result = group_lines([box(10, 70, "بالعالم"), box(100, 71, "مرحبا"), box(75, 20, "world"), box(10, 21, "Hello")])
        self.assertEqual([line["text"] for line in result], ["Hello world", "مرحبا بالعالم"])


class UploadTests(unittest.TestCase):
    def test_png_is_decoded_in_opencv_channel_order(self):
        data = BytesIO()
        Image.new("RGB", (4, 2), color=(230, 100, 30)).save(data, format="PNG")
        frame = decode_image(data.getvalue())
        self.assertEqual(frame.shape, (2, 4, 3))
        self.assertEqual(frame[0, 0].tolist(), [30, 100, 230])

    def test_jpeg_exif_orientation_matches_browser_preview(self):
        data = BytesIO()
        exif = Image.Exif()
        exif[274] = 6
        Image.new("RGB", (6, 3)).save(data, format="JPEG", exif=exif)
        self.assertEqual(decode_image(data.getvalue()).shape, (6, 3, 3))

    def test_invalid_image_is_a_client_error(self):
        with self.assertRaisesRegex(ValueError, "readable"):
            decode_image(b"invalid image")


if __name__ == "__main__":
    unittest.main()
