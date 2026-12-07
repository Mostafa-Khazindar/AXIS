"""
axis/gestures.py
────────────────
Gesture recognition with temporal smoothing, hold-to-confirm logic,
and hybrid classification (ML model + MediaPipe + rule-based fallback).
"""

import os
import time
from collections import deque, Counter

from .diagnostics import emit as emit_diagnostic

# ── Map MediaPipe GestureRecognizer category names → app gesture names ────────

_MP_CATEGORY_MAP = {
    "None":         None,
    "Closed_Fist":  "fist",
    "Open_Palm":    "open_palm",
    "Pointing_Up":  "point",
    "Thumb_Down":   None,       # Avoid accidental left-click when lowering hand
    "Thumb_Up":     "thumbs_up",
    "Victory":      "peace",
    "ILoveYou":     None,
}


# ── Result container ─────────────────────────────────────────────────────────

class GestureResult:
    __slots__ = (
        "gesture", "confidence", "raw_gesture", "smoothed_gesture",
        "pending_gesture", "pending_count",
    )

    def __init__(self, gesture: str, confidence: float,
                 raw_gesture: str = None, smoothed_gesture: str = None,
                 pending_gesture: str = None, pending_count: int = 0):
        self.gesture    = gesture
        self.confidence = float(confidence)
        self.raw_gesture = raw_gesture
        self.smoothed_gesture = smoothed_gesture
        self.pending_gesture = pending_gesture
        self.pending_count = pending_count

    def __iter__(self):
        return iter((self.gesture, self.confidence))

    def __getitem__(self, index):
        return (self.gesture, self.confidence)[index]

    def __repr__(self):
        return f"GestureResult({self.gesture!r}, {self.confidence:.2f})"


# ── Main recognizer ──────────────────────────────────────────────────────────

