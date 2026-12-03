"use strict";
const $ = (id) => document.getElementById(id);
const camera = $("video"), image = $("image"), overlay = $("overlay");
const editor = $("transcript"), ocrText = $("ocr-text"), prompts = $("prompts");
const autoSpeak = $("auto-speak");
const AUTO_SPEAK_PREFERENCE = "abilitybridge.vision-auto-speak";
const actions = { camera: $("camera"), analyze: $("analyze"), search: $("prompt-search"), add: $("add"), speak: $("speak"), stop: $("stop-speech") };
const modes = {
  sign: ["Turn signs into text", "Recognize a static Arabic sign from your camera or a photo.", "Keep your hand visible and centered in the frame.", "Detected sign", "Review the result before adding it to your text."],
  vision: ["Identify objects", "Find objects in a photo or live camera feed.", "", "Detected objects", ""],
  ocr: ["Read text from an image", "Extract printed Arabic or English and read it aloud.", "Keep the text sharp and evenly lit.", "Extracted text", ""]
};
const arabicObjectNames = new Map(Object.entries({
  "person": "شخص",
  "bicycle": "دراجة",
  "car": "سيارة",
  "motorcycle": "دراجة نارية",
  "sports ball": "كرة رياضية",
  "frisbee": "قرص طائر",
  "skis": "زلاجات",
  "snowboard": "لوح تزلج على الثلج",
  "kite": "طائرة ورقية",
  "baseball bat": "مضرب بيسبول",
  "baseball glove": "قفاز بيسبول",
  "skateboard": "لوح تزلج",
  "surfboard": "لوح ركوب الأمواج",
  "tennis racket": "مضرب تنس",
  "parking meter": "عداد انتظار السيارات",
  "airplane": "طائرة",
  "bus": "أتوبيس",
  "train": "قطار",
  "truck": "شاحنة",
  "boat": "قارب",
  "traffic light": "إشارة مرور",
  "fire hydrant": "صنبور إطفاء",
  "stop sign": "علامة توقف",
  "bench": "مقعد",
  "bird": "طائر",
  "cat": "قطة",
  "dog": "كلب",
  "horse": "حصان",
  "sheep": "خروف",
  "cow": "بقرة",
  "elephant": "فيل",
  "bear": "دب",
  "zebra": "حمار وحشي",
  "giraffe": "زرافة",
  "backpack": "حقيبة ظهر",
  "umbrella": "مظلة",
  "handbag": "حقيبة يد",
  "tie": "رابطة عنق",
  "suitcase": "حقيبة سفر",
  "bottle": "زجاجة",
  "wine glass": "كأس",
  "cup": "كوب",
  "fork": "شوكة",
  "knife": "سكين",
  "spoon": "ملعقة",
  "bowl": "وعاء",
  "banana": "موزة",
  "apple": "تفاحة",
  "sandwich": "شطيرة",
  "orange": "برتقالة",
  "broccoli": "بروكلي",
  "carrot": "جزرة",
  "hot dog": "هوت دوج",
  "pizza": "بيتزا",
  "donut": "دونات",
  "cake": "كعكة",
  "chair": "كرسي",
  "couch": "أريكة",
  "potted plant": "نبات في أصيص",
  "bed": "سرير",
  "dining table": "طاولة طعام",
  "toilet": "مرحاض",
  "tv": "تلفاز",
  "laptop": "حاسوب محمول",
  "mouse": "فأرة",
  "remote": "جهاز تحكم",
  "keyboard": "لوحة مفاتيح",
  "cell phone": "هاتف محمول",
  "microwave": "ميكروويف",
  "oven": "فرن",
  "toaster": "محمصة",
  "sink": "حوض",
  "refrigerator": "ثلاجة",
  "book": "كتاب",
  "clock": "ساعة",
  "vase": "مزهرية",
  "scissors": "مقص",
  "teddy bear": "دبدوب",
  "hair drier": "مجفف شعر",
  "toothbrush": "فرشاة أسنان",
  "wallet": "محفظة",
  "eyeglasses": "نظارة",
  "glasses": "نظارة",
  "medicine box": "علبة دواء",
  "remote control": "ريموت كنترول",
  "keys": "مفاتيح",
  "key": "مفتاح",
  "watch": "ساعة يد",
  "tablet": "جهاز لوحي",
  "charger": "شاحن",
  "headphones": "سماعة رأس",
  "earbuds": "سماعات أذن",
  "power bank": "بطارية متنقلة",
  "computer monitor": "شاشة كمبيوتر",
  "monitor": "شاشة"
}));
const settings = { theme: "dark", font: "standard", threshold: "0.4", "camera-facing": "user", voice: "device" };
const frameCanvas = document.createElement("canvas");
const number = new Intl.NumberFormat("en", { style: "percent", maximumFractionDigits: 0 });
const audio = new Audio();
const state = {
  mode: "", revision: 0, upload: null, uploadUrl: "", stream: null, opening: false,
  singleSearch: false, request: null, timer: 0, best: null, streak: 0,
  visionDescription: "", lastSpoken: "", speech: null, speechIsAutomatic: false, audioUrl: "", available: {}
};

