from __future__ import annotations

import sys
import time
import random
from dataclasses import dataclass
from typing import Optional, Protocol, Tuple, List

import pyglet
from pyglet.window import key, mouse
import numpy as np
import cv2


# Your modules (must be ported away from pygame internally)
from audio_manager import AudioManager
from input_manager import MouseInput, HandInput
from ui_manager import SceneManager
from game_engine import ClassicMode, SurvivalMode
from game_objects import Blade, Fruit, Bomb, SlicedFruit, Explosion, SplashEffect


WIDTH, HEIGHT = 1200, 675
FPS = 30
MIN_CUT_VELOCITY = 150

WHITE = (255, 255, 255, 255)


class HasFrame(Protocol):
    def get_frame(self) -> Optional[np.ndarray]: ...


def cv2_frame_to_pyglet_image(frame_bgr, w, h):
    frame_rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
    frame_rgb = cv2.resize(frame_rgb, (w, h), interpolation=cv2.INTER_LINEAR)

    # Pyglet expects image origin bottom-left, OpenCV is top-left
    frame_rgb = cv2.flip(frame_rgb, 0)

    return pyglet.image.ImageData(
        w, h,
        "RGB",
        frame_rgb.tobytes(),
        pitch=w * 3
    )


@dataclass
class Shake:
    timer: int = 0
    dx: int = 0
    dy: int = 0

    def update(self) -> Tuple[int, int]:
        self.dx = 0
        self.dy = 0
        if self.timer > 0:
            self.timer -= 1
            self.dx = random.randint(-5, 5)
            self.dy = random.randint(-5, 5)
        return self.dx, self.dy


