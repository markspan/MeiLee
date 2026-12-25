"""Window, fixed-timestep loop and the scenes: title, play, ending."""

from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path

import pygame

from .audio import Audio
from .config import Config
from .icon import dress_window
from .level import Marker, Room, realm
from .music import track_for
from .raster import opaque
from .render import SCREEN_H, SCREEN_W, Renderer
from .world import Controls, Game, Phase


@dataclass(slots=True)
class KeyMap:
    """Configured key names resolved to pygame key codes."""

    left: frozenset[int]
    right: frozenset[int]
    up: frozenset[int]
    down: frozenset[int]
    fire: frozenset[int]
    pause: frozenset[int]
    quit: frozenset[int]
    map: frozenset[int]
    music: frozenset[int]

    @classmethod
    def from_config(cls, cfg: Config) -> KeyMap:
        c = cfg.controls
        actions = ("left", "right", "up", "down", "fire", "pause", "quit", "map", "music")
        return cls(*(frozenset(pygame.key.key_code(n) for n in getattr(c, a)) for a in actions))

    def controls(self, pressed: pygame.key.ScancodeWrapper) -> Controls:
        def held(keys: frozenset[int]) -> bool:
            return any(pressed[k] for k in keys)
        return Controls(held(self.left), held(self.right), held(self.up), held(self.down), held(self.fire))


def fit_scale(picture: tuple[int, int]) -> float:
    """The largest window scale that fits the desktop: whole steps when enlarging, any size when shrinking."""
    try:
        desktop = pygame.display.get_desktop_sizes()[0]
    except (pygame.error, IndexError):
        desktop = (1920, 1080)
    fit = min(desktop[0] * 0.94 / picture[0], desktop[1] * 0.88 / picture[1])
    return float(math.floor(fit)) if fit >= 1 else fit