function status(text = "", error = false, id = "status") {
  const node = $(id);
  if (node.textContent !== text) node.textContent = text;
  node.classList.toggle("error", error);
}

function speechText() {
  if (state.mode === "sign") return editor.value.trim() || ((!state.stream || state.streak >= 2) ? state.best?.label : "") || "";
  if (state.mode === "ocr") return ocrText.value.trim();
  return state.visionDescription;
}

function updateControls() {
  const ready = !!state.upload || !!state.stream && camera.readyState >= 2;
  const live = !!state.stream && state.mode !== "ocr" && !state.singleSearch;
  actions.camera.textContent = state.stream ? "Stop camera" : "Start camera";
  actions.camera.disabled = state.opening;
  actions.analyze.hidden = !ready || live;
  actions.analyze.disabled = !!state.request;
  actions.analyze.textContent = state.stream
    ? (state.mode === "ocr" ? "Capture and read text" : "Resume live analysis")
    : (state.mode === "ocr" ? "Read image" : "Analyze image");
  actions.search.disabled = !ready || !prompts.value.trim() || !!state.request && !live;
  actions.add.disabled = !state.best || !!state.stream && state.streak < 2;
  actions.speak.disabled = !speechText();
  actions.speak.textContent = state.mode === "vision" ? "Describe in Arabic" : "Read aloud";
  actions.stop.disabled = !state.speech;
}

function resetResult() {
  state.best = null;
  state.streak = 0;
  state.visionDescription = "";
  state.lastSpoken = "";
  $("letter").textContent = "—";
  $("prediction-label").textContent = "Waiting for an image";
  $("confidence").textContent = "";
  $("objects").replaceChildren();
  $("vision-empty").hidden = false;
  $("vision-empty").textContent = "Detected objects will appear here.";
  ocrText.value = "";
  overlay.hidden = true;
}

function clearSource() {
  if (state.speechIsAutomatic) stopSpeech();
  state.revision++;
  clearTimeout(state.timer);
  state.request?.abort();
  state.request = null;
  state.opening = false;
  state.stream?.getTracks().forEach((track) => track.stop());
  state.stream = null;
  camera.srcObject = null;
  state.upload = null;
  if (state.uploadUrl) URL.revokeObjectURL(state.uploadUrl);
  state.uploadUrl = "";
  state.singleSearch = false;
  image.removeAttribute("src");
  image.hidden = camera.hidden = true;
  $("placeholder").hidden = false;
  $("source-badge").hidden = true;
  resetResult();
  status();
  updateControls();
}

function showMode(event) {
  const hash = location.hash.slice(1);
  const isTool = Object.hasOwn(modes, hash);
  const mode = isTool ? hash : "home";
  if (mode === state.mode) return;
  stopSpeech();
  state.mode = mode;
  clearSource();
  $("dashboard").hidden = isTool;
  $("tool-view").hidden = !isTool;
  if (isTool) {
    const ids = ["tool-title", "tool-description", "source-hint", "result-title", "result-hint"];
    ids.forEach((id, index) => {
      const node = $(id);
      node.textContent = modes[mode][index];
      node.hidden = !node.textContent;
    });
  }
  for (const tool of Object.keys(modes)) {
    $(tool + "-result").hidden = tool !== mode;
  }
  for (const link of document.querySelectorAll("nav [data-mode]")) {
    if (link.dataset.mode === mode) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  }
  if (event) {
    $(isTool ? "tool-title" : "dashboard-title").focus({ preventScroll: true });
    window.scrollTo(0, 0);
  }
  updateAvailability();
}

function updateAvailability() {
  if (state.available[state.mode] === false && !state.upload && !state.stream) {
    status("The model file is missing. Check the setup instructions.", true);
  }
}

function showSource(element, badge) {
  $("placeholder").hidden = true;
  element.hidden = false;
  $("source-badge").textContent = badge;
  $("source-badge").hidden = false;
}