class FruitNinjaWindow(pyglet.window.Window):
    def __init__(self) -> None:
        super().__init__(width=WIDTH, height=HEIGHT, caption="Fruit Frenzy Saga", vsync=True)

        # Systems
        self.audio = AudioManager()
        self.ui = SceneManager(WIDTH, HEIGHT)

        # Background
        self.bg_image = self._load_background("P:/Coding/Fruit Frenzy Saga/assets/background/game.jpg")
        self.bg_sprite = pyglet.sprite.Sprite(self.bg_image) if self.bg_image else None
        if self.bg_sprite:
            self.bg_sprite.scale_x = WIDTH / self.bg_sprite.width
            self.bg_sprite.scale_y = HEIGHT / self.bg_sprite.height

        # Dark overlay (like your pygame darken)
        self.dark_overlay = pyglet.shapes.Rectangle(0, 0, WIDTH, HEIGHT, color=(0, 0, 0))
        self.dark_overlay.opacity = 80

        # Game state
        self.input_provider: Optional[object] = None
        self.game_mode: Optional[object] = None
        self.blade = Blade()

        # Entities (these must be ported off pygame)
        self.all_entities: list[object] = []
        self.fruits: list[object] = []

        # Input state
        self.mx = 0
        self.my = 0
        self.click = False
        self.keys = key.KeyStateHandler()
        self.push_handlers(self.keys)

        # VFX
        self.shake = Shake()

        # Camera background cache
        self.camera_sprite: Optional[pyglet.sprite.Sprite] = None
        self.camera_tex: Optional[pyglet.image.Texture] = None

        # FPS / timing
        pyglet.clock.schedule_interval(self.update, 1 / FPS)

        # Start music
        self.audio.play_music("menu")

    # ----------------------------
    # Loading helpers
    # ----------------------------

    def _load_background(self, path: str) -> Optional[pyglet.image.AbstractImage]:
        try:
            return pyglet.image.load(path)
        except Exception as e:
            print(f"Background load error: {e}")
            return None

    # ----------------------------
    # Window events
    # ----------------------------

    def on_mouse_motion(self, x: int, y: int, dx: int, dy: int) -> None:
        self.mx, self.my = x, y

    def on_mouse_press(self, x: int, y: int, button: int, modifiers: int) -> None:
        if button == mouse.LEFT:
            self.click = True

    def on_key_press(self, symbol: int, modifiers: int) -> None:
        if symbol == key.ESCAPE and self.ui.current_scene == "GAME":
            self.ui.is_paused = not self.ui.is_paused

    def on_close(self) -> None:
        try:
            if self.input_provider and hasattr(self.input_provider, "cleanup"):
                self.input_provider.cleanup()
        finally:
            super().on_close()

    # ----------------------------
    # Core update loop
    # ----------------------------

    def update(self, dt: float) -> None:
        shake_x, shake_y = self.shake.update()
        scene = self.ui.current_scene

        if scene == "MENU":
            action = self.ui.handle_input("MENU", self.mx, self.my, self.click)
            if action == "GOTO_MODE":
                self.ui.push_scene("MODE_SEL")
                self.audio.play_sfx("start")

        elif scene == "MODE_SEL":
            action = self.ui.handle_input("MODE_SEL", self.mx, self.my, self.click)

            if action == "MODE_CLASSIC":
                self.game_mode = ClassicMode()
                self.ui.push_scene("INPUT_SEL")
                self.audio.play_sfx("start")

            elif action == "MODE_SURVIVAL":
                self.game_mode = SurvivalMode()
                self.ui.push_scene("INPUT_SEL")
                self.audio.play_sfx("start")

            elif action == "BACK":
                self.ui.pop_scene()
                self.audio.play_sfx("start")

        elif scene == "INPUT_SEL":
            action = self.ui.handle_input("INPUT_SEL", self.mx, self.my, self.click)

            if action == "INPUT_MOUSE":
                self._start_game(MouseInput(WIDTH, HEIGHT))

            elif action == "INPUT_HAND":
                self._start_game(HandInput(WIDTH, HEIGHT))

            elif action == "BACK":
                self.ui.pop_scene()
                self.audio.play_sfx("start")

        if self.ui.current_scene == "GAME":
            self._update_gameplay()
            
        else:
            # normal background for MENU/MODE_SEL/INPUT_SEL/OVER
            pass
        # one-tap click
        self.click = False

    def _start_game(self, provider: object) -> None:
        self.input_provider = provider
        self.ui.push_scene("GAME")
        self.audio.play_music("game_slow")

        self.all_entities.clear()
        self.fruits.clear()
        self.blade = Blade()

    def _restart_game(self) -> None:
        self.ui.current_scene = "GAME"
        self.audio.play_music("game_slow")

        if isinstance(self.game_mode, ClassicMode):
            self.game_mode = ClassicMode()
        else:
            self.game_mode = SurvivalMode()

        self.all_entities.clear()
        self.fruits.clear()
        self.blade = Blade()

    def _cleanup_input(self) -> None:
        if self.input_provider and hasattr(self.input_provider, "cleanup"):
            self.input_provider.cleanup()
        self.input_provider = None

    def _update_camera_background(self) -> None:
        if self.input_provider and hasattr(self.input_provider, "get_frame"):
            frame = self.input_provider.get_frame()
            if frame is None:
                return
            img = cv2_frame_to_pyglet_image(frame, 1920, 1080)
            tex = img.get_texture()
            self.camera_tex = tex
            self.camera_sprite = pyglet.sprite.Sprite(tex)
            self.camera_sprite.scale_x = WIDTH / self.camera_sprite.width
            self.camera_sprite.scale_y = HEIGHT / self.camera_sprite.height

    def _update_gameplay(self) -> None:
        # paused
        if self.ui.is_paused:
            action = self.ui.handle_input("PAUSE", self.mx, self.my, self.click)
            if action == "RESUME":
                self.ui.is_paused = False
                self.audio.play_sfx("start")
            elif action == "BACK":
                self.ui.is_paused = False
                self._cleanup_input()
                self.ui.pop_scene()
                self.audio.play_music("menu")
            return

        # update camera if available
        self._update_camera_background()

        # input
        ix, iy, velocity, input_paused = self.input_provider.get_input()

        if not input_paused:
            if ix is not None:
                self.blade.update(ix, iy)

            # spawn
            if random.randint(1, 40) == 1:
                spawn_x = random.randint(100, WIDTH - 100)
                spawn_y = HEIGHT + 20

                if random.randint(1, 5) == 1:
                    b = Bomb(spawn_x, spawn_y, WIDTH, HEIGHT)
                    self.all_entities.append(b)
                    self.fruits.append(b)
                else:
                    f = Fruit(spawn_x, spawn_y, WIDTH, HEIGHT)
                    self.all_entities.append(f)
                    self.fruits.append(f)

            # update entities
            for e in list(self.all_entities):
                e.update()

            # collisions
            segments = self.blade.get_segments()
            if velocity > MIN_CUT_VELOCITY and segments:
                hit_count = 0

                for entity in list(self.fruits):
                    if entity.check_slice(segments):
                        hit_count += 1

                        if isinstance(entity, Bomb):
                            self.audio.play_sfx("bomb")
                            self.all_entities.append(Explosion(entity.pos_x, entity.pos_y))
                            self._remove_entity(entity)
                            self.game_mode.on_bomb()
                            self.shake.timer = 20
                        else:
                            self.audio.play_sfx("splat")
                            _pts = self.game_mode.on_slice(entity)

                            self.all_entities.append(
                                SplashEffect(entity.pos_x, entity.pos_y, entity.fruit_type, velocity)
                            )
                            self.all_entities.append(SlicedFruit(entity.pos_x, entity.pos_y, entity.fruit_type, 1))
                            self.all_entities.append(SlicedFruit(entity.pos_x, entity.pos_y, entity.fruit_type, 2))
                            self._remove_entity(entity)

                if hit_count > 1:
                    self.audio.play_sfx("combo")

            # dropped fruits
            for entity in list(self.fruits):
                if entity.rect_top() > HEIGHT:  # implement this in your ported objects
                    if not isinstance(entity, Bomb):
                        self.game_mode.on_miss()
                    self._remove_entity(entity)

            if self.game_mode.game_over:
                self.ui.current_scene = "OVER"
                self.audio.play_sfx("over")
                self.audio.stop_music()

    def _remove_entity(self, entity: object) -> None:
        if entity in self.all_entities:
            self.all_entities.remove(entity)
        if entity in self.fruits:
            self.fruits.remove(entity)
        if hasattr(entity, "destroy"):
            entity.destroy()

    # ----------------------------
    # Draw
    # ----------------------------

    def on_draw(self) -> None:
        self.clear()
        frame = None
        if self.input_provider is not None and hasattr(self.input_provider, "get_frame"):
            frame = self.input_provider.get_frame()
        
        if frame is not None:
            img = cv2_frame_to_pyglet_image(frame, self.width, self.height)
            img.blit(0, 0)
    
        # background: camera if present, else static background
        shake_x, shake_y = self.shake.dx, self.shake.dy

        if self.camera_sprite is not None:
            self.camera_sprite.x = 0
            self.camera_sprite.y = 0
            self.camera_sprite.draw()
            self.dark_overlay.draw()
        elif self.bg_sprite is not None:
            self.bg_sprite.x = shake_x
            self.bg_sprite.y = shake_y
            self.bg_sprite.draw()
            self.dark_overlay.draw()
        else:
            # fallback solid bg
            bg = pyglet.shapes.Rectangle(0, 0, WIDTH, HEIGHT, color=(50, 50, 50))
            bg.draw()

        scene = self.ui.current_scene

        if scene in {"MENU", "MODE_SEL", "INPUT_SEL"}:
            # UI draws must be rewritten to pyglet drawing calls
            if scene == "MENU":
                self.ui.draw_menu()
            elif scene == "MODE_SEL":
                self.ui.draw_mode_select()
            else:
                self.ui.draw_input_select()
            return

        if scene == "GAME":
            # draw entities + blade
            for e in self.all_entities:
                e.draw()  # implement draw() using pyglet in your port
            self.blade.draw(self.height)  # implement draw() using pyglet

            if self.game_mode:
                pyglet.text.Label(
                    self.game_mode.get_status(),
                    x=20, y=HEIGHT - 30,
                    color=WHITE,
                    font_size=12,
                ).draw()

            if self.ui.is_paused:
                self.ui.draw_pause()
            else:
                pyglet.text.Label(
                    "ESC to Pause",
                    x=WIDTH - 140, y=HEIGHT - 30,
                    color=(150, 150, 150, 255),
                    font_size=12,
                ).draw()

        elif scene == "OVER":
            for e in self.all_entities:
                e.draw()
            if self.game_mode:
                self.ui.draw_game_over(self.game_mode.score)


def main() -> None:
    window = FruitNinjaWindow()
    pyglet.app.run()
    sys.exit(0)


if __name__ == "__main__":
    main()