import math
import numpy as np
import pickle
from typing import List, Tuple, Optional
from sklearn.svm import SVC
from sklearn.ensemble import RandomForestClassifier

class FeatureExtractor:
    """
    Extracts scale-invariant geometric features from 21 MediaPipe hand landmarks.
    """

    # Constants for MediaPipe landmarks
    WRIST = 0
    THUMB_CMC = 1
    THUMB_MCP = 2
    THUMB_IP = 3
    THUMB_TIP = 4
    INDEX_MCP = 5
    INDEX_PIP = 6
    INDEX_DIP = 7
    INDEX_TIP = 8
    MIDDLE_MCP = 9
    MIDDLE_PIP = 10
    MIDDLE_DIP = 11
    MIDDLE_TIP = 12
    RING_MCP = 13
    RING_PIP = 14
    RING_DIP = 15
    RING_TIP = 16
    PINKY_MCP = 17
    PINKY_PIP = 18
    PINKY_DIP = 19
    PINKY_TIP = 20

    @staticmethod
    def _distance(p1: Tuple[float, float, float], p2: Tuple[float, float, float]) -> float:
        """Calculates 3D Euclidean distance between two points."""
        return math.sqrt((p1[0] - p2[0])**2 + (p1[1] - p2[1])**2 + (p1[2] - p2[2])**2)

    @staticmethod
    def _angle_between_vectors(v1: np.ndarray, v2: np.ndarray) -> float:
        """Calculates the angle in radians between two 3D vectors."""
        norm_v1 = np.linalg.norm(v1)
        norm_v2 = np.linalg.norm(v2)
        if norm_v1 == 0 or norm_v2 == 0:
            return 0.0
        cos_theta = np.dot(v1, v2) / (norm_v1 * norm_v2)
        cos_theta = np.clip(cos_theta, -1.0, 1.0)
        return math.acos(cos_theta)

    @classmethod
    def extract_features(cls, landmarks: List[Tuple[float, float, float]]) -> np.ndarray:
        """
        Extracts ~30-40 geometric features from 21 hand landmarks.
        Returns a numpy array of the extracted features.
        """
        if len(landmarks) != 21:
            raise ValueError("Exactly 21 landmarks are required.")

        landmarks_np = np.array(landmarks)
        
        # Calculate base scale: distance from wrist to middle finger MCP
        wrist = landmarks[cls.WRIST]
        middle_mcp = landmarks[cls.MIDDLE_MCP]
        hand_size = cls._distance(wrist, middle_mcp)
        
        # Prevent division by zero
        if hand_size < 1e-6:
            hand_size = 1e-6

        features = []

        # 1. 5 fingertip-to-wrist distances (normalized)
        tips = [cls.THUMB_TIP, cls.INDEX_TIP, cls.MIDDLE_TIP, cls.RING_TIP, cls.PINKY_TIP]
        for tip in tips:
            dist = cls._distance(landmarks[tip], wrist)
            features.append(dist / hand_size)

        # 2. 5 finger extension ratios (tip-to-MCP distance / palm size)
        mcps = [cls.THUMB_CMC, cls.INDEX_MCP, cls.MIDDLE_MCP, cls.RING_MCP, cls.PINKY_MCP]
        for tip, mcp in zip(tips, mcps):
            dist = cls._distance(landmarks[tip], landmarks[mcp])
            features.append(dist / hand_size)

        # 3. 10 inter-finger angles (combining different tips)
        wrist_pt = landmarks_np[cls.WRIST]
        for i in range(len(tips)):
            for j in range(i + 1, len(tips)):
                v1 = landmarks_np[tips[i]] - wrist_pt
                v2 = landmarks_np[tips[j]] - wrist_pt
                angle = cls._angle_between_vectors(v1, v2)
                features.append(angle)

        # 4. Hand bounding box aspect ratio
        xs = landmarks_np[:, 0]
        ys = landmarks_np[:, 1]
        width = np.max(xs) - np.min(xs)
        height = np.max(ys) - np.min(ys)
        aspect_ratio = width / height if height > 1e-6 else 0
        features.append(aspect_ratio)

        # 5. Palm angle (wrist to middle finger MCP)
        palm_vector = landmarks_np[cls.MIDDLE_MCP] - landmarks_np[cls.WRIST]
        vertical_vector = np.array([0, -1, 0]) # Assuming y points down in images
        palm_angle = cls._angle_between_vectors(palm_vector, vertical_vector)
        features.append(palm_angle)

        # 6. Thumb-index web angle
        thumb_dir = landmarks_np[cls.THUMB_TIP] - landmarks_np[cls.THUMB_CMC]
        index_dir = landmarks_np[cls.INDEX_TIP] - landmarks_np[cls.INDEX_MCP]
        web_angle = cls._angle_between_vectors(thumb_dir, index_dir)
        features.append(web_angle)

        # 7. Finger curl amounts (5 values) - angle between MCP-PIP and PIP-TIP
        pips = [cls.THUMB_MCP, cls.INDEX_PIP, cls.MIDDLE_PIP, cls.RING_PIP, cls.PINKY_PIP]
        for mcp, pip, tip in zip(mcps, pips, tips):
            v1 = landmarks_np[pip] - landmarks_np[mcp]
            v2 = landmarks_np[tip] - landmarks_np[pip]
            curl_angle = cls._angle_between_vectors(v1, v2)
            features.append(curl_angle)

        return np.array(features, dtype=float)


