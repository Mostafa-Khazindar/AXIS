

import cv2
import numpy as np
import threading
import time
from collections import deque

from .gestures import GestureRecognizer
from .diagnostics import emit as emit_diagnostic

# ── MediaPipe capability detection ──────────────────────────────────────────

_mp              = None
_USE_LEGACY      = False   # mp.solutions.hands
_HAS_GESTURE_REC = False   # mp.tasks.vision.GestureRecognizer  (best)
_HAS_LANDMARKER  = False   # mp.tasks.vision.HandLandmarker     (fallback)

try:
    import mediapipe as mp
    _mp = mp

    tasks  = getattr(mp, "tasks",     None)
    vision = getattr(tasks, "vision", None) if tasks else None

    if vision:
        if hasattr(vision, "GestureRecognizer"):
            _HAS_GESTURE_REC = True
        elif hasattr(vision, "HandLandmarker"):
            _HAS_LANDMARKER = True

    if not _HAS_GESTURE_REC and not _HAS_LANDMARKER:
        solutions = getattr(mp, "solutions", None)
        if solutions and hasattr(solutions, "hands"):
            _USE_LEGACY = True

except ImportError:
    raise ImportError("mediapipe is required — run: pip install mediapipe")


# ── Drawing helpers ──────────────────────────────────────────────────────────
# Skeleton rendered as short dashed ticks at each joint rather than a solid
# stick-figure — quieter on screen now that gesture/confidence/FPS live in
# the app's floating HUD instead of being burned into the frame.

_HAND_CONNECTIONS = [
    (0,1),(1,2),(2,3),(3,4),
    (0,5),(5,6),(6,7),(7,8),
    (0,9),(9,10),(10,11),(11,12),
    (0,13),(13,14),(14,15),(15,16),
    (0,17),(17,18),(18,19),(19,20),
    (5,9),(9,13),(13,17),
]
_FINGERTIPS = (4, 8, 12, 16, 20)

_COLOR_BONE   = (196, 158, 74)   # BGR — muted teal
_COLOR_JOINT  = (196, 158, 74)
_COLOR_TIP    = (109, 77, 255)   # BGR — accent pink/red
_COLOR_BBOX   = (120, 120, 120)


def _draw_hand(frame, pts, show_landmarks: bool, show_bbox: bool):
    h, w = frame.shape[:2]
    if show_landmarks:
        for a, b in _HAND_CONNECTIONS:
            cv2.line(frame, pts[a], pts[b], _COLOR_BONE, 1, cv2.LINE_AA)
        for i, pt in enumerate(pts):
            if i in _FINGERTIPS:
                cv2.circle(frame, pt, 5, _COLOR_TIP, -1, cv2.LINE_AA)
            else:
                cv2.circle(frame, pt, 2, _COLOR_JOINT, -1, cv2.LINE_AA)
    if show_bbox:
        xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
        pad = 24
        x0, y0 = max(0, min(xs)-pad), max(0, min(ys)-pad)
        x1, y1 = min(w, max(xs)+pad), min(h, max(ys)+pad)
        _draw_corner_frame(frame, x0, y0, x1, y1)


def _draw_corner_frame(frame, x0, y0, x1, y1, size=18):
    """Open corner brackets instead of a solid rectangle — a lighter,
    viewfinder-style hint of the tracked region."""
    for (cx, cy, dx, dy) in (
        (x0, y0,  1,  1), (x1, y0, -1,  1),
        (x0, y1,  1, -1), (x1, y1, -1, -1),
    ):
        cv2.line(frame, (cx, cy), (cx + dx*size, cy), _COLOR_BBOX, 2, cv2.LINE_AA)
        cv2.line(frame, (cx, cy), (cx, cy + dy*size), _COLOR_BBOX, 2, cv2.LINE_AA)