async function toggleCamera() {
  if (state.stream) {
    stopSpeech();
    clearSource();
    status("Camera stopped.");
    return;
  }
  if (!navigator.mediaDevices?.getUserMedia) {
    status("Camera access requires a supported browser and a local or HTTPS page.", true);
    return;
  }
  clearSource();
  const revision = state.revision;
  state.opening = true;
  status("Waiting for camera permission…");
  updateControls();
  try {
    const stream = await navigator.mediaDevices.getUserMedia({
      video: { facingMode: { ideal: $("camera-facing").value }, width: { ideal: 960 }, height: { ideal: 720 } },
      audio: false
    });
    if (revision !== state.revision) {
      stream.getTracks().forEach((track) => track.stop());
      return;
    }
    state.stream = stream;
    for (const track of stream.getVideoTracks()) {
      track.addEventListener("ended", () => {
        if (state.stream !== stream) return;
        clearSource();
        status("Camera disconnected. Try starting it again.", true);
      });
    }
    camera.srcObject = stream;
    showSource(camera, "Camera");
    await camera.play();
    if (revision !== state.revision) return;
    status(state.mode === "ocr" ? "Point the camera at the text and choose Capture and read text." : "Analyzing the camera feed…");
    if (state.mode !== "ocr") void analyze({ live: true });
  } catch (error) {
    if (revision !== state.revision) return;
    clearSource();
    status(error.name === "NotAllowedError" ? "Camera access was denied. Allow access in the browser or upload an image." : "Could not start the camera. Check the connection or upload an image.", true);
  } finally {
    if (revision === state.revision) {
      state.opening = false;
      updateControls();
    }
  }
}

async function upload(file) {
  if (!file) return;
  if (!["image/jpeg", "image/png", "image/webp"].includes(file.type) || file.size > 8 * 1024 * 1024) {
    status("Choose a JPG, PNG or WebP image up to 8 MB.", true);
    return;
  }
  clearSource();
  const revision = state.revision;
  state.uploadUrl = URL.createObjectURL(file);
  image.src = state.uploadUrl;
  try {
    await image.decode();
    if (revision !== state.revision) return;
    state.upload = file;
    showSource(image, "Photo");
    void analyze();
  } catch {
    if (revision !== state.revision) return;
    clearSource();
    status("Could not open the image. Try another file.", true);
  }
}

function capture() {
  if (camera.readyState < 2 || !camera.videoWidth) return Promise.resolve(null);
  const factor = Math.min(1, 960 / Math.max(camera.videoWidth, camera.videoHeight));
  frameCanvas.width = Math.round(camera.videoWidth * factor);
  frameCanvas.height = Math.round(camera.videoHeight * factor);
  frameCanvas.getContext("2d").drawImage(camera, 0, 0, frameCanvas.width, frameCanvas.height);
  return new Promise((resolve) => frameCanvas.toBlob(resolve, "image/jpeg", .84));
}

function drawBoxes(data) {
  overlay.width = data.width;
  overlay.height = data.height;
  const context = overlay.getContext("2d");
  context.lineWidth = Math.max(3, data.width / 250);
  context.strokeStyle = "#adc9b8";
  for (const item of data.detections ?? []) {
    const [x1, y1, x2, y2] = item.bbox ?? item.box;
    context.strokeRect(x1, y1, x2 - x1, y2 - y1);
  }
  overlay.hidden = !data.detections?.length;
}

function describeObjects(detections) {
  const counts = new Map();
  for (const item of detections) {
    const label = item.label.trim();
    const key = label.toLowerCase();
    if (!key) continue;
    const entry = counts.get(key) ?? { name: arabicObjectNames.get(key) ?? label, count: 0 };
    entry.count++;
    counts.set(key, entry);
  }
  if (!counts.size) return "لم أتمكن من التعرّف على أشياء واضحة في المشهد.";

  const phrases = [...counts.keys()].sort().slice(0, 12).map((key) => {
    const { name, count } = counts.get(key);
    if (key === "person") {
      if (count === 1) return "شخصًا واحدًا";
      if (count === 2) return "شخصين";
      return count <= 10 ? count + " أشخاص" : count + " شخصًا";
    }
    return count === 1 ? name : count + " من " + name;
  });
  return "أرى أمامك " + phrases.join("، ") + ".";
}

