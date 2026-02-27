from __future__ import annotations
import math
import random
import time
from collections import deque
from pathlib import Path
from typing import Optional, Tuple, List

import pyglet
from pyglet import shapes

import physics  # keep your capsule-circle collision


# Basic Colors (RGB)
RED = (255, 50, 50)
GREEN = (50, 255, 50)
WHITE = (255, 255, 255)
ORANGE = (255, 165, 0)


# -------------------------
# Shared helpers / caches
# -------------------------

_IMAGE_CACHE: dict[str, pyglet.image.AbstractImage] = {}


def _load_image(path: str) -> pyglet.image.AbstractImage:
    """
    Cached image load. Raises if file not found/unreadable.
    """
    if path in _IMAGE_CACHE:
        return _IMAGE_CACHE[path]
    img = pyglet.image.load(path)
    _IMAGE_CACHE[path] = img
    return img


def _make_center_anchored(img: pyglet.image.AbstractImage) -> pyglet.image.AbstractImage:
    """
    Ensure the image is anchored at its center (useful for centering sprites).
    """
    img.anchor_x = img.width // 2
    img.anchor_y = img.height // 2
    return img


def _to_pyglet_xy(x: float, y_down: float, screen_h: int) -> Tuple[float, float]:
    """
    Convert pygame-style (y-down) to pyglet-style (y-up) for drawing.
    """
    return float(x), float(screen_h - y_down)


# -------------------------
# Blade
# -------------------------

