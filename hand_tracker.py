from __future__ import annotations

import time
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Optional, Tuple

import cv2
import numpy as np
import mediapipe as mp


# ----------------------------
# Filters (smooth without lag)
# ----------------------------

def _clamp(x: float, lo: float, hi: float) -> float:
    return lo if x < lo else hi if x > hi else x


@dataclass
class OneEuroFilter1D:
    """
    One Euro Filter (Casiez et al.) for a single scalar.
    Great for hand tracking: smooth when slow, responsive when fast.
    """
    min_cutoff: float = 1.0   # higher = less smoothing
    beta: float = 0.02        # higher = more responsiveness on fast moves
    d_cutoff: float = 1.0

    _x_prev: Optional[float] = None
    _dx_prev: float = 0.0
    _t_prev: Optional[float] = None

    def _alpha(self, cutoff: float, dt: float) -> float:
        # alpha = 1 / (1 + tau/dt), tau = 1/(2*pi*cutoff)
        tau = 1.0 / (2.0 * math.pi * cutoff)
        return 1.0 / (1.0 + tau / dt)

    def __call__(self, x: float, t: float) -> float:
        if self._t_prev is None:
            self._t_prev = t
            self._x_prev = x
            self._dx_prev = 0.0
            return x

        dt = t - self._t_prev
        if dt <= 0:
            dt = 1e-3

        # derivative of signal
        dx = (x - (self._x_prev if self._x_prev is not None else x)) / dt

        # smooth derivative
        a_d = self._alpha(self.d_cutoff, dt)
        dx_hat = a_d * dx + (1.0 - a_d) * self._dx_prev

        # adaptive cutoff
        cutoff = self.min_cutoff + self.beta * abs(dx_hat)

        # smooth signal
        a = self._alpha(cutoff, dt)
        x_hat = a * x + (1.0 - a) * (self._x_prev if self._x_prev is not None else x)

        # store state
        self._t_prev = t
        self._x_prev = x_hat
        self._dx_prev = dx_hat

        return x_hat


# ----------------------------
# Hand tracker (MediaPipe Tasks)
# ----------------------------

