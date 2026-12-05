import { FilesetResolver, GestureRecognizer } from './mediapipe/vision_bundle.mjs';
import { CLASS_LABELS, extractFeatures } from './feature-contract.js';

const CONFIG = {
  mirror: true,
  detectionConfidence: 0.7,
  trackingConfidence: 0.5,
  modelThreshold: 0.72,
};

const $ = (id) => document.getElementById(id);
const video = $('camera');
const overlay = $('landmarks');
const overlayContext = overlay.getContext('2d');
const inputCanvas = document.createElement('canvas');
const inputContext = inputCanvas.getContext('2d', { willReadFrequently: false });
let stream = null;
let recognizer = null;
let onnxSession = null;
let animationFrame = null;
let lastVideoTime = -1;
let lastTimestamp = 0;
let processedFrames = [];
let parity = null;

function setNotice(message, kind = '') {
  $('notice').textContent = message;
  $('notice').className = `notice ${kind}`;
}

function setTracking(status, detail) {
  $('trackingStatus').textContent = status;
  $('trackingDetail').textContent = detail;
}

function configureWasm() {
  // ort.min.js is loaded from /onnx; provide the matching browser-root asset path.
  ort.env.wasm.wasmPaths = '/onnx/';
  ort.env.wasm.numThreads = 1;
}

async function loadOnnx() {
  configureWasm();
  onnxSession = await ort.InferenceSession.create('./models/gesture_model.onnx', {
    executionProviders: ['wasm'],
  });
}

async function loadRecognizer() {
  const vision = await FilesetResolver.forVisionTasks('./mediapipe/wasm');
  recognizer = await GestureRecognizer.createFromOptions(vision, {
    baseOptions: { modelAssetPath: './gesture_recognizer.task' },
    runningMode: 'VIDEO',
    numHands: 1,
    minHandDetectionConfidence: CONFIG.detectionConfidence,
    minHandPresenceConfidence: CONFIG.trackingConfidence,
    minTrackingConfidence: CONFIG.trackingConfidence,
  });
}

function resizeCanvases() {
  const width = video.videoWidth || 640;
  const height = video.videoHeight || 480;
  inputCanvas.width = width;
  inputCanvas.height = height;
  overlay.width = width;
  overlay.height = height;
}

function drawLandmarks(landmarks) {
  const width = overlay.width;
  const height = overlay.height;
  overlayContext.clearRect(0, 0, width, height);
  if (!landmarks) return;
  overlayContext.fillStyle = '#5eead4';
  overlayContext.strokeStyle = 'rgba(94,234,212,.7)';
  overlayContext.lineWidth = 1.5;
  const connections = [[0,1],[1,2],[2,3],[3,4],[0,5],[5,6],[6,7],[7,8],[5,9],[9,10],[10,11],[11,12],[9,13],[13,14],[14,15],[15,16],[13,17],[17,18],[18,19],[19,20],[0,17]];
  for (const [a, b] of connections) {
    overlayContext.beginPath();
    overlayContext.moveTo(landmarks[a].x * width, landmarks[a].y * height);
    overlayContext.lineTo(landmarks[b].x * width, landmarks[b].y * height);
    overlayContext.stroke();
  }
  for (const point of landmarks) {
    overlayContext.beginPath();
    overlayContext.arc(point.x * width, point.y * height, 3, 0, Math.PI * 2);
    overlayContext.fill();
  }
}

async function infer(features) {
  const input = new ort.Tensor('float32', Float32Array.from(features), [1, 28]);
  const result = await onnxSession.run({ [onnxSession.inputNames[0]]: input });
  const probabilityName = onnxSession.outputNames.find((name) => result[name].dims.length === 2);
  const probabilities = Array.from(result[probabilityName].data);
  let bestIndex = 0;
  for (let i = 1; i < probabilities.length; i += 1) {
    if (probabilities[i] > probabilities[bestIndex]) bestIndex = i;
  }
  return { gesture: CLASS_LABELS[bestIndex], confidence: probabilities[bestIndex], probabilities };
}

function updatePerformance(start) {
  const now = performance.now();
  processedFrames.push(now);
  processedFrames = processedFrames.filter((value) => value > now - 1000);
  $('fps').textContent = processedFrames.length.toFixed(0);
  $('latency').textContent = `${(now - start).toFixed(1)} ms`;
}

