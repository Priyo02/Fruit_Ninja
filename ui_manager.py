from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

import pyglet
from pyglet import shapes


# Colors (RGB)
WHITE = (255, 255, 255)
BLACK = (0, 0, 0)
ORANGE = (255, 165, 0)
RED = (200, 50, 50)
GREEN = (50, 200, 50)
CYAN = (0, 255, 255)


_IMAGE_CACHE: dict[str, pyglet.image.AbstractImage] = {}


def _load_image(path: str) -> pyglet.image.AbstractImage:
    if path in _IMAGE_CACHE:
        return _IMAGE_CACHE[path]
    img = pyglet.image.load(path)
    _IMAGE_CACHE[path] = img
    return img


def _to_pyglet_y(y_down: float, screen_h: int) -> float:
    """Convert y-down (pygame) to y-up (pyglet) for drawing."""
    return float(screen_h - y_down)


@dataclass
class Rect:
    x: float
    y: float
    w: float
    h: float

    @property
    def cx(self) -> float:
        return self.x + self.w / 2

    @property
    def cy(self) -> float:
        return self.y + self.h / 2

    def contains(self, px: float, py: float) -> bool:
        # px,py are in y-down coordinates
        return (self.x <= px <= self.x + self.w) and (self.y <= py <= self.y + self.h)


class FrameButton:
    """Transparent button with rounded corners + white border (pyglet version)."""

    def __init__(self, x: int, y: int, w: int, h: int, text: str, action_code: str, use_image: Optional[str] = None):
        # x,y are top-left in y-down coordinates
        self.rect = Rect(float(x), float(y), float(w), float(h))
        self.text = text
        self.action = action_code

        self.hover = False
        self.scale = 1.0
        self.target_scale = 1.0

        self._sprite: Optional[pyglet.sprite.Sprite] = None
        self._image_raw: Optional[pyglet.image.AbstractImage] = None

        if use_image:
            try:
                path = f"P:/Coding/Fruit Frenzy Saga/assets/ui/buttons/{use_image}"
                if os.path.exists(path):
                    img = _load_image(path)
                    # anchor center so scaling stays centered
                    img.anchor_x = img.width // 2
                    img.anchor_y = img.height // 2
                    self._image_raw = img
            except Exception as e:
                print(f"Button image load error: {e}")

    def check_hover(self, mx: int, my: int) -> bool:
        self.hover = self.rect.contains(mx, my)
        self.target_scale = 1.05 if self.hover else 1.0
        return self.hover

    def check_click(self, mx: int, my: int, click: bool) -> Optional[str]:
        if click and self.rect.contains(mx, my):
            self.target_scale = 0.95
            return self.action
        return None

    def draw(self, screen_w: int, screen_h: int, font_name: str, font_size: int) -> None:
        # Smooth scale animation
        self.scale += (self.target_scale - self.scale) * 0.3

        scaled_w = self.rect.w * self.scale
        scaled_h = self.rect.h * self.scale

        # Centered scaled rect (still in y-down)
        cx, cy = self.rect.cx, self.rect.cy
        sx = cx - scaled_w / 2
        sy = cy - scaled_h / 2

        # Convert to pyglet y-up for drawing
        # For rectangles, pyglet uses bottom-left origin.
        draw_x = sx
        draw_y = _to_pyglet_y(sy + scaled_h, screen_h)  # bottom-left y in pyglet

        if self._image_raw is not None:
            # Draw image button (sprite)
            if self._sprite is None:
                self._sprite = pyglet.sprite.Sprite(self._image_raw)

            self._sprite.x = cx
            self._sprite.y = _to_pyglet_y(cy, screen_h)

            # sprite scaling relative to original image size to fit button
            self._sprite.scale_x = (scaled_w / self._image_raw.width)
            self._sprite.scale_y = (scaled_h / self._image_raw.height)
            self._sprite.draw()

        else:
            # Hover glow (subtle)
            if self.hover:
                glow = shapes.Rectangle(
                    draw_x - 5,
                    draw_y - 5,
                    scaled_w + 10,
                    scaled_h + 10,
                    color=WHITE,
                )
                glow.opacity = 30
                glow.draw()

            # Border (no fill)
            border = shapes.BorderedRectangle(
                draw_x,
                draw_y,
                scaled_w,
                scaled_h,
                border=2,
                color=(0, 0, 0),      # fill (transparent effect)
                border_color=WHITE,
            )
            border.opacity = 0
            border.draw()

            # Text centered
            label = pyglet.text.Label(
                self.text,
                font_name=font_name,
                font_size=font_size,
                x=cx,
                y=_to_pyglet_y(cy, screen_h),
                anchor_x="center",
                anchor_y="center",
                color=(255, 255, 255, 255),
            )
            label.draw()


