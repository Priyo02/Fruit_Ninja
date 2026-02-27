from __future__ import annotations

import time
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Optional, Tuple
import math
import cv2
import numpy as np
import mediapipe as mp


# -----------------------------
# Webcam stream (threaded)
# -----------------------------

class WebcamStream:
    def __init__(self, src: int = 0, width: int = 640, height: int = 480):
        self.src = src
        self.width = width
        self.height = height

        self.cap: Optional[cv2.VideoCapture] = None
        self.frame: Optional[np.ndarray] = None
        self.stopped = True
        self._thread: Optional[threading.Thread] = None

    def start(self):
        # Try a couple of backends (Windows can vary)
        backends = [cv2.CAP_DSHOW, cv2.CAP_MSMF, 0]

        self.cap = None
        for backend in backends:
            try:
                cap = cv2.VideoCapture(self.src, backend) if backend != 0 else cv2.VideoCapture(self.src)
                if cap is not None and cap.isOpened():
                    self.cap = cap
                    break
                if cap is not None:
                    cap.release()
            except Exception:
                pass

        if self.cap is None or not self.cap.isOpened():
            raise RuntimeError(
                f"Could not open webcam (src={self.src}). "
                f"Close apps using the camera (Zoom/Teams/OBS) and try again."
            )

        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.width)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.height)

        # Warm up: grab a few frames so .frame isn't None forever
        for _ in range(10):
            ok, frame = self.cap.read()
            if ok:
                self.frame = frame
                break
            time.sleep(0.02)

        self.stopped = False
        self._thread = threading.Thread(target=self.update, daemon=True)
        self._thread.start()
        return self

    def update(self):
        assert self.cap is not None
        while not self.stopped:
            ok, frame = self.cap.read()
            if ok:
                self.frame = frame

    def read(self) -> Optional[np.ndarray]:
        return self.frame

    def stop(self):
        self.stopped = True
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=1.0)
        if self.cap:
            self.cap.release()
        self.cap = None


# -----------------------------
# Hand tracker (MediaPipe Tasks)
# -----------------------------

@dataclass
class _VelState:
    prev_x: Optional[float] = None
    prev_y: Optional[float] = None
    prev_t: float = 0.0


class HandTracker:
    def __init__(
        self,
        max_hands: int = 1,
        detection_con: float = 0.3,
        track_con: float = 0.3,
        model_path: str = "P:/Coding/Fruit Frenzy Saga/assets/models/hand_landmarker.task",
    ):
        model_file = Path(model_path)
        if not model_file.exists():
            raise FileNotFoundError(f"Model not found: {model_file}")

        from mediapipe.tasks import python as mp_python
        from mediapipe.tasks.python import vision as mp_vision

        self._mp_vision = mp_vision

        base = mp_python.BaseOptions(model_asset_path=str(model_file))
        opts = mp_vision.HandLandmarkerOptions(
            base_options=base,
            running_mode=mp_vision.RunningMode.VIDEO,
            num_hands=max_hands,
            min_hand_detection_confidence=float(detection_con),
            min_hand_presence_confidence=float(detection_con),
            min_tracking_confidence=float(track_con),
        )
        self._landmarker = mp_vision.HandLandmarker.create_from_options(opts)

        self._prev_x: Optional[float] = None
        self._prev_y: Optional[float] = None
        self._prev_t: Optional[float] = None

    def find_position(self, frame_bgr: np.ndarray) -> Tuple[Optional[int], Optional[int], float, bool]:
        """
        Returns (x, y, velocity_px_per_sec, is_palm_open)
        x,y are pixel coords in the SAME frame you pass in.
        """
        if frame_bgr is None:
            return None, None, 0.0, False

        h, w = frame_bgr.shape[:2]

        # Convert to RGB and ensure contiguous memory (important)
        frame_rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
        frame_rgb = np.ascontiguousarray(frame_rgb)

        mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=frame_rgb)

        # Monotonic timestamp (VIDEO mode requires increasing timestamps)
        t = time.perf_counter()
        ts_ms = int(t * 1000)

        result = self._landmarker.detect_for_video(mp_image, ts_ms)
        if not result.hand_landmarks:
            self._prev_x = self._prev_y = self._prev_t = None
            return None, None, 0.0, False

        lm = result.hand_landmarks[0]  # 21 landmarks

        # More stable pointer than tip-only: blend TIP(8) + PIP(6)
        tip = lm[8]
        pip = lm[6]
        x = (0.72 * tip.x + 0.28 * pip.x) * w
        y = (0.72 * tip.y + 0.28 * pip.y) * h

        # palm-open heuristic
        wrist = lm[0]
        tips = [lm[8], lm[12], lm[16], lm[20]]
        avg = sum(math.hypot(ti.x - wrist.x, ti.y - wrist.y) for ti in tips) / 4.0
        is_open = avg > 0.22

        # velocity px/sec
        vel = 0.0
        if self._prev_t is not None and self._prev_x is not None and self._prev_y is not None:
            dt = t - self._prev_t
            if dt <= 0:
                dt = 1e-3
            vel = math.hypot(x - self._prev_x, y - self._prev_y) / dt

        self._prev_x, self._prev_y, self._prev_t = x, y, t
        return int(x), int(y), float(vel), bool(is_open)

    def get_tracked_data(self, frame_bgr: np.ndarray) -> Tuple[Optional[int], Optional[int], float]:
        x, y, v, _ = self.find_position(frame_bgr)
        return x, y, v