class FallbackRuleClassifier:
    """
    A rule-based classifier using finger-up/down heuristics.
    Used as a fallback when no trained model is available.

    The thumb is handled separately from the other four fingers because
    it moves laterally (side-to-side) rather than vertically.  Using the
    same wrist-distance heuristic for the thumb produces frequent false
    negatives, especially when the hand is rotated or viewed at an angle.
    """

    @staticmethod
    def _is_finger_up(landmarks: List[Tuple[float, float, float]],
                    tip_idx: int, pip_idx: int, wrist_idx: int) -> bool:
        """Check whether a *non-thumb* finger is extended.

        Compares the 3-D distance from fingertip-to-wrist against the
        PIP-to-wrist distance.  Works reliably for the four fingers that
        extend/retract roughly along the wrist-to-MCP axis.
        """
        tip_dist = FeatureExtractor._distance(landmarks[tip_idx], landmarks[wrist_idx])
        pip_dist = FeatureExtractor._distance(landmarks[pip_idx], landmarks[wrist_idx])
        return tip_dist > pip_dist

    @staticmethod
    def _is_thumb_extended(landmarks: List[Tuple[float, float, float]]) -> bool:
        """Dedicated thumb-extension check using *lateral* (x-axis) spread.

        The thumb's range of motion is primarily lateral relative to the
        palm, so comparing x-coordinates of THUMB_TIP vs THUMB_IP
        relative to the palm centre gives a much more reliable signal
        than a simple 3-D distance-to-wrist comparison.

        The check also includes a secondary 3-D distance test as a
        fallback so that the thumb is detected correctly even when the
        hand is rotated (e.g. thumbs-up with palm facing the camera).
        """
        thumb_tip = landmarks[FeatureExtractor.THUMB_TIP]
        thumb_ip  = landmarks[FeatureExtractor.THUMB_IP]
        thumb_mcp = landmarks[FeatureExtractor.THUMB_MCP]
        index_mcp = landmarks[FeatureExtractor.INDEX_MCP]
        wrist     = landmarks[FeatureExtractor.WRIST]

        # Primary check: is the thumb tip farther from the palm centre
        # (horizontally) than the thumb IP joint?
        # This captures the natural lateral extension of the thumb.
        palm_cx = (wrist[0] + index_mcp[0]) / 2.0
        tip_lateral  = abs(thumb_tip[0] - palm_cx)
        ip_lateral   = abs(thumb_ip[0]  - palm_cx)

        if tip_lateral > ip_lateral:
            return True

        # Secondary check: 3-D distance from tip to MCP vs IP to MCP.
        # Covers the case where the hand is rotated and the lateral
        # spread is not visible on the x-axis (e.g. thumbs-up viewed
        # from the side).
        # Guard: also require that the tip is farther from the *wrist*
        # than the IP joint.  In a fist the thumb curls toward the wrist,
        # so this guard prevents false positives.
        tip_to_mcp = FeatureExtractor._distance(thumb_tip, thumb_mcp)
        ip_to_mcp  = FeatureExtractor._distance(thumb_ip,  thumb_mcp)
        tip_to_wrist = FeatureExtractor._distance(thumb_tip, wrist)
        ip_to_wrist  = FeatureExtractor._distance(thumb_ip,  wrist)
        return tip_to_mcp > ip_to_mcp * 1.3 and tip_to_wrist > ip_to_wrist

    @classmethod
    def classify(cls, landmarks: List[Tuple[float, float, float]]) -> Tuple[str, float]:
        """Classifies the gesture using geometric heuristic rules aligned with GP1 Table 1.4 & Slide 10:
        open_palm, fist, point, peace, thumbs_up, pinch, ok_sign.
        """
        if len(landmarks) != 21:
            return ("none", 0.0)

        wrist = landmarks[FeatureExtractor.WRIST]
        middle_mcp = landmarks[FeatureExtractor.MIDDLE_MCP]
        palm_size = max(FeatureExtractor._distance(wrist, middle_mcp), 1e-4)

        # 4 fingers extension checks
        index_up  = cls._is_finger_up(landmarks, FeatureExtractor.INDEX_TIP,  FeatureExtractor.INDEX_PIP,  FeatureExtractor.WRIST)
        middle_up = cls._is_finger_up(landmarks, FeatureExtractor.MIDDLE_TIP, FeatureExtractor.MIDDLE_PIP, FeatureExtractor.WRIST)
        ring_up   = cls._is_finger_up(landmarks, FeatureExtractor.RING_TIP,   FeatureExtractor.RING_PIP,   FeatureExtractor.WRIST)
        pinky_up  = cls._is_finger_up(landmarks, FeatureExtractor.PINKY_TIP,  FeatureExtractor.PINKY_PIP,  FeatureExtractor.WRIST)
        fingers_up_count = sum([index_up, middle_up, ring_up, pinky_up])

        # Thumb landmarks
        thumb_tip = landmarks[FeatureExtractor.THUMB_TIP]
        thumb_ip  = landmarks[FeatureExtractor.THUMB_IP]
        thumb_mcp = landmarks[FeatureExtractor.THUMB_MCP]

        # Normalized pinch distance: Euclidean distance between thumb tip and index tip
        pinch_dist_norm = FeatureExtractor._distance(thumb_tip, landmarks[FeatureExtractor.INDEX_TIP]) / palm_size
        idx_ext = FeatureExtractor._distance(
            landmarks[FeatureExtractor.INDEX_TIP], landmarks[FeatureExtractor.INDEX_MCP]
        ) / palm_size

        # OK Sign: thumb and index fingertips are close, the index is curled,
        # and the other three fingers are extended.
        if (not index_up and middle_up and ring_up and pinky_up
                and pinch_dist_norm < 0.20):
            return ("ok_sign", 0.95)

        # Pinch with slightly curled index: detect before fingers_up_count == 0
        # so a pinch is never misclassified as a fist (accidental click), while
        # requiring idx_ext > 0.48 so a tight closed fist never triggers pinch.
        if (pinch_dist_norm < 0.20 and not (middle_up and ring_up and pinky_up)
                and idx_ext > 0.48):
            return ("pinch", 0.92)

        # 1. Closed Fist vs Thumbs Up (all 4 fingers curled)
        if fingers_up_count == 0:
            thumb_upward = (thumb_tip[1] < thumb_mcp[1] - 0.04) and (thumb_tip[1] < thumb_ip[1])
            thumb_dist_wrist = FeatureExtractor._distance(thumb_tip, wrist) / palm_size
            if thumb_upward and thumb_dist_wrist > 1.15:
                return ("thumbs_up", 0.95)
            else:
                return ("fist", 0.92)

        # 2. OK Sign vs Open Palm (all 4 fingers extended)
        if fingers_up_count == 4:
            if pinch_dist_norm < 0.20:
                return ("ok_sign", 0.95)
            else:
                return ("open_palm", 0.95)

        # 3. Two Fingers (Peace / V-sign / Scroll): index + middle up, ring + pinky curled
        if index_up and middle_up and not ring_up and not pinky_up:
            return ("peace", 0.95)

        # 4. Point vs Pinch (index finger active, middle/ring/pinky curled)
        if index_up and not middle_up and not ring_up and not pinky_up:
            if pinch_dist_norm < 0.20:
                return ("pinch", 0.95)
            elif pinch_dist_norm >= 0.25:
                return ("point", 0.95)

        # 5. General Pinch fallback (if index slightly curled to meet thumb)
        if pinch_dist_norm < 0.18 and not (middle_up and ring_up and pinky_up):
            return ("pinch", 0.92)

        return ("none", 0.0)