class Blade:
    def __init__(self) -> None:
        # Stores (x, y_down, timestamp)
        self.points: deque[Tuple[float, float, float]] = deque(maxlen=20)
        self.color = (0, 255, 255)  # cyan
        self.min_width = 5
        self.max_width = 25

    def update(self, x: float, y: float) -> None:
        now = time.time()
        self.points.append((x, y, now))

        # Remove old points (older than ~0.15s)
        while self.points and (now - self.points[0][2] > 0.15):
            self.points.popleft()

    def draw(self, screen_h: int) -> None:
        if len(self.points) < 2:
            return

        pts = list(self.points)
        n = len(pts)

        # Draw connected lines with varying thickness
        for i in range(n - 1):
            x1, y1, _ = pts[i]
            x2, y2, _ = pts[i + 1]

            ratio = i / max(1, n - 1)
            width = int(self.min_width + (self.max_width - self.min_width) * ratio)

            # Convert coords to pyglet y-up
            p1 = _to_pyglet_xy(x1, y1, screen_h)
            p2 = _to_pyglet_xy(x2, y2, screen_h)

            # pyglet.shapes.Line has a width property
            line = shapes.Line(p1[0], p1[1], p2[0], p2[1], thickness=width, color=self.color)
            line.draw()

            # joint circle
            circ = shapes.Circle(p2[0], p2[1], radius=max(2, width // 2), color=self.color)
            circ.draw()

    def get_segments(self) -> List[Tuple[Tuple[float, float], Tuple[float, float]]]:
        """
        Returns list of segments in pygame coordinate space (y-down):
        [((x1,y1),(x2,y2)), ...]
        """
        segments: List[Tuple[Tuple[float, float], Tuple[float, float]]] = []
        pts = list(self.points)
        for i in range(len(pts) - 1):
            segments.append(((pts[i][0], pts[i][1]), (pts[i + 1][0], pts[i + 1][1])))
        return segments


# -------------------------
# Fruit
# -------------------------

class Fruit:
    def __init__(self, x: float, y: float, width: int, height: int, fruit_type: Optional[str] = None) -> None:
        types = ["apple", "banana", "coconut", "orange", "pineapple", "watermelon"]
        self.fruit_type = fruit_type or random.choice(types)

        self.screen_h = height

        # Physics (pygame-style y-down)
        self.pos_x = float(x)
        self.pos_y = float(y)
        self.gravity = 0.35  # tune feel (bigger = faster arc)
        target_peak = 0.75 * height

        base_vy = (2 * self.gravity * target_peak) ** 0.5
        # Random gravity between 0.3 and 0.5
        self.gravity = random.uniform(0.3, 0.5)

        # Target peak height: either 0.75H or 0.5H
        peak_ratio = random.choice([0.75, 0.5])
        target_peak = peak_ratio * height

        # Physics: peak ≈ v^2 / (2g)  => v = sqrt(2*g*peak)
        base_vy = math.sqrt(2 * self.gravity * target_peak)

        # Launch upward (negative y velocity)
        self.vel_y = -random.uniform(0.95, 1.10) * base_vy

        # Slight horizontal drift
        self.vel_x = random.uniform(-2.5, 2.5)  

        self.sprite: Optional[pyglet.sprite.Sprite] = None
        self.fallback_color = random.choice([RED, ORANGE, GREEN])
        self.radius = 70  # default fallback

        self._init_sprite()

    def _init_sprite(self) -> None:
        # Try small version first, else large scaled down
        base_dir = Path("P:/Coding/Fruit Frenzy Saga/assets/fruits")
        p_small = base_dir / f"{self.fruit_type}_small.png"
        p_large = base_dir / f"{self.fruit_type}.png"

        try:
            path = str(p_small if p_small.exists() else p_large)
            img = _make_center_anchored(_load_image(path))
            self.sprite = pyglet.sprite.Sprite(img)

            # Scale large images down if needed (match your 70x70 intent)
            if not p_small.exists():
                target_w, target_h = 70, 70
                self.sprite.scale_x = target_w / img.width
                self.sprite.scale_y = target_h / img.height

            # Compute radius from rendered sprite size
            w = self.sprite.width
            self.radius = int(w // 2)

        except Exception:
            # Fallback stays circle
            self.sprite = None
            self.radius = 35

    def update(self) -> None:
        self.vel_y += self.gravity
        self.pos_x += self.vel_x
        self.pos_y += self.vel_y

    def draw(self) -> None:
        if self.sprite is not None:
            self.sprite.x, self.sprite.y = _to_pyglet_xy(self.pos_x, self.pos_y, self.screen_h)
            self.sprite.draw()
        else:
            x, y = _to_pyglet_xy(self.pos_x, self.pos_y, self.screen_h)
            shapes.Circle(x, y, self.radius, color=self.fallback_color).draw()

    def rect_top(self) -> float:
        """
        pygame-style top (y-down): center_y - half_h.
        For offscreen check you used rect.top > screen_h.
        """
        half_h = self.radius
        return self.pos_y - half_h

    def check_slice(self, segments: List[Tuple[Tuple[float, float], Tuple[float, float]]]) -> bool:
        center = (self.pos_x, self.pos_y)
        for p1, p2 in segments:
            if physics.check_capsule_circle_collision(p1, p2, 15, center, self.radius):
                return True
        return False


# -------------------------
# SlicedFruit
# -------------------------

class SlicedFruit:
    def __init__(self, x: float, y: float, fruit_type: str, half_id: int, screen_h: int = 600) -> None:
        self.screen_h = screen_h

        self.pos_x = float(x)
        self.pos_y = float(y)

        self.gravity = 0.12
        self.vel_y = random.uniform(-3, -1)

        if half_id == 1:
            self.vel_x = random.uniform(-4, -1)
            self.angle_speed = 2
        else:
            self.vel_x = random.uniform(1, 4)
            self.angle_speed = -2

        self.angle = 0.0
        self.alive = True

        self.sprite: Optional[pyglet.sprite.Sprite] = None
        self._init_sprite(fruit_type, half_id)

    def _init_sprite(self, fruit_type: str, half_id: int) -> None:
        base = Path("P:/Coding/Fruit Frenzy Saga/assets/fruits") / f"{fruit_type}_half_{half_id}"
        p_small = base.with_name(base.name + "_small.png")
        p_large = base.with_suffix(".png")

        try:
            chosen = p_small if p_small.exists() else p_large
            img = _make_center_anchored(_load_image(str(chosen)))
            self.sprite = pyglet.sprite.Sprite(img)

            if not p_small.exists():
                # match your (35,70) intent
                target_w, target_h = 35, 70
                self.sprite.scale_x = target_w / img.width
                self.sprite.scale_y = target_h / img.height

        except Exception as e:
            print(f"SlicedFruit load error for {fruit_type} half {half_id}: {e}")
            self.sprite = None

    def update(self) -> None:
        self.vel_y += self.gravity
        self.pos_x += self.vel_x
        self.pos_y += self.vel_y

        self.angle += self.angle_speed

        # Cleanup (keep your same "top > 800" spirit)
        if (self.pos_y - 40) > 800:
            self.alive = False

    def draw(self) -> None:
        if self.sprite is None:
            # simple fallback arc-like circle
            x, y = _to_pyglet_xy(self.pos_x, self.pos_y, self.screen_h)
            shapes.Circle(x, y, 18, color=GREEN).draw()
            return

        self.sprite.x, self.sprite.y = _to_pyglet_xy(self.pos_x, self.pos_y, self.screen_h)
        # pyglet rotation is degrees; positive rotates clockwise visually in typical screen coords
        self.sprite.rotation = self.angle
        self.sprite.draw()


# -------------------------
# Bomb
# -------------------------

class Bomb(Fruit):
    def __init__(self, x: float, y: float, width: int, height: int) -> None:
        super().__init__(x, y, width, height, "bomb")

        base_dir = Path("P:/Coding/Fruit Frenzy Saga/assets/fruits")
        p_small = base_dir / "bomb_small.png"
        p_large = base_dir / "bomb.png"

        try:
            path = str(p_small if p_small.exists() else p_large)
            img = _make_center_anchored(_load_image(path))
            self.sprite = pyglet.sprite.Sprite(img)

            if not p_small.exists():
                target = 80
                self.sprite.scale_x = target / img.width
                self.sprite.scale_y = target / img.height

            self.radius = int(self.sprite.width // 2)

        except Exception as e:
            print(f"Bomb load error: {e}")
            self.sprite = None
            self.radius = 80

    def draw(self) -> None:
        if self.sprite is not None:
            self.sprite.x, self.sprite.y = _to_pyglet_xy(self.pos_x, self.pos_y, self.screen_h)
            self.sprite.draw()
        else:
            x, y = _to_pyglet_xy(self.pos_x, self.pos_y, self.screen_h)
            shapes.Circle(x, y, 40, color=(50, 50, 50)).draw()
            shapes.Circle(x, y, 10, color=RED).draw()


# -------------------------
# Explosion
# -------------------------

class Explosion:
    def __init__(self, x: float, y: float, screen_h: int = 600) -> None:
        self.screen_h = screen_h
        self.pos_x = float(x)
        self.pos_y = float(y)

        self.timer = 30  # frames
        self.alive = True

        self.sprite: Optional[pyglet.sprite.Sprite] = None
        self._init_sprite()

    def _init_sprite(self) -> None:
        base_dir = Path("P:/Coding/Fruit Frenzy Saga/assets/vfx")
        p_small = base_dir / "explosion_small.png"
        p_large = base_dir / "explosion.png"

        try:
            path = str(p_small if p_small.exists() else p_large)
            img = _make_center_anchored(_load_image(path))
            self.sprite = pyglet.sprite.Sprite(img)

            # big boom like your scale to (150,150)
            target = 150
            self.sprite.scale_x = target / img.width
            self.sprite.scale_y = target / img.height

        except Exception:
            self.sprite = None

    def update(self) -> None:
        self.timer -= 1
        if self.timer <= 0:
            self.alive = False

        # Fade
        alpha = max(0, int((self.timer / 30) * 255))
        if self.sprite is not None:
            self.sprite.opacity = alpha

    def draw(self) -> None:
        if self.sprite is not None:
            self.sprite.x, self.sprite.y = _to_pyglet_xy(self.pos_x, self.pos_y, self.screen_h)
            self.sprite.draw()
        else:
            x, y = _to_pyglet_xy(self.pos_x, self.pos_y, self.screen_h)
            shapes.Rectangle(x - 50, y - 50, 100, 100, color=RED).draw()


# -------------------------
# SplashEffect
# -------------------------

class SplashEffect:
    FRUIT_SPLASH_MAP = {
        "apple": "red",
        "watermelon": "red",
        "banana": "yellow",
        "pineapple": "yellow",
        "orange": "orange",
        "coconut": "transparent",
    }

    def __init__(self, x: float, y: float, fruit_type: str, velocity: float = 0.0, screen_h: int = 600) -> None:
        self.screen_h = screen_h
        self.pos_x = float(x)
        self.pos_y = float(y)

        splash_color = self.FRUIT_SPLASH_MAP.get(fruit_type, "transparent")

        if velocity > 400:
            size_variant = ""
            target = (180, 180)
        else:
            size_variant = "_small"
            target = (120, 120)

        self.lifetime = 20
        self.age = 0
        self.alive = True

        self.sprite: Optional[pyglet.sprite.Sprite] = None
        self._init_sprite(splash_color, size_variant, target)

        # slight random rotation
        if self.sprite is not None:
            self.sprite.rotation = random.randint(-15, 15)

    def _init_sprite(self, splash_color: str, size_variant: str, target: Tuple[int, int]) -> None:
        base_dir = Path("P:/Coding/Fruit Frenzy Saga/assets/vfx")
        p = base_dir / f"splash_{splash_color}{size_variant}.png"

        # fallback to small if large missing
        if not p.exists():
            p = base_dir / f"splash_{splash_color}_small.png"
            target = (120, 120)

        try:
            img = _make_center_anchored(_load_image(str(p)))
            self.sprite = pyglet.sprite.Sprite(img)
            self.sprite.scale_x = target[0] / img.width
            self.sprite.scale_y = target[1] / img.height
        except Exception:
            self.sprite = None
            self._fallback_color = {
                "red": (255, 50, 50),
                "yellow": (255, 255, 50),
                "orange": (255, 165, 0),
            }.get(splash_color, (200, 200, 200))

    def update(self) -> None:
        self.age += 1
        if self.age >= self.lifetime:
            self.alive = False

        alpha = max(0, int(255 * (1 - self.age / self.lifetime)))
        if self.sprite is not None:
            self.sprite.opacity = alpha

    def draw(self) -> None:
        x, y = _to_pyglet_xy(self.pos_x, self.pos_y, self.screen_h)
        if self.sprite is not None:
            self.sprite.x = x
            self.sprite.y = y
            self.sprite.draw()
        else:
            shapes.Circle(x, y, 50, color=self._fallback_color).draw()