class _CameraGrabber:
    """Dedicated background camera reader to decouple hardware capture from inference.
    Eliminates OpenCV buffer backlog, prevents dropped frames, and ensures compute
    starts immediately on the freshest camera frame.
    """
    def __init__(self, cap):
        self._cap = cap
        self._frame = None
        self._ret = False
        self._running = True
        self._lock = threading.Lock()
        self._new_frame = threading.Event()
        self._thread = threading.Thread(target=self._worker, daemon=True)
        self._thread.start()

    def _worker(self):
        while self._running:
            ret, frame = self._cap.read()
            if ret and frame is not None:
                with self._lock:
                    self._frame = frame
                    self._ret = True
                self._new_frame.set()
            else:
                time.sleep(0.005)

    def read(self, timeout=0.08):
        if self._new_frame.wait(timeout):
            self._new_frame.clear()
            with self._lock:
                return self._ret, self._frame
        with self._lock:
            return self._ret, self._frame

    def stop(self):
        self._running = False
        self._new_frame.set()
        if self._thread:
            self._thread.join(timeout=1.0)


# ── HandTracker ──────────────────────────────────────────────────────────────

class HandTracker:

    def __init__(
        self,
        camera_index:         int   = 0,
        camera_width:         int   = 640,
        camera_height:        int   = 480,
        detection_conf:       float = 0.50,
        tracking_conf:        float = 0.50,
        gesture_conf_thresh:  float = 0.72,
        hold_frames:          int   = 4,
    ):
        self.camera_index    = camera_index
        self.camera_width    = camera_width
        self.camera_height   = camera_height
        self.detection_conf  = detection_conf
        self.tracking_conf   = tracking_conf
        self.hold_frames     = hold_frames

        # Display toggles (set freely from UI thread)
        self.show_landmarks    = True
        self.show_bounding_box = True
        self.mirror_display    = True
        self.brightness        = 0      # beta for convertScaleAbs
        self.contrast          = 1.0    # alpha for convertScaleAbs

        # Internal
        self._cap      = None
        self._grabber  = None
        self._detector = None
        self._running  = False
        self._thread   = None
        self._lock     = threading.Lock()
        self._ts_ms    = 0   # monotonic timestamp for tasks API
        self._clahe    = cv2.createCLAHE(clipLimit=2.2, tileGridSize=(8, 8))

        self._recognizer = GestureRecognizer(
            confidence_threshold = gesture_conf_thresh,
            smoothing_frames     = 5,
            hold_frames          = hold_frames,
        )

        # Latest results (written by bg thread, read by UI thread)
        self._frame      = None
        self._gesture    = "none"
        self._confidence = 0.0
        self._raw_gesture = "none"
        self._raw_confidence = 0.0
        self._smoothed_gesture = "none"
        self._pending_gesture = "none"
        self._pending_count = 0
        self._fps        = 0.0
        self._latency    = 0.0
        self._landmarks  = None   # list of (x,y,z) or None
        self._frame_id   = 0      # monotonic counter of processed frames

    # ── Public API ────────────────────────────────────────────────────────────

    def start(self) -> bool:
        # Use DirectShow backend on Windows for lower capture latency
        self._cap = cv2.VideoCapture(self.camera_index, cv2.CAP_DSHOW)
        if not self._cap.isOpened():
            # Fallback to default backend
            self._cap = cv2.VideoCapture(self.camera_index)
        if not self._cap.isOpened():
            return False

        # Request MJPG codec — most webcams decode MJPG in hardware,
        # which is significantly faster than the default YUY2 format
        fourcc = cv2.VideoWriter_fourcc(*'MJPG')
        self._cap.set(cv2.CAP_PROP_FOURCC, fourcc)
        self._cap.set(cv2.CAP_PROP_FRAME_WIDTH,  self.camera_width)
        self._cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.camera_height)
        self._cap.set(cv2.CAP_PROP_FPS, 30)
        self._cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)  # reduce latency

        self._recognizer.reset()

        if _HAS_GESTURE_REC:
            if not self._init_gesture_recognizer():
                return False
        elif _HAS_LANDMARKER:
            if not self._init_hand_landmarker():
                return False
        else:
            self._detector = _mp.solutions.hands.Hands(
                static_image_mode=False,
                max_num_hands=1,
                min_detection_confidence=self.detection_conf,
                min_tracking_confidence=self.tracking_conf,
            )

        self._grabber = _CameraGrabber(self._cap)
        self._running = True
        self._thread  = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()
        return True

    def stop(self):
        """Stop tracking and release all resources."""
        self._running = False
        if self._grabber:
            self._grabber.stop()
            self._grabber = None
        if self._thread:
            self._thread.join(timeout=2.0)
        if self._detector:
            self._detector.close()
            self._detector = None
        if self._cap:
            self._cap.release()
            self._cap = None

    def get_results(self, copy_frame: bool = False):
        with self._lock:
            frame = self._frame.copy() if (copy_frame and self._frame is not None) else self._frame
            lm    = list(self._landmarks) if self._landmarks is not None else None
            return frame, self._gesture, self._confidence, self._fps, self._latency, lm

    def get_snapshot(self, copy_frame: bool = False) -> dict:
        """Return one atomic tracker result, including raw gesture state."""
        with self._lock:
            frame = self._frame.copy() if (copy_frame and self._frame is not None) else self._frame
            landmarks = list(self._landmarks) if self._landmarks is not None else None
            return {
                "frame": frame,
                "gesture": self._gesture,
                "confidence": self._confidence,
                "raw_gesture": self._raw_gesture,
                "raw_confidence": self._raw_confidence,
                "smoothed_gesture": self._smoothed_gesture,
                "pending_gesture": self._pending_gesture,
                "pending_count": self._pending_count,
                "fps": self._fps,
                "latency": self._latency,
                "landmarks": landmarks,
                "frame_id": self._frame_id,
            }

    @property
    def frame_id(self) -> int:
        return self._frame_id

    @property
    def is_running(self) -> bool:
        return self._running

    # ── Model initialisation ──────────────────────────────────────────────────

    def _model_path(self, filename: str, url: str) -> str:
        import os, urllib.request
        bundled_path = os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            "assets",
            filename,
        )
        if os.path.isfile(bundled_path) and os.path.getsize(bundled_path) >= 10_000:
            return bundled_path

        model_dir  = os.path.join(os.path.expanduser("~"), ".axis")
        model_path = os.path.join(model_dir, filename)
        os.makedirs(model_dir, exist_ok=True)
        if not os.path.isfile(model_path) or os.path.getsize(model_path) < 10_000:
            print(f"[HandTracker] Downloading {filename} …")
            urllib.request.urlretrieve(url, model_path)
            print(f"[HandTracker] {filename} ready.")
        return model_path

    def _init_gesture_recognizer(self) -> bool:
        try:
            path = self._model_path(
                "gesture_recognizer.task",
                "https://storage.googleapis.com/mediapipe-models/"
                "gesture_recognizer/gesture_recognizer/float16/latest/"
                "gesture_recognizer.task",
            )
            opts = _mp.tasks.vision.GestureRecognizerOptions(
                base_options = _mp.tasks.BaseOptions(model_asset_path=path),
                running_mode = _mp.tasks.vision.RunningMode.VIDEO,
                num_hands    = 1,
                min_hand_detection_confidence = self.detection_conf,
                min_hand_presence_confidence  = self.tracking_conf,
                min_tracking_confidence       = self.tracking_conf,
            )
            self._detector = _mp.tasks.vision.GestureRecognizer.create_from_options(opts)
            return True
        except Exception as e:
            print(f"[HandTracker] GestureRecognizer init failed: {e}")
            return False

    def _init_hand_landmarker(self) -> bool:
        try:
            path = self._model_path(
                "hand_landmarker.task",
                "https://storage.googleapis.com/mediapipe-models/"
                "hand_landmarker/hand_landmarker/float16/latest/"
                "hand_landmarker.task",
            )
            opts = _mp.tasks.vision.HandLandmarkerOptions(
                base_options = _mp.tasks.BaseOptions(model_asset_path=path),
                running_mode = _mp.tasks.vision.RunningMode.VIDEO,
                num_hands    = 1,
                min_hand_detection_confidence = self.detection_conf,
                min_hand_presence_confidence  = self.tracking_conf,
            )
            self._detector = _mp.tasks.vision.HandLandmarker.create_from_options(opts)
            return True
        except Exception as e:
            print(f"[HandTracker] HandLandmarker init failed: {e}")
            return False

    def _normalize_low_light(self, bgr_frame):
        """Automatically boost dim or backlit frames without touching normal lighting."""
        sample_gray = cv2.cvtColor(bgr_frame[::8, ::8], cv2.COLOR_BGR2GRAY)
        mean_luma_arr, std_luma_arr = cv2.meanStdDev(sample_gray)
        mean_luma = float(mean_luma_arr[0][0])
        std_luma = float(std_luma_arr[0][0])
        if mean_luma < 85.0 or std_luma < 32.0:
            work = bgr_frame
            if mean_luma < 75.0 and std_luma >= 2.0:
                gamma = max(0.35, min(1.0, float(np.log(110.0 / 255.0) / np.log(max(mean_luma, 8.0) / 255.0))))
                lut = np.array([min(255, int(((i / 255.0) ** gamma) * 255.0 + 0.5)) for i in range(256)], dtype=np.uint8)
                work = cv2.LUT(work, lut)
            lab = cv2.cvtColor(work, cv2.COLOR_BGR2LAB)
            l_chan, a_chan, b_chan = cv2.split(lab)
            l_chan = self._clahe.apply(l_chan)
            return cv2.cvtColor(cv2.merge((l_chan, a_chan, b_chan)), cv2.COLOR_LAB2BGR)
        return bgr_frame

    # ── Background processing loop ────────────────────────────────────────────

    def _loop(self):
        fps_buf   = deque(maxlen=30)
        fps_sum   = 0.0     # rolling sum avoids re-summing the deque every frame

        # Pre-compute the target size for MediaPipe processing.
        # MediaPipe Hands works well at 640x360; feeding it the full
        # 1280x720 frame costs ~2x more inference time for no accuracy gain.
        _MP_W, _MP_H = 640, 360

        last_frame_time = time.perf_counter()

        while self._running:
            if not self._grabber:
                time.sleep(0.005)
                continue

            ret, frame = self._grabber.read(timeout=0.08)
            if not ret or frame is None:
                continue

            t0 = time.perf_counter()

            # Mirror (must match the display toggle)
            if self.mirror_display:
                frame = cv2.flip(frame, 1)

            # Apply brightness/contrast adjustment (set from UI settings)
            if self.brightness != 0 or self.contrast != 1.0:
                frame = cv2.convertScaleAbs(frame, alpha=self.contrast, beta=self.brightness)

            # Downscale for MediaPipe — much faster inference, same accuracy.
            # Landmarks are normalised [0,1] so the resolution doesn't affect
            # downstream coordinate values.
            h, w = frame.shape[:2]
            if w > _MP_W or h > _MP_H:
                mp_frame = cv2.resize(frame, (_MP_W, _MP_H), interpolation=cv2.INTER_LINEAR)
            else:
                mp_frame = frame

            mp_frame = self._normalize_low_light(mp_frame)
            rgb = cv2.cvtColor(mp_frame, cv2.COLOR_BGR2RGB)

            landmarks  = None
            mp_gesture = None
            mp_conf    = 0.0
            detected   = False

            now_ms = int(time.perf_counter() * 1000)
            self._ts_ms = now_ms if now_ms > self._ts_ms else (self._ts_ms + 1)

            # ── Detection (on the smaller frame) ─────────────────────────────
            if _HAS_GESTURE_REC:
                detected, landmarks, mp_gesture, mp_conf = \
                    self._run_gesture_rec(mp_frame, rgb)

            elif _HAS_LANDMARKER:
                detected, landmarks = self._run_landmarker(mp_frame, rgb)

            else:
                detected, landmarks = self._run_legacy(mp_frame, rgb)

            # Draw skeleton on the *display* frame (full resolution)
            if detected and landmarks:
                pts = [(int(p[0] * w), int(p[1] * h)) for p in landmarks]
                _draw_hand(frame, pts, self.show_landmarks, self.show_bounding_box)

            # ── Gesture classification ────────────────────────────────────────
            gesture    = "none"
            confidence = 0.0
            raw_gesture = "none"
            raw_confidence = 0.0
            smoothed_gesture = "none"
            pending_gesture = "none"
            pending_count = 0
            diagnostic_frame_id = self._frame_id + 1
            if detected and landmarks:
                res        = self._recognizer.classify(
                    landmarks, mp_gesture, mp_conf, frame_id=diagnostic_frame_id
                )
                gesture    = res.gesture
                confidence = res.confidence
                raw_gesture = res.raw_gesture or "none"
                raw_confidence = float(mp_conf)
                smoothed_gesture = res.smoothed_gesture or "none"
                pending_gesture = res.pending_gesture or "none"
                pending_count = res.pending_count

            emit_diagnostic(
                "tracker_frame",
                frame_id=diagnostic_frame_id,
                mp_gesture=mp_gesture,
                mp_confidence=mp_conf,
                output_gesture=gesture,
                output_confidence=confidence,
                index_tip=(landmarks[8] if landmarks and len(landmarks) > 8 else None),
                wrist=(landmarks[0] if landmarks else None),
                landmarks_present=bool(landmarks),
            )

            # Performance & FPS tracking
            now = time.perf_counter()
            compute_elapsed = now - t0
            frame_dt = now - last_frame_time
            last_frame_time = now

            if len(fps_buf) == fps_buf.maxlen:
                fps_sum -= fps_buf[0]
            fps_buf.append(frame_dt)
            fps_sum += frame_dt
            fps     = len(fps_buf) / (fps_sum + 1e-9)
            latency = compute_elapsed * 1000.0   # Pure pipeline compute latency

            with self._lock:
                self._frame      = frame
                self._gesture    = gesture
                self._confidence = confidence
                self._raw_gesture = raw_gesture
                self._raw_confidence = raw_confidence
                self._smoothed_gesture = smoothed_gesture
                self._pending_gesture = pending_gesture
                self._pending_count = pending_count
                self._fps        = fps
                self._latency    = latency
                self._landmarks  = landmarks
                self._frame_id  += 1

    # ── Per-API run helpers ───────────────────────────────────────────────────

    def _run_gesture_rec(self, frame, rgb):
        """New tasks API — GestureRecognizer."""
        mp_img  = _mp.Image(image_format=_mp.ImageFormat.SRGB, data=rgb)
        result  = self._detector.recognize_for_video(mp_img, self._ts_ms)

        if not result.hand_landmarks:
            return False, None, None, 0.0

        hand = result.hand_landmarks[0]
        landmarks = [(p.x, p.y, p.z) for p in hand]

        mp_gesture = None
        mp_conf    = 0.0
        if result.gestures:
            g          = result.gestures[0][0]
            mp_gesture = g.category_name
            mp_conf    = g.score

        return True, landmarks, mp_gesture, mp_conf

    def _run_landmarker(self, frame, rgb):
        """New tasks API — HandLandmarker (no built-in gesture)."""
        mp_img = _mp.Image(image_format=_mp.ImageFormat.SRGB, data=rgb)
        result = self._detector.detect_for_video(mp_img, self._ts_ms)

        if not result.hand_landmarks:
            return False, None

        hand = result.hand_landmarks[0]
        landmarks = [(p.x, p.y, p.z) for p in hand]
        return True, landmarks

    def _run_legacy(self, frame, rgb):
        """Legacy mp.solutions.hands API."""
        result = self._detector.process(rgb)
        if not result.multi_hand_landmarks:
            return False, None

        hand = result.multi_hand_landmarks[0]
        landmarks = [(lm.x, lm.y, lm.z) for lm in hand.landmark]
        return True, landmarks