class GestureRecognizer:
    """Hybrid gesture recognizer with:
      1. Geometric pinch / ok_sign rules
      2. MediaPipe built-in gesture categories (when confident)
      3. Rule-based finger heuristics fallback
      4. Trained ML classifier (SVM/RF on 28 geometric features)

    Includes temporal smoothing and hold-to-confirm to prevent
    accidental command triggering (Midas Touch effect).
    """

    _THUMBS_UP_MIN_CONF = 0.70

    def __init__(
        self,
        confidence_threshold: float = 0.72,
        smoothing_frames:     int   = 5,
        hold_frames:          int   = 4,
        model_path:           str   = None,
    ):
        self.confidence_threshold = confidence_threshold
        self.smoothing_frames     = smoothing_frames
        self.hold_frames          = hold_frames   # frames gesture must persist before firing

        self._gesture_history: deque = deque(maxlen=smoothing_frames)

        # Hold-to-confirm state
        self._pending_gesture: str   = "none"
        self._pending_count:   int   = 0
        self._confirmed:       str   = "none"

        # ML classifier (loaded lazily)
        self._ml_classifier = None
        self._ml_available  = False
        self._fallback      = None

        self._init_classifiers(model_path)

    # ── Classifier initialisation ─────────────────────────────────────────────

    def _init_classifiers(self, model_path: str = None):
        """Try to load the trained ML model; fall back to rule-based."""
        if model_path is None:
            # Default model location
            pkg_dir     = os.path.dirname(os.path.abspath(__file__))
            project_dir = os.path.dirname(pkg_dir)
            model_path  = os.path.join(project_dir, "models", "gesture_model.pkl")

        try:
            from .classifier import GestureClassifierML
            clf = GestureClassifierML()
            if os.path.isfile(model_path):
                clf.load_model(model_path)
                self._ml_classifier = clf
                self._ml_available  = True
                print(f"[GestureRecognizer] ML model loaded: {model_path}")
            else:
                print(f"[GestureRecognizer] No ML model at {model_path} — using fallback")
        except ImportError:
            print("[GestureRecognizer] scikit-learn not available — using fallback")

        # Always initialise fallback
        try:
            from .classifier import FallbackRuleClassifier
            self._fallback = FallbackRuleClassifier()
        except ImportError:
            self._fallback = None

    @staticmethod
    def _is_valid_thumbs_up(landmarks) -> bool:
        """True only when all 4 non-thumb fingers are curled and the thumb points up.
        Prevents tilted 5-finger open-palm movement from firing accidental Alt+Tab."""
        if not landmarks or len(landmarks) < 21:
            return False
        wrist = landmarks[0]

        def dist(a, b):
            return ((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2 + (a[2] - b[2]) ** 2) ** 0.5

        for tip, pip in ((8, 6), (12, 10), (16, 14), (20, 18)):
            if dist(landmarks[tip], wrist) > dist(landmarks[pip], wrist):
                return False
        thumb_tip, thumb_ip, thumb_mcp = landmarks[4], landmarks[3], landmarks[2]
        return (thumb_tip[1] < thumb_mcp[1] - 0.04) and (thumb_tip[1] < thumb_ip[1])

    # ── Public API ────────────────────────────────────────────────────────────

    def classify(
        self,
        landmarks,
        mp_gesture:    str   = None,
        mp_confidence: float = 0.0,
        frame_id:      int   = None,
    ) -> GestureResult:
        """Classify the current hand pose using available classifiers.

        Priority order:
          1. Geometric pinch / ok_sign rules
          2. MediaPipe built-in gesture (if available & confident)
          3. Rule-based heuristics fallback
          4. Trained ML classifier (if loaded)
        """
        if landmarks is None or len(landmarks) < 21:
            return self._hold_check("none", 0.0, frame_id)

        gesture    = "none"
        confidence = 0.0

        # ── 1. Geometric Check for Pinch & OK Sign ───────────────────────────
        # MediaPipe built-in neural recognizer does not have pinch or ok_sign.
        # Detecting them first via strict landmark geometry ensures they are
        # never missed or mislabeled as a fist or point.
        if self._fallback:
            try:
                geom_g, geom_c = self._fallback.classify(landmarks)
                if geom_g in ("pinch", "ok_sign"):
                    gesture = geom_g
                    confidence = geom_c
            except Exception:
                pass

        # ── 2. MediaPipe Built-in Neural Gesture Recognizer ──────────────────
        # Google's model provides high accuracy on point, thumbs_up, fist, peace, open_palm.
        if gesture == "none" and mp_gesture and mp_gesture in _MP_CATEGORY_MAP:
            mapped = _MP_CATEGORY_MAP[mp_gesture]
            if mapped == "thumbs_up":
                if mp_confidence >= self._THUMBS_UP_MIN_CONF and self._is_valid_thumbs_up(landmarks):
                    gesture    = "thumbs_up"
                    confidence = float(mp_confidence)
            elif mapped and mp_confidence >= 0.60:
                gesture    = mapped
                confidence = float(mp_confidence)

        # ── 3. Rule-Based Fallback ───────────────────────────────────────────
        if gesture == "none" and self._fallback:
            try:
                fb_gesture, fb_conf = self._fallback.classify(landmarks)
                if fb_gesture and fb_gesture != "none":
                    gesture    = fb_gesture
                    confidence = fb_conf
            except Exception:
                pass

        # ── 4. ML Classifier (SVM/RF on 28 features) ─────────────────────────
        if gesture == "none" and self._ml_available and self._ml_classifier:
            try:
                ml_gesture, ml_conf = self._ml_classifier.classify(landmarks)
                if ml_gesture and ml_gesture != "none" and ml_conf >= self.confidence_threshold:
                    gesture    = ml_gesture
                    confidence = ml_conf
            except Exception:
                pass

        # ── Temporal smoothing + hold-to-confirm ─────────────────────────────
        return self._hold_check(gesture, confidence, frame_id)

    def reset(self):
        """Reset all temporal state."""
        self._gesture_history.clear()
        self._pending_gesture = "none"
        self._pending_count   = 0
        self._confirmed       = "none"

    # ── Temporal smoothing ────────────────────────────────────────────────────

    def _smooth(self, gesture: str, confidence: float) -> tuple:
        """Return the modal gesture over the last N frames."""
        self._gesture_history.append(gesture)
        smoothed = Counter(self._gesture_history).most_common(1)[0][0]
        return smoothed, confidence

    # ── Hold-to-confirm (Midas Touch prevention) ─────────────────────────────

    def _hold_check(self, raw_gesture: str, confidence: float,
                    frame_id: int = None) -> GestureResult:
        """Require a gesture to persist for `hold_frames` consecutive frames
        before it is confirmed.  This prevents accidental triggering during
        gesture transitions.

        Once confirmed, the gesture stays confirmed until a *different*
        gesture achieves hold_frames persistence — so brief fluctuations
        back to 'none' don't immediately cancel a confirmed gesture.
        """
        # First apply smoothing
        smoothed, conf = self._smooth(raw_gesture, confidence)

        if smoothed == self._pending_gesture:
            self._pending_count += 1
        else:
            self._pending_gesture = smoothed
            self._pending_count   = 1

        if self._pending_count >= self.hold_frames:
            self._confirmed = smoothed

        # Return the confirmed gesture (stable output)
        result_confidence = conf if self._confirmed == smoothed else 0.0
        emit_diagnostic(
            "gesture_state",
            frame_id=frame_id,
            raw_gesture=raw_gesture,
            raw_confidence=confidence,
            smoothed_gesture=smoothed,
            pending_gesture=self._pending_gesture,
            pending_count=self._pending_count,
            confirmed_gesture=self._confirmed,
            output_confidence=result_confidence,
        )
        return GestureResult(
            self._confirmed,
            result_confidence,
            raw_gesture=raw_gesture,
            smoothed_gesture=smoothed,
            pending_gesture=self._pending_gesture,
            pending_count=self._pending_count,
        )