class App:
    """Owns the window and runs the scenes."""

    def __init__(self, cfg: Config, rooms: dict[str, Room], screenshots: Path | None = None) -> None:
        self.cfg, self.rooms = cfg, rooms
        pygame.init()
        sc = cfg.screen
        d = sc.detail
        self.picture = ((SCREEN_W + 2 * sc.border) * d, (SCREEN_H + 2 * sc.border) * d)
        self.scale = sc.scale or fit_scale(self.picture)
        dress_window()
        self.window = pygame.display.set_mode((round(self.picture[0] * self.scale),
                                               round(self.picture[1] * self.scale)))
        pygame.display.set_caption(sc.window_title)
        self.canvas = opaque(self.picture)
        self.frame = self.canvas.subsurface((sc.border * d, sc.border * d, SCREEN_W * d, SCREEN_H * d))
        self.keys = KeyMap.from_config(cfg)
        self.renderer = Renderer(d, sc.playfield_top, cfg.backdrop, cfg.ending)
        a = cfg.audio
        self.audio = Audio(a.enabled, a.volume, a.sample_rate, a.music, a.music_volume, a.music_fade)
        self.screenshots = screenshots
        self.clock = pygame.time.Clock()
        self.high_score = 0
        self.asking = False                      # whether to leave, after the quit key

    def run(self) -> None:
        while self._title():
            game = self._play()
            if game is not None and game.state.phase is Phase.VICTORY:
                self._victory(game)
        pygame.quit()

    # ------------------------------------------------------------- scenes
    def _events(self) -> list[pygame.event.Event]:
        events = pygame.event.get()
        for event in events:
            if event.type == pygame.QUIT:
                raise SystemExit
            if event.type == pygame.KEYDOWN and event.key == pygame.K_F12:
                self._screenshot()
        return events

    def _leaves(self, key: int) -> bool:
        """A key about leaving: the quit key asks first; then Y leaves, and N or the quit key again stays."""
        leaves = self.asking and key == pygame.K_y
        if not self.asking:
            self.asking = key in self.keys.quit
        elif leaves or key == pygame.K_n or key in self.keys.quit:
            self.asking = False
        return leaves

    def _title(self) -> bool:
        """Show the title until fire (True) or quit (False)."""
        self.audio.play("title")
        time = 0.0
        while True:
            for event in self._events():
                if event.type == pygame.KEYDOWN:
                    if self.asking or event.key in self.keys.quit:
                        if self._leaves(event.key):
                            return False
                    elif event.key in self.keys.fire or event.key == pygame.K_RETURN:
                        return True
            self.renderer.draw_title(self.frame, time, self.high_score)
            if self.asking:
                self.renderer.draw_question(self.frame, "LEAVE THE GAME?")
            self.renderer.warm(0.014)            # spread sprite rendering over the title's frames
            self._present()
            time += 1 / self.cfg.timing.logic_hz

    def _play(self) -> Game | None:
        game = Game(self.cfg, self.rooms)
        step = 1.0 / self.cfg.timing.logic_hz
        backlog, paused = 0.0, False
        # Fire is held to leave the title; make the game wait for a fresh press.
        game.state.player.fire_held = True
        while True:
            for event in self._events():
                if event.type == pygame.KEYDOWN:
                    if self.asking or event.key in self.keys.quit:
                        if self._leaves(event.key):
                            self.audio.music(None)
                            return None
                    elif event.key in self.keys.pause:
                        paused = not paused
                    elif event.key in self.keys.music:
                        self.audio.toggle_music()
            backlog += min(self.clock.tick(self.cfg.timing.logic_hz) / 1000, self.cfg.timing.max_frame_time)
            while backlog >= step:
                backlog -= step
                if not (paused or self.asking):
                    game.update(self.keys.controls(pygame.key.get_pressed()), step)
                    for name in game.state.events:
                        self.audio.play(name)
            self.high_score = max(self.high_score, game.state.score)
            self.renderer.warm(0.003)            # any sprites the title did not get to
            show_map = any(pygame.key.get_pressed()[k] for k in self.keys.map)
            self.renderer.draw_game(self.frame, game, paused, show_map)
            if self.asking:
                self.renderer.draw_question(self.frame, "BACK TO THE TITLE?", "THIS GAME WILL BE LOST")
            self._present(tick=False)
            s = game.state
            room = self.rooms[s.room]
            boss = any(marker is Marker.WARDEN for key in realm(self.rooms, s.room)   # the Warden roams the summit
                       for marker, _, _ in self.rooms[key].markers)
            self.audio.music(None if s.phase in (Phase.GAME_OVER, Phase.VICTORY) else track_for(room.theme, boss))
            if s.phase is Phase.GAME_OVER and s.phase_timer >= self.cfg.game.game_over_time:
                return game
            if s.phase is Phase.VICTORY:
                return game

    def _victory(self, game: Game) -> None:
        """The ending: the seal made whole, then the village. Fire skips ahead, and at the end goes to the title."""
        cues, step = self.renderer.ending.cues, 1 / self.cfg.timing.logic_hz
        self.audio.prepare("homecoming", "victory")
        self.audio.music("homecoming")
        time, backlog = 0.0, 0.0
        self.clock.tick()
        while True:
            for event in self._events():
                if event.type != pygame.KEYDOWN or time < 1:
                    continue
                if event.key in self.keys.music:
                    self.audio.toggle_music()
                fire = event.key in self.keys.fire or event.key == pygame.K_RETURN
                ahead = cues.next_stop(time)
                if event.key in self.keys.quit or (fire and ahead is None):
                    self.audio.music(None)
                    return
                if fire and ahead is not None:
                    time = ahead - step                      # just before it, so that its sounds are heard
            backlog += min(self.clock.tick(self.cfg.timing.logic_hz) / 1000, self.cfg.timing.max_frame_time)
            later = time + math.floor(backlog / step) * step
            backlog %= step
            for name in cues.sounds(time, later):
                self.audio.play(name)
            time = later
            if time >= cues.whole:
                self.audio.music("victory", at_once=True)
            self.renderer.ending.warm(0.004)
            self.renderer.draw_victory(self.frame, game, time)
            self._present(tick=False)

    # ------------------------------------------------------------ output
    def _present(self, tick: bool = True) -> None:
        if self.scale == 1:
            self.window.blit(self.canvas, (0, 0))
        elif self.scale > 1 and float(self.scale).is_integer():
            self.window.blit(pygame.transform.scale_by(self.canvas, self.scale), (0, 0))
        else:
            self.window.blit(pygame.transform.smoothscale(self.canvas, self.window.get_size()), (0, 0))
        pygame.display.flip()
        if tick:
            self.clock.tick(self.cfg.timing.logic_hz)

    def _screenshot(self) -> None:
        if self.screenshots is None:
            return
        self.screenshots.mkdir(parents=True, exist_ok=True)
        n = len(list(self.screenshots.glob("shot*.png")))
        pygame.image.save(self.frame, str(self.screenshots / f"shot{n:03d}.png"))