async function processFrame(timestamp) {
  if (!stream || !recognizer || !onnxSession) return;
  if (video.readyState >= HTMLMediaElement.HAVE_CURRENT_DATA && video.currentTime !== lastVideoTime) {
    lastVideoTime = video.currentTime;
    const started = performance.now();
    resizeCanvases();
    // Mirror the source before MediaPipe, matching axis/tracker.py's default.
    inputContext.save();
    inputContext.clearRect(0, 0, inputCanvas.width, inputCanvas.height);
    inputContext.translate(inputCanvas.width, 0);
    inputContext.scale(-1, 1);
    inputContext.drawImage(video, 0, 0, inputCanvas.width, inputCanvas.height);
    inputContext.restore();
    try {
      const result = recognizer.recognizeForVideo(inputCanvas, timestamp);
      if (!result.landmarks?.length) {
        drawLandmarks(null);
        $('gesture').textContent = 'none';
        $('confidence').textContent = 'No hand detected';
        setTracking('NO HAND', 'Camera is active; waiting for a hand.');
      } else {
        const landmarks = result.landmarks[0];
        drawLandmarks(landmarks);
        const triples = landmarks.map((point) => [point.x, point.y, point.z]);
        const features = extractFeatures(triples);
        const output = await infer(features);
        $('gesture').textContent = output.gesture;
        $('confidence').textContent = `Confidence ${(output.confidence * 100).toFixed(1)}% · threshold ${CONFIG.modelThreshold}`;
        setTracking('TRACKING', 'Hand landmarks and raw SVM output are live.');
      }
      updatePerformance(started);
    } catch (error) {
      setTracking('ERROR', error.message);
      setNotice(`Processing error: ${error.message}`, 'error');
    }
  }
  animationFrame = requestAnimationFrame(processFrame);
}

async function startCamera() {
  if (stream) return;
  try {
    setTracking('STARTING', 'Loading local model and requesting camera permission…');
    setNotice('Initializing local hand tracking. Camera frames remain in this browser.');
    if (!onnxSession) await loadOnnx();
    if (!recognizer) await loadRecognizer();
    stream = await navigator.mediaDevices.getUserMedia({ video: { width: { ideal: 640 }, height: { ideal: 480 }, facingMode: 'user' }, audio: false });
    video.srcObject = stream;
    await video.play();
    resizeCanvases();
    $('start').disabled = true;
    $('stop').disabled = false;
    setNotice('Camera active. Processing is local; no frames are uploaded.', 'ok');
    setTracking('CAMERA READY', 'Waiting for the first processed frame…');
    animationFrame = requestAnimationFrame(processFrame);
  } catch (error) {
    stopCamera();
    const message = error.name === 'NotAllowedError' ? 'Camera permission was denied. Allow access and try again.' : `Camera error: ${error.message}`;
    setTracking('ERROR', message);
    setNotice(message, 'error');
  }
}

function stopCamera() {
  if (animationFrame) cancelAnimationFrame(animationFrame);
  animationFrame = null;
  if (stream) stream.getTracks().forEach((track) => track.stop());
  stream = null;
  video.srcObject = null;
  drawLandmarks(null);
  $('start').disabled = false;
  $('stop').disabled = true;
  $('fps').textContent = '—';
  $('latency').textContent = '—';
  $('gesture').textContent = 'none';
  $('confidence').textContent = 'Confidence —';
  setTracking('STOPPED', 'Camera tracks released safely.');
  setNotice('Camera is stopped. Start the camera to request permission.');
}

async function runParitySelfCheck() {
  try {
    const [fixtureResponse, referenceResponse] = await Promise.all([fetch('./w1/fixtures.json'), fetch('./w1/reference.json')]);
    const fixtures = await fixtureResponse.json();
    const reference = await referenceResponse.json();
    let maxFeatureDiff = 0;
    for (let i = 0; i < fixtures.length; i += 1) {
      const jsFeatures = extractFeatures(fixtures[i].landmarks);
      for (let j = 0; j < 28; j += 1) maxFeatureDiff = Math.max(maxFeatureDiff, Math.abs(jsFeatures[j] - reference.features[i][j]));
    }
    if (!onnxSession) await loadOnnx();
    let maxProbabilityDiff = 0;
    let classAgreement = true;
    let thresholdAgreement = true;
    for (let i = 0; i < reference.features.length; i += 1) {
      const output = await infer(reference.features[i]);
      const expected = reference.probabilities[i];
      for (let j = 0; j < expected.length; j += 1) maxProbabilityDiff = Math.max(maxProbabilityDiff, Math.abs(output.probabilities[j] - expected[j]));
      classAgreement = classAgreement && CLASS_LABELS.indexOf(output.gesture) === reference.predicted_indices[i];
      thresholdAgreement = thresholdAgreement && ((output.confidence >= CONFIG.modelThreshold) === reference.threshold_decisions[i]);
    }
    parity = { fixtureCount: fixtures.length, maxFeatureDiff, maxProbabilityDiff, classAgreement, thresholdAgreement };
    const status = maxFeatureDiff <= 1e-6 && maxProbabilityDiff <= 1e-4 && classAgreement && thresholdAgreement ? 'PASS' : 'FAIL';
    $('parityStatus').textContent = `W1 parity ${status} · features ${maxFeatureDiff.toExponential(2)} · probabilities ${maxProbabilityDiff.toExponential(2)}`;
  } catch (error) {
    $('parityStatus').textContent = `Parity self-check unavailable: ${error.message}`;
  }
}

$('start').addEventListener('click', startCamera);
$('stop').addEventListener('click', stopCamera);
window.addEventListener('beforeunload', stopCamera);
runParitySelfCheck();
