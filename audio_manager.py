from __future__ import annotations

import random
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

import pyglet


@dataclass
class AudioManager:
    asset_dir: str = "P:/Coding/Fruit Frenzy Saga/assets/audio"

    _base: Path = field(init=False)
    _music_player: pyglet.media.Player = field(init=False)
    _active_sfx_players: list[pyglet.media.Player] = field(init=False, default_factory=list)

    # Music paths (streamed)
    menu_music: Optional[Path] = field(init=False, default=None)
    game_loop_slow: Optional[Path] = field(init=False, default=None)
    game_loop_fast: Optional[Path] = field(init=False, default=None)

    # SFX sources (loaded in memory)
    game_start: Optional[pyglet.media.Source] = field(init=False, default=None)
    game_over: Optional[pyglet.media.Source] = field(init=False, default=None)
    bomb: Optional[pyglet.media.Source] = field(init=False, default=None)
    splat: list[pyglet.media.Source] = field(init=False, default_factory=list)
    combo: list[pyglet.media.Source] = field(init=False, default_factory=list)

    def __post_init__(self) -> None:
        self._base = (Path(__file__).resolve().parent / "assets" / "audio")
        self._music_player = pyglet.media.Player()
        self._music_player.loop = True
        self.load_assets()

        # Periodically clean finished SFX players so the list doesn't grow
        pyglet.clock.schedule_interval(self._cleanup_sfx_players, 0.5)

    def load_assets(self) -> None:
        if not self._base.exists():
            print(f"Warning: Audio dir {self._base} not found.")
            return

        for path in self._base.rglob("*"):
            if not path.is_file():
                continue

            name = path.name.lower()

            try:
                # Music (paths)
                if "music menu" in name:
                    self.menu_music = path
                elif "game sound slow" in name:
                    self.game_loop_slow = path
                elif "game sound fast" in name:
                    self.game_loop_fast = path

                # SFX (sources)
                elif "game start" in name:
                    self.game_start = pyglet.media.load(str(path), streaming=False)
                elif "game over" in name:
                    self.game_over = pyglet.media.load(str(path), streaming=False)
                elif "bomb" in name:
                    self.bomb = pyglet.media.load(str(path), streaming=False)
                elif "splat" in name:
                    self.splat.append(pyglet.media.load(str(path), streaming=False))
                elif "combo" in name:
                    self.combo.append(pyglet.media.load(str(path), streaming=False))

            except Exception as e:
                print(f"Failed to load audio {path.name}: {e}")

    def play_music(self, bg_type: str = "menu", *, volume: float = 0.5) -> None:
        path: Optional[Path] = None
        if bg_type == "menu":
            path = self.menu_music
        elif bg_type == "game_slow":
            path = self.game_loop_slow
        elif bg_type == "game_fast":
            path = self.game_loop_fast

        if not path or not path.exists():
            return

        try:
            self.stop_music()
            self._music_player.volume = float(volume)

            src = pyglet.media.load(str(path), streaming=True)
            self._music_player.queue(src)
            self._music_player.play()
        except Exception as e:
            print(f"Music Error: {e}")

    def stop_music(self) -> None:
        try:
            self._music_player.pause()
            # Clear queue
            self._music_player.next_source()
        except Exception:
            pass

    def play_sfx(self, sound_type: str) -> None:
        try:
            src: Optional[pyglet.media.Source] = None
            vol: float = 1.0

            if sound_type == "splat" and self.splat:
                src = random.choice(self.splat)
                vol = 0.6
            elif sound_type == "combo" and self.combo:
                src = random.choice(self.combo)
                vol = 1.0
            elif sound_type == "bomb":
                src = self.bomb
                vol = 1.0
            elif sound_type == "start":
                src = self.game_start
                vol = 1.0
            elif sound_type == "over":
                src = self.game_over
                vol = 1.0

            if not src:
                return

            player = pyglet.media.Player()
            player.volume = float(vol)
            player.queue(src)
            player.play()

            # Keep it alive until it's finished
            self._active_sfx_players.append(player)

        except Exception:
            # keep silent like your original
            pass

    def _cleanup_sfx_players(self, dt: float) -> None:
        # Keep only players that are still playing
        alive: list[pyglet.media.Player] = []
        for p in self._active_sfx_players:
            # player.playing is True while playing; also keep paused just in case
            if getattr(p, "playing", False):
                alive.append(p)
            else:
                try:
                    p.delete()
                except Exception:
                    pass
        self._active_sfx_players = alive

    def shutdown(self) -> None:
        """Call this when quitting the app."""
        try:
            self.stop_music()
        except Exception:
            pass

        try:
            for p in self._active_sfx_players:
                try:
                    p.delete()
                except Exception:
                    pass
            self._active_sfx_players.clear()
        except Exception:
            pass