class GestureClassifierML:
    """
    Machine Learning gesture classifier for 21-landmark coordinates.
    Supports SVM and Random Forest models.
    """

    def __init__(self, model_type: str = 'svm'):
        """
        Initializes the classifier.
        Args:
            model_type (str): The type of model to use ('svm' or 'rf').
        """
        self.model_type = model_type.lower()
        if self.model_type == 'svm':
            self.model = SVC(kernel='rbf', probability=True, random_state=42)
        elif self.model_type == 'rf':
            self.model = RandomForestClassifier(n_estimators=100, random_state=42)
        else:
            raise ValueError("Unsupported model type. Choose 'svm' or 'rf'.")
            
        self.is_trained = False
        self.classes_: Optional[np.ndarray] = None

    def train(self, X: np.ndarray, y: np.ndarray) -> None:
        """
        Trains the classifier.
        Args:
            X (np.ndarray): The feature vectors.
            y (np.ndarray): The labels.
        """
        try:
            self.model.fit(X, y)
            self.classes_ = self.model.classes_
            self.is_trained = True
        except Exception as e:
            print(f"Error during training: {e}")
            raise

    def classify(self, landmarks: List[Tuple[float, float, float]]) -> Tuple[str, float]:
        """
        Classifies the gesture from raw landmarks.
        Falls back to rule-based classification if not trained.
        
        Args:
            landmarks: A list of 21 (x, y, z) tuples representing hand landmarks.
            
        Returns:
            Tuple containing the predicted gesture name and the confidence score.
        """
        if not self.is_trained:
            # Fallback to rule-based heuristic
            return FallbackRuleClassifier.classify(landmarks)

        try:
            features = FeatureExtractor.extract_features(landmarks)
            features = features.reshape(1, -1)
            
            # Prediction
            pred_probs = self.model.predict_proba(features)[0]
            best_idx = np.argmax(pred_probs)
            confidence = float(pred_probs[best_idx])
            gesture = str(self.classes_[best_idx])
            
            return (gesture, confidence)
        except Exception as e:
            print(f"Error during classification: {e}")
            return ("none", 0.0)

    def save_model(self, path: str) -> None:
        """
        Saves the trained model to a file.
        Args:
            path (str): The file path (should end in .pkl).
        """
        if not self.is_trained:
            raise ValueError("Cannot save an untrained model.")
            
        try:
            model_data = {
                'model_type': self.model_type,
                'model': self.model,
                'classes_': self.classes_
            }
            with open(path, 'wb') as f:
                pickle.dump(model_data, f)
        except Exception as e:
            print(f"Error saving model to {path}: {e}")
            raise

    def load_model(self, path: str) -> None:
        """
        Loads a trained model from a file.
        Args:
            path (str): The file path.
        """
        try:
            with open(path, 'rb') as f:
                model_data = pickle.load(f)
                
            self.model_type = model_data.get('model_type', self.model_type)
            self.model = model_data['model']
            self.classes_ = model_data['classes_']
            self.is_trained = True
        except Exception as e:
            print(f"Error loading model from {path}: {e}")
            raise
