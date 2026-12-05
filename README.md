# AXIS Web — W3 interactive prototype

Private browser prototype for AXIS. This workspace is separate from `AXIS_Shared_Baseline` and does not contain participant records, academic documents, private datasets, desktop logs, or the Python pickle model.

## Run locally

From this folder, serve the files over HTTP (camera permission requires a secure context such as `localhost`):

```powershell
py -m http.server 8780 --directory public
```

Open `http://127.0.0.1:8780/`.

## W2 scope

- Local webcam permission and safe shutdown.
- Mirrored camera processing.
- MediaPipe Tasks Vision browser hand landmarks.
- Exact 28-feature contract port.
- ONNX SVC inference and raw confidence display.
- Processed FPS and inference latency indicators.
- W1 fixture feature-parity self-check.
- Original AXIS visual structure and navigation labels.
- Browser-local hybrid recognition, virtual cursor, click/context/scroll/zoom/panel/confirm actions, drag preview, explicit action enable/disable, and emergency stop.
- W3 controller tests at `http://127.0.0.1:8780/w3-tests.html`.

Full participant logging, CSV persistence, and SUS remain scheduled for W4. The TEST panel is a local interaction preview only.

## Pinned runtime assets

- MediaPipe Tasks Vision `1.3.0`, license and notice under `public/mediapipe/`.
- ONNX Runtime Web `1.31.1` assets under `public/onnx/`.
- Verified W1 ONNX model under `public/models/gesture_model.onnx`.

All webcam processing is local. The W2 prototype has no upload endpoint, analytics, persistence, or backend.