class HandTracker:
    """
    Python 3.14-friendly Hand Tracker using mediapipe.tasks (NOT mp.solutions).

    Main call:
      get_tracked_data(frame_bgr) -> (x, y, velocity_px_per_sec)

    Optional:
      find_position(frame_bgr) -> (x, y, velocity_px_per_sec, is_palm_open)
    """

    def __init__(
        self,
        max_hands: int = 1,
        detection_con: float = 0.35,
        track_con: float = 0.35,
        model_path: str = "P:/Coding/Fruit Frenzy Saga/assets/models/hand_landmarker.task",
        # Tracking feel:
        min_cutoff: float = 1.2,
        beta: float = 0.05,
        max_jump_px: float = 120.0,
        downscale_width: int = 640,
    ):
        model_file = Path(model_path)
        if not model_file.exists():
            raise FileNotFoundError(
                f"Missing model file: {model_file}\n"
                f"Download hand_landmarker.task into P:/Coding/Fruit Frenzy Saga/assets/models/ and try again."
            )

        # Tasks imports
        from mediapipe.tasks import python as mp_python
        from mediapipe.tasks.python import vision as mp_vision

        self._mp_vision = mp_vision
        base_opts = mp_python.BaseOptions(model_asset_path=str(model_file))

        # VIDEO mode is crucial for stable tracking
        options = mp_vision.HandLandmarkerOptions(
            base_options=base_opts,
            running_mode=mp_vision.RunningMode.VIDEO,
            num_hands=max_hands,
            min_hand_detection_confidence=float(detection_con),
            min_hand_presence_confidence=float(detection_con),
            min_tracking_confidence=float(track_con),
        )
        self._landmarker = mp_vision.HandLandmarker.create_from_options(options)

        # Filters
        self._fx = OneEuroFilter1D(min_cutoff=min_cutoff, beta=beta)
        self._fy = OneEuroFilter1D(min_cutoff=min_cutoff, beta=beta)

        # State for velocity + jump rejection
        self._prev_x: Optional[float] = None
        self._prev_y: Optional[float] = None
        self._prev_t: Optional[float] = None
        self._max_jump_px = float(max_jump_px)

        # Speed/stability: process smaller frame then map back up
        self._downscale_width = int(downscale_width)

    def _prep_frame(self, frame_bgr: np.ndarray) -> Tuple[mp.Image, int, int, float]:
        """
        Returns: mp_image, w, h, scale (from downscaled -> original)
        """
        h0, w0 = frame_bgr.shape[:2]
        scale = 1.0

        frame = frame_bgr
        if w0 > self._downscale_width:
            scale = w0 / self._downscale_width
            new_w = self._downscale_width
            new_h = int(h0 / scale)
            frame = cv2.resize(frame_bgr, (new_w, new_h), interpolation=cv2.INTER_LINEAR)

        frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=frame_rgb)
        return mp_image, frame.shape[1], frame.shape[0], scale

    def _pointer_from_landmarks(self, lm, w: int, h: int) -> Tuple[int, int]:
        """
        Robust pointer: blend index TIP (8) with PIP (6).
        TIP is precise but jittery; PIP stabilizes it.
        """
        tip = lm[8]
        pip = lm[6]

        x = 0.72 * tip.x + 0.28 * pip.x
        y = 0.72 * tip.y + 0.28 * pip.y

        return int(x * w), int(y * h)

    def _palm_open(self, lm) -> bool:
        """
        Simple open palm heuristic using normalized distances.
        """
        wrist = lm[0]
        tips = [lm[8], lm[12], lm[16], lm[20]]

        def dist(a, b) -> float:
            dx = a.x - b.x
            dy = a.y - b.y
            return (dx * dx + dy * dy) ** 0.5

        avg = sum(dist(t, wrist) for t in tips) / 4.0
        return avg > 0.22  # tune if needed

    # ----------------------------
    # Public API
    # ----------------------------

    def find_position(self, img_bgr: np.ndarray) -> Tuple[Optional[int], Optional[int], float, bool]:
        """
        Returns (x, y, velocity_px_per_sec, is_palm_open)
        """
        t_now = time.time()
        timestamp_ms = int(t_now * 1000)

        mp_image, w, h, scale = self._prep_frame(img_bgr)

        result = self._landmarker.detect_for_video(mp_image, timestamp_ms)
        if not result.hand_landmarks:
            # reset velocity state softly
            self._prev_x = None
            self._prev_y = None
            self._prev_t = None
            return None, None, 0.0, False

        lm = result.hand_landmarks[0]

        # pointer in DOWN SCALED coords
        x_ds, y_ds = self._pointer_from_landmarks(lm, w, h)
        is_open = self._palm_open(lm)

        # map back to ORIGINAL coords
        x = float(x_ds * scale)
        y = float(y_ds * scale)

        # One Euro smoothing (in original coords)
        x_s = self._fx(x, t_now)
        y_s = self._fy(y, t_now)

        # Jump rejection (ignore sudden mis-detections)
        if self._prev_x is not None and self._prev_y is not None:
            jump = math.hypot(x_s - self._prev_x, y_s - self._prev_y)
            if jump > self._max_jump_px:
                # keep previous point; don't let it teleport
                x_s, y_s = self._prev_x, self._prev_y

        # Velocity in px/sec
        vel = 0.0
        if self._prev_t is not None and self._prev_x is not None and self._prev_y is not None:
            dt = t_now - self._prev_t
            if dt <= 0:
                dt = 1e-3
            vel = math.hypot(x_s - self._prev_x, y_s - self._prev_y) / dt

        self._prev_x, self._prev_y, self._prev_t = x_s, y_s, t_now

        return int(x_s), int(y_s), float(vel), bool(is_open)

    def get_tracked_data(self, img_bgr: np.ndarray) -> Tuple[Optional[int], Optional[int], float]:
        """
        Backwards-compatible: returns (x, y, velocity)
        """
        x, y, v, _is_open = self.find_position(img_bgr)
        return x, y, v