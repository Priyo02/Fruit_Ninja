from __future__ import annotations

import math
import time
from dataclasses import dataclass
from typing import Optional, Tuple

import cv2

from sensors import WebcamStream
from hand_tracker import HandTracker


class InputProvider:
    def __init__(self, width: int, height: int) -> None:
        self.width = width
        self.height = height

    def get_input(self) -> Tuple[Optional[int], Optional[int], float, bool]:
        """
        Returns (x, y, velocity, is_paused)
        x, y: Screen coordinates (or None)
        velocity: Pixels per second
        is_paused: Boolean (e.g. open palm)
        """
        return None, None, 0.0, False

    def cleanup(self) -> None:
        pass


@dataclass
class _MouseState:
    x: int = 0
    y: int = 0
    left_down: bool = False


class MouseInput(InputProvider):
    """
    pygame-free mouse input.

    IMPORTANT:
    - Call `attach(window)` after creating this object, or pass window to constructor.
    - This tracks mouse position and left button state via pyglet window events.
    """

    def __init__(self, width: int, height: int, window=None) -> None:
        super().__init__(width, height)
        self.state = _MouseState()
        self.prev_pos: Optional[Tuple[int, int]] = None
        self.prev_time = time.time()

        if window is not None:
            self.attach(window)

    def attach(self, window) -> None:
        """
        Attach pyglet mouse event handlers to the given window.
        """
        # Pyglet uses bottom-left origin. Your game logic uses y-down.
        # We'll convert here so the rest of the code stays y-down like pygame.
        @window.event
        def on_mouse_motion(x: int, y: int, dx: int, dy: int) -> None:
            self.state.x = x
            self.state.y = self.height - y  # convert to y-down

        @window.event
        def on_mouse_drag(x: int, y: int, dx: int, dy: int, buttons: int, modifiers: int) -> None:
            self.state.x = x
            self.state.y = self.height - y  # convert to y-down

        @window.event
        def on_mouse_press(x: int, y: int, button: int, modifiers: int) -> None:
            # pyglet.window.mouse.LEFT == 1 (but avoid importing mouse here)
            if button == 1:
                self.state.left_down = True
                self.state.x = x
                self.state.y = self.height - y

        @window.event
        def on_mouse_release(x: int, y: int, button: int, modifiers: int) -> None:
            if button == 1:
                self.state.left_down = False
                self.prev_pos = None  # reset trail tracking

    def get_input(self) -> Tuple[Optional[int], Optional[int], float, bool]:
        cur_time = time.time()
        dt = cur_time - self.prev_time
        if dt <= 0:
            dt = 0.001

        mx, my = self.state.x, self.state.y

        # Only track blade if left click held
        if not self.state.left_down:
            self.prev_pos = None
            self.prev_time = cur_time
            return None, None, 0.0, False

        velocity = 0.0
        if self.prev_pos is not None:
            dist = math.hypot(mx - self.prev_pos[0], my - self.prev_pos[1])
            velocity = dist / dt

        self.prev_pos = (mx, my)
        self.prev_time = cur_time
        return mx, my, velocity, False  # mouse has no gesture pause


class HandInput(InputProvider):
    def __init__(self, width: int, height: int) -> None:
        super().__init__(width, height)

        # Initialize webcam and tracker (your existing threaded sensors logic)
        self.webcam = WebcamStream(src=0, width=width, height=height).start()
        self.tracker = HandTracker(detection_con=0.6, track_con=0.6)

        self.cam_w = 1200
        self.cam_h = 675

    def get_input(self) -> Tuple[Optional[int], Optional[int], float, bool]:
        frame = self.webcam.read()
        if frame is None:
            return None, None, 0.0, False

        frame = cv2.flip(frame, 1)

        res = self.tracker.find_position(frame)
        if not res:
            return None, None, 0.0, False

        tx, ty, velocity, is_palm_open = res

        if tx is None:
            return None, None, 0.0, False

        sx = int((tx / self.cam_w) * self.width)
        sy = int((ty / self.cam_h) * self.height)
        return sx, sy, float(velocity), bool(is_palm_open)

    def get_frame(self):
        """
        Optional: return a frame for drawing background.
        This is still BGR OpenCV frame.
        """
        frame = getattr(self.webcam, "frame", None)
        if frame is not None:
            frame = cv2.flip(frame, 1)
        return frame

    def cleanup(self) -> None:
        self.webcam.stop()