class SceneManager:
    def relayout(self, width: int, height: int) -> None:
    # Recompute button positions based on new width/height
        cx = width // 2
        cy = height // 2

        self.btn_play.rect.x = cx - 100
        self.btn_play.rect.y = cy + 50

        self.btn_classic.rect.x = cx - 220
        self.btn_classic.rect.y = cy + 20
        self.btn_survival.rect.x = cx + 20
        self.btn_survival.rect.y = cy + 20
        self.btn_back_mode.rect.x = cx - 100
        self.btn_back_mode.rect.y = cy + 120

        self.btn_mouse.rect.x = cx - 220
        self.btn_mouse.rect.y = cy + 20
        self.btn_hand.rect.x = cx + 20
        self.btn_hand.rect.y = cy + 20
        self.btn_back_input.rect.x = cx - 100
        self.btn_back_input.rect.y = cy + 120

        self.btn_resume.rect.x = cx - 100
        self.btn_resume.rect.y = cy - 40
        self.btn_back_pause.rect.x = cx - 100
        self.btn_back_pause.rect.y = cy + 40

        self.btn_replay.rect.x = cx - 220
        self.btn_replay.rect.y = cy + 100
        self.btn_home.rect.x = cx + 20
        self.btn_home.rect.y = cy + 100
    def __init__(self, width: int, height: int):
        self.width = width
        self.height = height

        self.current_scene = "MENU"
        self.scene_stack: list[str] = []
        self.is_paused = False

        # Font config (pyglet handles font lookup by name)
        self.font_name = "Arial"
        self.font_name_body = "Arial"

        # Scale sizes based on window height (works for 1080p and others)
        scale = self.height / 1080  # 600 was your original baseline

        self.font_big = int(80 * scale)     # title
        self.font_med = int(40 * scale)     # buttons / headings
        self.font_small = int(25 * scale)   # small text

        cx = width // 2
        cy = height // 2

        # Menu
        self.btn_play = FrameButton(cx - 100, cy + 50, 200, 80, "PLAY", "GOTO_MODE", use_image="btn_play.png")

        # Mode select
        self.btn_classic = FrameButton(cx - 220, cy + 20, 200, 60, "CLASSIC", "MODE_CLASSIC")
        self.btn_survival = FrameButton(cx + 20, cy + 20, 200, 60, "SURVIVAL", "MODE_SURVIVAL")
        self.btn_back_mode = FrameButton(cx - 100, cy + 120, 200, 50, "BACK", "BACK")

        # Input select
        self.btn_mouse = FrameButton(cx - 220, cy + 20, 200, 60, "MOUSE", "INPUT_MOUSE")
        self.btn_hand = FrameButton(cx + 20, cy + 20, 200, 60, "CAMERA", "INPUT_HAND")
        self.btn_back_input = FrameButton(cx - 100, cy + 120, 200, 50, "BACK", "BACK")

        # Pause menu
        self.btn_resume = FrameButton(cx - 100, cy - 40, 200, 60, "RESUME", "RESUME")
        self.btn_back_pause = FrameButton(cx - 100, cy + 40, 200, 60, "BACK", "BACK")

        # Game over
        self.btn_replay = FrameButton(cx - 220, cy + 100, 200, 60, "REPLAY", "RESTART")
        self.btn_home = FrameButton(cx + 20, cy + 100, 200, 60, "HOME", "GOTO_MENU")

    def push_scene(self, scene: str) -> None:
        if self.current_scene not in self.scene_stack:
            self.scene_stack.append(self.current_scene)
        self.current_scene = scene

    def pop_scene(self) -> bool:
        if self.scene_stack:
            self.current_scene = self.scene_stack.pop()
            return True
        return False

    # -------------
    # Drawing
    # -------------

    def draw_menu(self) -> None:
        title = pyglet.text.Label(
            "Fruit Frenzy Saga",
            font_name=self.font_name,
            font_size=self.font_big,
            x=self.width // 2,
            y=_to_pyglet_y(100, self.height),
            anchor_x="center",
            anchor_y="baseline",
            color=(ORANGE[0], ORANGE[1], ORANGE[2], 255),
        )
        title.draw()

        sub = pyglet.text.Label(
            "Slice fruits with hand or mouse!",
            font_name=self.font_name,
            font_size=self.font_small,
            x=self.width // 2,
            y=_to_pyglet_y(180, self.height),
            anchor_x="center",
            anchor_y="baseline",
            color=(255, 255, 255, 255),
        )
        sub.draw()

        self.btn_play.draw(self.width, self.height, self.font_name_body, self.font_med)

    def draw_mode_select(self) -> None:
        title = pyglet.text.Label(
            "SELECT MODE",
            font_name=self.font_name,
            font_size=self.font_med,
            x=self.width // 2,
            y=_to_pyglet_y(100, self.height),
            anchor_x="center",
            anchor_y="baseline",
            color=(255, 255, 255, 255),
        )
        title.draw()

        self.btn_classic.draw(self.width, self.height, self.font_name_body, self.font_med)
        self.btn_survival.draw(self.width, self.height, self.font_name_body, self.font_med)
        self.btn_back_mode.draw(self.width, self.height, self.font_name_body, self.font_small)

    def draw_input_select(self) -> None:
        title = pyglet.text.Label(
            "SELECT CONTROL",
            font_name=self.font_name,
            font_size=self.font_med,
            x=self.width // 2,
            y=_to_pyglet_y(100, self.height),
            anchor_x="center",
            anchor_y="baseline",
            color=(255, 255, 255, 255),
        )
        title.draw()

        self.btn_mouse.draw(self.width, self.height, self.font_name, self.font_med)
        self.btn_hand.draw(self.width, self.height, self.font_name, self.font_med)
        self.btn_back_input.draw(self.width, self.height, self.font_name, self.font_small)

    def draw_pause(self) -> None:
        overlay = shapes.Rectangle(0, 0, self.width, self.height, color=BLACK)
        overlay.opacity = 200
        overlay.draw()

        title = pyglet.text.Label(
            "PAUSED",
            font_name=self.font_name,
            font_size=self.font_big,
            x=self.width // 2,
            y=_to_pyglet_y(150, self.height),
            anchor_x="center",
            anchor_y="baseline",
            color=(ORANGE[0], ORANGE[1], ORANGE[2], 255),
        )
        title.draw()

        self.btn_resume.draw(self.width, self.height, self.font_name, self.font_med)
        self.btn_back_pause.draw(self.width, self.height, self.font_name, self.font_med)

    def draw_game_over(self, score: int) -> None:
        overlay = shapes.Rectangle(0, 0, self.width, self.height, color=BLACK)
        overlay.opacity = 200
        overlay.draw()

        title = pyglet.text.Label(
            "GAME OVER",
            font_name=self.font_name,
            font_size=self.font_big,
            x=self.width // 2,
            y=_to_pyglet_y(150, self.height),
            anchor_x="center",
            anchor_y="baseline",
            color=(RED[0], RED[1], RED[2], 255),
        )
        title.draw()

        score_lbl = pyglet.text.Label(
            f"Score: {score}",
            font_name=self.font_name,
            font_size=self.font_med,
            x=self.width // 2,
            y=_to_pyglet_y(250, self.height),
            anchor_x="center",
            anchor_y="baseline",
            color=(255, 255, 255, 255),
        )
        score_lbl.draw()

        self.btn_replay.draw(self.width, self.height, self.font_name, self.font_med)
        self.btn_home.draw(self.width, self.height, self.font_name, self.font_med)

    # -------------
    # Input routing
    # -------------

    def handle_input(self, scene: str, mx: int, my: int, click: bool):
        if scene == "MENU":
            self.btn_play.check_hover(mx, my)
            return self.btn_play.check_click(mx, my, click)

        if scene == "MODE_SEL":
            self.btn_classic.check_hover(mx, my)
            self.btn_survival.check_hover(mx, my)
            self.btn_back_mode.check_hover(mx, my)

            a1 = self.btn_classic.check_click(mx, my, click)
            a2 = self.btn_survival.check_click(mx, my, click)
            a3 = self.btn_back_mode.check_click(mx, my, click)
            return a1 or a2 or a3

        if scene == "INPUT_SEL":
            self.btn_mouse.check_hover(mx, my)
            self.btn_hand.check_hover(mx, my)
            self.btn_back_input.check_hover(mx, my)

            a1 = self.btn_mouse.check_click(mx, my, click)
            a2 = self.btn_hand.check_click(mx, my, click)
            a3 = self.btn_back_input.check_click(mx, my, click)
            return a1 or a2 or a3

        if scene == "PAUSE":
            self.btn_resume.check_hover(mx, my)
            self.btn_back_pause.check_hover(mx, my)

            a1 = self.btn_resume.check_click(mx, my, click)
            a2 = self.btn_back_pause.check_click(mx, my, click)
            return a1 or a2

        if scene == "OVER":
            self.btn_replay.check_hover(mx, my)
            self.btn_home.check_hover(mx, my)

            a1 = self.btn_replay.check_click(mx, my, click)
            a2 = self.btn_home.check_click(mx, my, click)
            return a1 or a2

        return None