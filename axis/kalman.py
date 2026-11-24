import numpy as np
from typing import Tuple

class KalmanFilter2D:
    """
    A 2D Kalman filter for cursor trajectory smoothing.
    
    This filter uses 4 state variables: x, y, dx (velocity_x), dy (velocity_y).
    It provides temporal state prediction to eliminate hand tremor and jitter,
    ensuring fluid cursor translation.
    
    Attributes:
        process_noise (float): Variance of the process noise.
        measurement_noise (float): Variance of the measurement noise.
        dt (float): Time step between frames.
    """
    
    def __init__(self, process_noise: float = 1e-4, measurement_noise: float = 1e-1, dt: float = 1/30):
        """
        Initialize the 2D Kalman Filter.
        
        Args:
            process_noise: Variance of the process noise.
            measurement_noise: Variance of the measurement noise.
            dt: Time step between updates (default ~1/30 for 30fps).
        """
        self.dt = dt
        
        # State vector: [x, y, dx, dy]
        self.state = np.zeros(4)
        
        # State covariance matrix P
        self.covariance = np.eye(4)
        
        # State transition matrix F
        self.F = np.array([
            [1.0, 0.0,  dt, 0.0],
            [0.0, 1.0, 0.0,  dt],
            [0.0, 0.0, 1.0, 0.0],
            [0.0, 0.0, 0.0, 1.0]
        ])
        
        # Observation matrix H
        self.H = np.array([
            [1.0, 0.0, 0.0, 0.0],
            [0.0, 1.0, 0.0, 0.0]
        ])
        
        # Process noise covariance matrix Q
        self.Q = np.eye(4) * process_noise
        
        # Measurement noise covariance matrix R
        self.R = np.eye(2) * measurement_noise

    def predict(self) -> Tuple[float, float]:
        """
        Predict the next state of the system.
        
        Returns:
            Tuple[float, float]: The predicted (x, y) coordinates.
        """
        # Predict state: X = F * X
        self.state = np.dot(self.F, self.state)
        
        # Predict covariance: P = F * P * F^T + Q
        self.covariance = np.dot(self.F, np.dot(self.covariance, self.F.T)) + self.Q
        
        return float(self.state[0]), float(self.state[1])

    def update(self, mx: float, my: float) -> Tuple[float, float]:
        """
        Update the state with a new measurement.
        
        Args:
            mx: Measured x coordinate.
            my: Measured y coordinate.
            
        Returns:
            Tuple[float, float]: The updated (x, y) coordinates after incorporating the measurement.
        """
        # Guard: if the measurement is NaN or Inf (corrupted MediaPipe
        # output), skip the update and return the last predicted position.
        if not (np.isfinite(mx) and np.isfinite(my)):
            return float(self.state[0]), float(self.state[1])

        # Measurement vector Z
        Z = np.array([mx, my])
        
        # Innovation/measurement residual: y = Z - H * X
        y = Z - np.dot(self.H, self.state)
        
        # Innovation covariance: S = H * P * H^T + R
        S = np.dot(self.H, np.dot(self.covariance, self.H.T)) + self.R
        
        # Kalman gain: K = P * H^T * S^-1
        K = np.dot(self.covariance, np.dot(self.H.T, np.linalg.inv(S)))
        
        # Update state: X = X + K * y
        self.state = self.state + np.dot(K, y)
        
        # Update covariance: P = (I - K * H) * P
        I = np.eye(4)
        self.covariance = np.dot(I - np.dot(K, self.H), self.covariance)
        
        return float(self.state[0]), float(self.state[1])

    def reset(self, x: float = 0.0, y: float = 0.0):
        """
        Reset the filter state to a specific position.
        
        Args:
            x: The x coordinate to reset to.
            y: The y coordinate to reset to.
        """
        self.state = np.array([float(x), float(y), 0.0, 0.0])
        self.covariance = np.eye(4)