function renderResult(data, live) {
  drawBoxes(data);
  if (state.mode === "sign") {
    const best = data.detections[0];
    state.streak = best ? (best.label === state.best?.label ? state.streak + 1 : 1) : 0;
    state.best = best;
    $("letter").textContent = best?.label ?? "—";
    const stable = !live || state.streak >= 2;
    $("prediction-label").textContent = best ? (stable ? "Sign detected" : "Hold the sign steady") : "No clear sign detected";
    $("confidence").textContent = best ? "Confidence " + number.format(best.confidence) : "";
    status(best ? "" : "Keep your whole hand in the frame and try again.");
  } else if (state.mode === "vision") {
    state.visionDescription = describeObjects(data.detections);
    const entries = data.detections.map((item) => {
      const row = document.createElement("li"), label = document.createElement("bdi"), confidence = document.createElement("span");
      label.textContent = item.label;
      confidence.textContent = number.format(item.confidence);
      row.append(label, confidence);
      return row;
    });
    $("objects").replaceChildren(...entries);
    $("vision-empty").hidden = entries.length > 0;
    $("vision-empty").textContent = "No objects detected in this image.";
    status();
    const description = speechText();
    if (live && !entries.length) state.lastSpoken = "";
    if (live && autoSpeak.checked && entries.length && description !== state.lastSpoken && !state.speech) {
      state.lastSpoken = description;
      void speak(description, { automatic: true });
    }
  } else {
    ocrText.value = data.lines.map((line) => line.text).join("\n");
    status(ocrText.value ? "Text extracted." : "No readable text found. Try a closer image.");
  }
}

async function analyze({ live = false, objects = "" } = {}) {
  if (state.request) return;
  const revision = state.revision, mode = state.mode, request = new AbortController();
  state.request = request;
  updateControls();
  let shouldContinue = live;
  if (!live) status("Analyzing…");
  try {
    const body = state.upload || await capture();
    if (!body || revision !== state.revision) return;
    const query = new URLSearchParams();
    if (mode === "sign") query.set("confidence", $("threshold").value);
    if (objects) query.set("objects", objects);
    const response = await fetch("/api/" + mode + "?" + query, { method: "POST", body, signal: request.signal, headers: { "X-AbilityBridge": "1" } });
    const data = await response.json();
    if (revision !== state.revision || state.request !== request) return;
    if (!response.ok) { shouldContinue = false; throw new Error(data.error); }
    renderResult(data, live);
  } catch (error) {
    shouldContinue = false;
    if (revision === state.revision && state.request === request && !request.signal.aborted) {
      resetResult();
      status("Analysis failed. " + error.message, true);
    }
  } finally {
    if (revision === state.revision && state.request === request) {
      state.request = null;
      if (shouldContinue && state.stream && !state.singleSearch) {
        state.timer = setTimeout(() => void analyze({ live: true }), 650);
      } else if (live && state.stream && mode !== "ocr") {
        state.singleSearch = true;
      }
      updateControls();
    }
  }
}

function stopSpeech(message = "") {
  state.speech?.abort();
  state.speech = null;
  state.speechIsAutomatic = false;
  audio.pause();
  if (state.audioUrl) {
    audio.removeAttribute("src");
    URL.revokeObjectURL(state.audioUrl);
    state.audioUrl = "";
  }
  window.speechSynthesis?.cancel();
  status(message, false, "speech-status");
  updateControls();
}

function playDevice(text, request) {
  if (!window.speechSynthesis || !window.SpeechSynthesisUtterance) throw new Error("This browser does not support device voices.");
  const chunks = text.match(/[\p{Script=Arabic}][\p{Script=Arabic}\p{Mark}\p{Number}\s،.!؟]*|[^\p{Script=Arabic}]+/gu) ?? [];
  const voices = window.speechSynthesis.getVoices();
  const utterances = chunks.filter((chunk) => chunk.trim()).map((chunk) => {
    const utterance = new SpeechSynthesisUtterance(chunk);
    const arabic = /\p{Script=Arabic}/u.test(chunk);
    utterance.lang = arabic ? "ar-EG" : "en-US";
    utterance.voice = voices.find((voice) => voice.localService && voice.lang.toLowerCase().startsWith(arabic ? "ar" : "en")) ?? null;
    if (arabic && voices.length && !utterance.voice) throw new Error("No local Arabic voice is available. Select the online voice in Settings.");
    return utterance;
  });
  status("Reading with the device voice…", false, "speech-status");
  utterances.forEach((utterance, i) => {
    utterance.onend = () => {
      if (i === utterances.length - 1 && state.speech === request) stopSpeech("Reading complete.");
    };
    utterance.onerror = () => {
      if (state.speech !== request) return;
      stopSpeech();
      status("Could not use the device voice. Check the browser and Windows speech settings.", true, "speech-status");
    };
    window.speechSynthesis.speak(utterance);
  });
}

