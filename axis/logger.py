import csv
import json
import os
import threading
from datetime import datetime
from dataclasses import dataclass, field
from typing import Dict, Any, Optional

@dataclass
class SessionStats:
    """Dataclass holding computed statistics for a single session."""
    duration_sec: float = 0.0
    avg_fps: float = 0.0
    min_fps: float = 0.0
    max_fps: float = 0.0
    avg_latency_ms: float = 0.0
    min_latency_ms: float = 0.0
    max_latency_ms: float = 0.0
    gesture_counts: Dict[str, int] = field(default_factory=dict)
    action_counts: Dict[str, int] = field(default_factory=dict)
    total_frames: int = 0

class SessionLogger:
    """Thread-safe performance logger for the AXIS gesture interface."""
    
    def __init__(self, log_landmarks: bool = False):
        self.log_landmarks = log_landmarks
        self._lock = threading.Lock()
        
        # Calculate log directory relative to the project root
        self.project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        self.log_dir = os.path.join(self.project_root, 'logs')
        os.makedirs(self.log_dir, exist_ok=True)
        
        self.session_start_time: Optional[datetime] = None
        self.csv_file = None
        self.csv_writer = None
        self.log_filename = ""
        self.summary_filename = ""
        
        # Temporary storage for calculating stats
        self._fps_history = []
        self._latency_history = []
        self._gesture_counts = {}
        self._action_counts = {}
        
    def start_session(self) -> None:
        """Starts a new logging session, creating necessary log files."""
        with self._lock:
            self.session_start_time = datetime.now()
            timestamp_str = self.session_start_time.strftime("%Y%m%d_%H%M%S")
            self.log_filename = os.path.join(self.log_dir, f"session_{timestamp_str}.csv")
            self.summary_filename = os.path.join(self.log_dir, f"session_{timestamp_str}_summary.json")
            
            self._fps_history.clear()
            self._latency_history.clear()
            self._gesture_counts.clear()
            self._action_counts.clear()
            
            self.csv_file = open(self.log_filename, mode='w', newline='', encoding='utf-8')
            fieldnames = ['timestamp', 'gesture', 'confidence', 'mapped_action', 'fps', 'latency_ms']
            if self.log_landmarks:
                fieldnames.append('landmarks')
                
            self.csv_writer = csv.DictWriter(self.csv_file, fieldnames=fieldnames)
            self.csv_writer.writeheader()

    def log_frame(self, timestamp: float, gesture: str, confidence: float, 
                  mapped_action: Optional[str], fps: float, latency_ms: float, 
                  landmarks: Optional[Dict[str, Any]] = None) -> None:
        """Logs per-frame data thread-safely."""
        with self._lock:
            if not self.csv_writer:
                return
                
            row = {
                'timestamp': timestamp,
                'gesture': gesture,
                'confidence': confidence,
                'mapped_action': mapped_action or "",
                'fps': fps,
                'latency_ms': latency_ms
            }
            if self.log_landmarks:
                row['landmarks'] = json.dumps(landmarks) if landmarks else ""
                
            self.csv_writer.writerow(row)
            
            # Update stats for summary
            self._fps_history.append(fps)
            self._latency_history.append(latency_ms)
            
            if gesture:
                self._gesture_counts[gesture] = self._gesture_counts.get(gesture, 0) + 1
            if mapped_action:
                self._action_counts[mapped_action] = self._action_counts.get(mapped_action, 0) + 1

    def end_session(self) -> SessionStats:
        """Ends the current session, closes files, and generates a summary."""
        with self._lock:
            if self.csv_file:
                self.csv_file.close()
                self.csv_file = None
                self.csv_writer = None
                
            duration = 0.0
            if self.session_start_time:
                duration = (datetime.now() - self.session_start_time).total_seconds()
                self.session_start_time = None
                
            stats = SessionStats(
                duration_sec=duration,
                total_frames=len(self._fps_history),
                gesture_counts=self._gesture_counts.copy(),
                action_counts=self._action_counts.copy()
            )
            
            if self._fps_history:
                stats.avg_fps = sum(self._fps_history) / len(self._fps_history)
                stats.min_fps = min(self._fps_history)
                stats.max_fps = max(self._fps_history)
                
            if self._latency_history:
                stats.avg_latency_ms = sum(self._latency_history) / len(self._latency_history)
                stats.min_latency_ms = min(self._latency_history)
                stats.max_latency_ms = max(self._latency_history)
                
            # Write summary JSON
            if self.summary_filename:
                try:
                    with open(self.summary_filename, mode='w', encoding='utf-8') as f:
                        json.dump({
                            "duration_sec": stats.duration_sec,
                            "total_frames": stats.total_frames,
                            "fps": {
                                "avg": stats.avg_fps,
                                "min": stats.min_fps,
                                "max": stats.max_fps
                            },
                            "latency_ms": {
                                "avg": stats.avg_latency_ms,
                                "min": stats.min_latency_ms,
                                "max": stats.max_latency_ms
                            },
                            "gesture_counts": stats.gesture_counts,
                            "action_counts": stats.action_counts
                        }, f, indent=4)
                except Exception as e:
                    print(f"Error saving summary: {e}")
                    
            return stats
