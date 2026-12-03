# AbilityBridge AI

AbilityBridge AI is a local web app for static Arabic sign recognition, object detection with Arabic narration, and reading printed Arabic or English from images. Its English dashboard opens all three tools in a responsive browser interface.

## Contents

- [Quick start on Windows](#quick-start-on-windows)
- [Using the dashboard](#using-the-dashboard)
- [Models and datasets](#models-and-datasets)
- [Sign model training and validation](#sign-model-training-and-validation)
- [Settings and data handling](#settings-and-data-handling)
- [Project layout and local API](#project-layout-and-local-api)
- [Diagnostics and troubleshooting](#diagnostics-and-troubleshooting)

## Quick start on Windows

### Requirements

- Windows with **64-bit Python 3.12** and a current desktop browser such as Edge or Chrome. [Python for Windows](https://www.python.org/downloads/windows/)
- A writable project folder and an internet connection for installing dependencies and downloading models on first use.
- A webcam for live features. Each tool also accepts uploaded images.
- An Arabic voice available to the browser for local Arabic speech. The online voice is an optional alternative.

### Install and launch

1. Extract the full ZIP to a writable folder. Open **Command Prompt** in the folder containing `setup_windows.bat`.
2. Run setup once. It creates `.venv`, installs the requirements, and records installation details in `setup_log.txt`.

   ```bat
   setup_windows.bat
   ```

3. Launch the app.

   ```bat
   run_app.bat
   ```

4. The dashboard opens at [http://127.0.0.1:8765/](http://127.0.0.1:8765/). Keep the launch window open while using the app. Press **Ctrl+C** in that window to stop the server.
5. Choose a module card. When using **Start camera**, grant camera access for the local page if your browser prompts you.

If port `8765` is busy, use `run_app.bat --port 8766` and open `http://127.0.0.1:8766/`. Use `run_app.bat --no-browser` to start the server and open the URL yourself.

### Install manually

These commands are for Command Prompt and assume the Windows Python launcher is available.

```bat
py -3.12 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe main.py
```

## Using the dashboard

All three modules accept **JPG, PNG, and WebP** images up to **8 MiB** and **24 megapixels**. Camera frames and uploaded images use the same local inference services.

### Sign recognition

- Start the camera or upload an image of a static Arabic sign. In live mode, the same leading sign must appear in two consecutive analyzed frames before **Add sign** becomes available.
- Review the detected Arabic token and confidence score, then select **Add sign** to append it to **Your text**. Type directly or use **Space**, **Backspace**, and **Clear** to edit.
- **Read aloud** reads the composed text. With an empty editor, it can read the current eligible sign.
- The model recognizes individual static letter signs and related tokens for fingerspelling. Continuous signing, moving gestures, and sentence translation are outside its scope.

### Object detection

- Start the camera for live detection, or upload a photo. The app draws bounding boxes and shows English labels with confidence scores.
- **Auto-describe in Arabic** starts enabled. Narration begins after the first successful live detection and responds to changes in the detected objects or their counts. Clear the checkbox to stop automatic narration and save that preference in the browser.
- **Describe in Arabic** reads the current result on demand, including for uploaded photos. **Stop reading** stops the current utterance.
- The standard detector recognizes 80 COCO categories. For example, it can identify people, cars, chairs, and bottles. [COCO detection classes](https://docs.ultralytics.com/datasets/detect/coco/)

#### Optional custom object search

Install the extra dependency from the project folder and restart the app.

```bat
.venv\Scripts\python.exe -m pip install -r requirements-vision.txt
```

Open **Find specific objects**, enter English names separated by commas, and select **Search image**. For example, enter `backpack, keys, wallet`. The app accepts up to eight names of 60 characters each. You can search an uploaded image or a camera frame. With a camera running, select **Resume live analysis** to return to the standard detector. The first custom search downloads the OWL-ViT model. [Google OWL-ViT model card](https://huggingface.co/google/owlvit-base-patch32)

### Text reader

- Upload a photo or start the camera and choose **Capture and read text**.
- Review and edit the extracted text. Use **Read aloud** to hear it and **Stop reading** to stop playback.
- The reader handles printed Arabic and English. Use a sharp, well-lit image and verify the recognized text before relying on it.

## Models and datasets

| Component | Model or speech engine | Availability |
| --- | --- | --- |
| Arabic sign detection | Ultralytics **YOLO11n**, fine-tuned for 32 ArSL21L letter-sign classes. The app loads `models/arabic_sign_yolo/arabic_sign_best.pt`. | Bundled |
| Standard object detection | Ultralytics **YOLO11n** pretrained for 80 COCO categories. The project-root `yolo11n.pt` also initializes sign-model retraining. [Ultralytics YOLO11 documentation](https://docs.ultralytics.com/models/yolo11/) | Bundled |
| Custom object search | Google **OWL-ViT Base Patch32** (`google/owlvit-base-patch32`) for text-prompted, open-vocabulary object detection. [Model card](https://huggingface.co/google/owlvit-base-patch32) | Optional installation and first-use download |
| Text detection | EasyOCR **CRAFT**, using `craft_mlt_25k.pth` to locate text in images. | Downloaded on first use if uncached |
| Text recognition | EasyOCR **Arabic Gen 1**, using `arabic.pth` with both Arabic (`ar`) and English (`en`) enabled. [EasyOCR model configuration](https://github.com/JaidedAI/EasyOCR/blob/master/easyocr/config.py) | Downloaded on first use if uncached |
| Device speech | Browser speech synthesis with voices available on the device. | Default speech source |
| Online speech | Microsoft Edge neural voices via `edge-tts`. Arabic uses `ar-EG-SalmaNeural` and English uses `en-US-JennyNeural`. [edge-tts project](https://github.com/rany2/edge-tts) | Optional, requires internet access |

The sign dataset is **ArSL21L**, published in 2022 and called **ArSL 2022** in the project’s training files. The original project archive contains 14,202 annotated images split into 9,955 training images and 4,247 validation images. The release ZIP includes the trained checkpoint. Use the original project archive for the prepared training split. [ArSL21L dataset record, DOI 10.17632/f63xhm286w.1](https://data.mendeley.com/datasets/f63xhm286w/1)

ArSL21L uses class identifiers such as `aleff`, `bb`, and `laam`. AbilityBridge maps those identifiers to editable Arabic tokens such as `ا`, `ب`, and `ل`. The complete mapping is in [`app/services/sign_service.py`](app/services/sign_service.py).

## Sign model training and validation

### Prepare the data

Install the project dependencies first. Use the annotated ArSL21L files from the original project archive, organized as follows.

```text
datasets/sign_language/datasets/
├── sign.yaml
├── train/
│   ├── images/
│   └── labels/
└── valid/
    ├── images/
    └── labels/
```

The label files use YOLO detection format. Keep one text file per image with matching filename stems, using `class_id x_center y_center width height` for each box. Coordinates and dimensions are normalized to the image size. Preserve the 32-class order in `sign.yaml`. The trainer checks the split layout, annotation ranges, and class coverage. [Ultralytics detection dataset format](https://docs.ultralytics.com/datasets/detect/)

### Train and load the new checkpoint

Run the default training command when the dataset is in the layout above.

```bat
train_sign_yolo.bat
```

To use a dataset directory somewhere else, pass the exact folder that contains `sign.yaml`.

```bat
train_sign_yolo.bat --dataset-dir "C:\path\to\datasets"
```

By default, training starts from `yolo11n.pt` with a 100-epoch limit, a 640-pixel training image size, a batch size of 8, and two data-loading workers. For CPU training or lower-memory configurations, run `train_sign_yolo.bat --device cpu --batch 4 --workers 0` and allow more time. Run `train_sign_yolo.bat --help` to see all supported options.

Training writes its outputs under `models/arabic_sign_yolo/runs/` and replaces `models/arabic_sign_yolo/arabic_sign_best.pt` with the run’s best checkpoint when training succeeds. Restart the app to load the new checkpoint.

### Bundled checkpoint results

The included sign checkpoint used YOLO11n and Ultralytics 8.4.216. The original run completed 96 epochs. Its best checkpoint matches the validation row at epoch 76.

| Bounding-box validation metric | Result |
| --- | ---: |
| Precision | 97.87% |
| Recall | 97.25% |
| mAP@0.50 | 99.08% |
| mAP@0.50–0.95 | 83.32% |

These scores describe performance on the archived validation split. Live results depend on lighting, framing, camera quality, and how the sign is held.

## Settings and data handling

| Setting | Choices and default |
| --- | --- |
| Appearance | Dark or Light. Default is Dark. |
| Text size | Standard or Large. Default is Standard. |
| Minimum sign confidence | 30%–80%. Default is 40%. |
| Preferred camera | Front or Rear, subject to device availability. Default is Front. |
| Voice source | Device voice or online Arabic and English voices. Default is Device voice. |
| Auto-describe in Arabic | Object detection only. On by default. |

- The server listens on `127.0.0.1`. Camera frames and uploaded images travel from the browser to that local server for inference. The app processes them in memory.
- The app stores settings and the automatic narration preference in browser local storage. Extracted and composed text stays in the current page session.
- In online voice mode, the app sends text to Microsoft for synthesis, including automatic object descriptions when enabled. The app caps online requests at 1,200 characters and attempts device speech if online playback fails.
- EasyOCR reuses `%USERPROFILE%\.EasyOCR\model\` when both required files are present there. Otherwise, its default application cache is `.cache/easyocr/model/`. The default project-local Hugging Face cache is `.cache/huggingface/`, with reuse of an existing OWL-ViT cache when available. Cache environment variables can override these defaults.

## Project layout and local API

The frontend uses HTML, CSS, and JavaScript. A Python HTTP server serves the interface and runs inference on demand. Ultralytics, PyTorch, EasyOCR, and optionally Transformers provide the inference stack. Pillow, OpenCV, and NumPy handle image decoding and representation.

```text
AbilityBridge-AI/
├── main.py                          Local HTTP server and API
├── frontend/                       Dashboard and tools
├── app/services/                   Sign, vision, OCR, and online TTS
├── models/arabic_sign_yolo/
│   └── arabic_sign_best.pt           Fine-tuned sign model
├── yolo11n.pt                       Standard object detector and training base
├── requirements.txt                Core Python dependencies
├── requirements-vision.txt         Optional custom-search dependency
├── setup_windows.bat                Creates the environment and installs packages
├── run_app.bat                      Launches the local app
├── train_sign_yolo.bat              Launches sign-model retraining
├── train_sign_yolo.py               Validates training data and runs YOLO training
├── check_project.bat                Runs project diagnostics
├── scripts/check_project.py         Checks files, imports, and tests
└── tests/                          Automated Python tests
```

| Local endpoint | Request and result |
| --- | --- |
| `GET /api/status` | Returns whether the bundled sign and object weight files are present. |
| `POST /api/sign` | Accepts image bytes and an optional `confidence` query parameter. Returns up to three detections. |
| `POST /api/vision` | Accepts image bytes and an optional comma-separated `objects` query parameter for OWL-ViT. Returns detections. |
| `POST /api/ocr` | Accepts image bytes and returns recognized lines with confidence scores. |
| `POST /api/speech` | Accepts JSON of the form `{"text":"Hello"}` and returns MP3 audio. |

The POST routes require the header `X-AbilityBridge: 1`. Image responses include the dimensions of the processed image for overlay placement. Device speech runs in the browser.

## Diagnostics and troubleshooting

Run diagnostics from the extracted project folder.

```bat
check_project.bat
```

The check verifies files, Python syntax, standard dependency imports, and automated tests for the sign model interface, OCR reading order, and image decoding.

| Symptom | What to check |
| --- | --- |
| Setup fails | Confirm Python 3.12 is 64-bit and review `setup_log.txt`. If `.venv` was created with a different Python version, move that folder aside and rerun setup. |
| The browser cannot connect | Keep the launch window running and open the address it prints. If the port is busy, try `run_app.bat --port 8766`. |
| The camera does not start | Allow access in the browser for the local page. Close other apps that are using the camera or try the other camera preference. Use an upload to check inference separately. |
| Arabic speech is silent or unavailable | Check the device volume, browser audio, and availability of an Arabic speech voice. In Object detection, check **Auto-describe in Arabic**. To use Microsoft’s online voices, select the online option under **Voice source**. |
| OCR or custom search stalls on first use | Verify internet access and free disk space for the model download. Confirm that custom search dependencies were installed into the project’s `.venv`. |
| A sign or object model is reported missing | Extract the ZIP again with its directory structure so both bundled weight files are in the paths shown above. Restart the app after restoring a checkpoint. |
| Recognition results look wrong | Improve lighting and framing. For signs, keep the full hand in view and hold the pose steady. For OCR, try a closer image and review the editable result. |