async function speak(text = speechText(), { automatic = false } = {}) {
  if (!text) return;
  stopSpeech();
  const request = new AbortController();
  state.speech = request;
  state.speechIsAutomatic = automatic;
  updateControls();
  status("Preparing speech…", false, "speech-status");
  try {
    if ($("voice").value === "online") {
      try {
        const response = await fetch("/api/speech", {
          method: "POST", body: JSON.stringify({ text: text.slice(0, 1200) }),
          headers: { "X-AbilityBridge": "1", "Content-Type": "application/json" }, signal: request.signal
        });
        if (!response.ok) throw new Error("Could not reach the online voice service.");
        const blob = await response.blob();
        if (state.speech !== request) return;
        state.audioUrl = URL.createObjectURL(blob);
        audio.src = state.audioUrl;
        await audio.play();
        if (state.speech === request) status(text.length > 1200 ? "Reading the first 1,200 characters." : "Reading aloud…", false, "speech-status");
        return;
      } catch {
        if (state.speech !== request) return;
        if (state.audioUrl) {
          audio.removeAttribute("src");
          URL.revokeObjectURL(state.audioUrl);
          state.audioUrl = "";
        }
      }
    }
    playDevice(text, request);
  } catch (error) {
    if (state.speech !== request) return;
    stopSpeech();
    status(error.message, true, "speech-status");
  }
}

try {
  autoSpeak.checked = localStorage.getItem(AUTO_SPEAK_PREFERENCE) !== "off";
} catch { /* Use the default when storage is unavailable. */ }
autoSpeak.addEventListener("change", () => {
  try {
    localStorage.setItem(AUTO_SPEAK_PREFERENCE, autoSpeak.checked ? "on" : "off");
  } catch { /* Keep the preference for this page. */ }
  state.lastSpoken = "";
  if (!autoSpeak.checked && state.speechIsAutomatic) stopSpeech("Automatic reading stopped.");
});

actions.camera.addEventListener("click", toggleCamera);
camera.addEventListener("loadeddata", updateControls);
$("upload").addEventListener("click", () => $("file").click());
$("file").addEventListener("change", (event) => {
  const file = event.target.files[0];
  event.target.value = "";
  void upload(file);
});
actions.analyze.addEventListener("click", () => {
  if (state.stream && state.mode !== "ocr") {
    state.singleSearch = false;
    void analyze({ live: true });
  } else {
    void analyze();
  }
});
actions.search.addEventListener("click", () => {
  if (!prompts.value.trim()) return;
  clearTimeout(state.timer);
  state.request?.abort();
  state.request = null;
  state.singleSearch = !!state.stream;
  void analyze({ objects: prompts.value.trim() });
});
prompts.addEventListener("input", updateControls);
editor.addEventListener("input", updateControls);
ocrText.addEventListener("input", updateControls);
actions.add.addEventListener("click", () => { if (state.best) editor.value += state.best.label; updateControls(); });
$("space").addEventListener("click", () => { if (editor.value && !editor.value.endsWith(" ")) editor.value += " "; updateControls(); });
$("backspace").addEventListener("click", () => { editor.value = Array.from(editor.value).slice(0, -1).join(""); updateControls(); });
$("clear").addEventListener("click", () => { editor.value = ""; updateControls(); });
actions.speak.addEventListener("click", () => void speak());
actions.stop.addEventListener("click", () => stopSpeech("Reading stopped."));
audio.addEventListener("ended", () => { if (state.audioUrl) stopSpeech("Reading complete."); });
$("settings-open").addEventListener("click", () => $("settings").showModal());
for (const [id, fallback] of Object.entries(settings)) {
  const input = $(id);
  try {
    const saved = localStorage.getItem("abilitybridge." + id);
    input.value = Array.from(input.options).some((option) => option.value === saved) ? saved : fallback;
  } catch {
    input.value = fallback;
  }
  const apply = () => {
    if (id === "theme" || id === "font") document.documentElement.dataset[id] = input.value;
  };
  apply();
  input.addEventListener("change", () => {
    apply();
    if (id === "camera-facing" && (state.opening || state.stream)) {
      clearSource();
      void toggleCamera();
    }
    try { localStorage.setItem("abilitybridge." + id, input.value); } catch { /* Settings remain active on this page. */ }
  });
}
document.querySelector(".skip").addEventListener("click", (event) => { event.preventDefault(); $("main").focus(); });
window.addEventListener("hashchange", showMode);
window.addEventListener("pagehide", () => { stopSpeech(); clearSource(); });
showMode();
fetch("/api/status").then((response) => response.json()).then((value) => {
  state.available = value;
  updateAvailability();
}).catch(() => status("Could not connect to the local AbilityBridge server.", true));
