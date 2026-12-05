"""Window, fixed-timestep loop and the two scenes (title and play)."""

from __future__ import annotations

import dataclasses
from dataclasses import dataclass
from pathlib import Path

import pygame

from . import render
from .animation import frame_for
from .assets import Cell, GameAssets, Room
from .config import Config
from .render import SCREEN_H, SCREEN_W, Pose, centred_text, draw_figure, draw_text, pose_surface
from .sprites import ActorKind
from .terrain import build_all
from .world import Action, Body, Controls, EnemyKind, Game, Phase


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

    @classmethod
    def from_config(cls, cfg: Config) -> KeyMap:
        c = cfg.controls
        actions = ("left", "right", "up", "down", "fire", "pause", "quit")
        return cls(*(frozenset(pygame.key.key_code(n) for n in getattr(c, a)) for a in actions))

    def controls(self, pressed: pygame.key.ScancodeWrapper) -> Controls:
        held = lambda keys: any(pressed[k] for k in keys)  # noqa: E731
        return Controls(held(self.left), held(self.right), held(self.up), held(self.down), held(self.fire))


def apply_changes(room: Room, changed: dict[tuple[int, int], int]) -> Room:
    """A copy of ``room`` with cells changed during play (collected lanterns)."""
    if not changed:
        return room
    rows = tuple(
        tuple(Cell(changed[(c, r)], cell.second_colour) if (c, r) in changed else cell
              for c, cell in enumerate(row))
        for r, row in enumerate(room.cells))
    return dataclasses.replace(room, cells=rows)


class App:
    """Owns the window and runs the title and play scenes."""

    def __init__(self, cfg: Config, assets: GameAssets, screenshots: Path | None = None):
        self.cfg, self.assets = cfg, assets
        pygame.init()
        sc = cfg.screen
        size = ((SCREEN_W + 2 * sc.border) * sc.scale, (SCREEN_H + 2 * sc.border) * sc.scale)
        self.window = pygame.display.set_mode(size)
        pygame.display.set_caption(sc.window_title)
        self.frame = pygame.Surface((SCREEN_W, SCREEN_H))
        self.keys = KeyMap.from_config(cfg)
        self.terrain = build_all(assets, cfg.terrain)
        colours = render.background_colours(cfg)
        self.room_images = [render.render_room(r, assets.charset(r), colours) for r in assets.rooms]
        self.screenshots = screenshots
        self.clock = pygame.time.Clock()
        self._room_version: dict[int, int] = {}
        self._poses: dict[tuple[int, bool, int], pygame.Surface] = {}

    def run(self) -> None:
        while self._title():
            self._play()
        pygame.quit()

    # ------------------------------------------------------------- scenes
    def _title(self) -> bool:
        """Show the title until fire (True) or quit (False)."""
        while True:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    return False
                if event.type == pygame.KEYDOWN:
                    if event.key in self.keys.quit:
                        return False
                    if event.key in self.keys.fire or event.key == pygame.K_RETURN:
                        return True
            self.frame.blit(self.room_images[0], (0, self.cfg.screen.playfield_top))
            centred_text(self.frame, "BRUCE LEE", 4, self.cfg.colours.status_text)
            centred_text(self.frame, "PYTHON PORT - PRESS FIRE", 14, self.cfg.colours.status_text)
            self._present()

    def _play(self) -> None:
        game = Game(self.cfg, self.terrain, self.assets.rooms)
        self._room_version = {}
        step = 1.0 / self.cfg.timing.logic_hz
        backlog, paused = 0.0, False
        while True:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    raise SystemExit
                if event.type == pygame.KEYDOWN:
                    if event.key in self.keys.quit:
                        return
                    if event.key in self.keys.pause:
                        paused = not paused
                    if event.key == pygame.K_F12:
                        self._screenshot()
            backlog += min(self.clock.tick(self.cfg.timing.logic_hz) / 1000, self.cfg.timing.max_frame_time)
            while backlog >= step:
                backlog -= step
                if not paused:
                    game.update(self.keys.controls(pygame.key.get_pressed()), step)
            self._draw_game(game, paused)
            self._present()
            if game.state.phase is Phase.GAME_OVER and not paused:
                pygame.time.wait(2000)
                return

    # ------------------------------------------------------------ drawing
    def _draw_game(self, game: Game, paused: bool) -> None:
        cfg, s = self.cfg, game.state
        top = cfg.screen.playfield_top
        self.frame.fill(render.PALETTE[cfg.colours.border])
        changed = s.changed.get(s.room, {})
        if self._room_version.get(s.room) != len(changed):
            room = self.assets.rooms[s.room]
            self.room_images[s.room] = render.render_room(
                apply_changes(room, changed), self.assets.charset(room), render.background_colours(cfg))
            self._room_version[s.room] = len(changed)
        self.frame.blit(self.room_images[s.room], (0, top))
        draw_text(self.frame, f"SCORE {s.score:06d}", 8, 4, cfg.colours.status_text)
        draw_text(self.frame, f"FALLS {s.falls}", 140, 4, cfg.colours.status_text)
        draw_text(self.frame, f"ROOM {s.room + 1:02d}", 220, 4, cfg.colours.status_text)
        draw_text(self.frame, f"*{s.lanterns_left.get(s.room, 0)}", 290, 4, cfg.colours.lantern)

        height = cfg.player.height
        tape = cfg.screen.use_tape_sprites and bool(self.assets.images)
        for enemy in s.enemies:
            b = enemy.body
            kind = ActorKind.NINJA if enemy.kind is EnemyKind.NINJA else ActorKind.YAMO
            if tape:
                self._blit_figure(kind, b, enemy.strike_timer > 0, top)
                continue
            colour = cfg.colours.ninja if enemy.kind is EnemyKind.NINJA else cfg.colours.yamo
            bulk = 1.0 if enemy.kind is EnemyKind.NINJA else 2.0
            pose = Pose(b.facing, b.stride, b.action is Action.AIR, False, False,
                        "punch" if enemy.strike_timer > 0 else "", b.action is Action.DOWN, bulk)
            draw_figure(self.frame, b.x, top + b.y, height, colour, pose)
        p, b = s.player, s.player.body
        if tape:
            self._blit_figure(ActorKind.PLAYER, b, bool(p.strike), top)
        else:
            pose = Pose(b.facing, b.stride, b.action is Action.AIR, b.action is Action.CLIMB,
                        b.action is Action.DUCK, p.strike, b.action is Action.DOWN)
            draw_figure(self.frame, b.x, top + b.y, height, cfg.colours.player, pose)
        if paused:
            centred_text(self.frame, "PAUSED", 100, cfg.colours.status_text)
        if s.phase is Phase.GAME_OVER:
            centred_text(self.frame, "GAME OVER", 100, cfg.colours.status_text)

    def _blit_figure(self, kind: ActorKind, body: Body, striking: bool, top: int) -> None:
        """Draw a figure with the tape's images, feet at the body's position."""
        frame = frame_for(kind, body, striking)
        key = (frame.pose, frame.mirror, kind.layers)
        if key not in self._poses:
            self._poses[key] = pose_surface(self.assets.images, *key)
        image = self._poses[key]
        x = round(body.x - image.get_width() / 2)
        self.frame.blit(image, (x, round(top + body.y - image.get_height())))

    def _present(self) -> None:
        sc = self.cfg.screen
        self.window.fill(render.PALETTE[self.cfg.colours.border])
        scaled = pygame.transform.scale_by(self.frame, sc.scale)
        self.window.blit(scaled, (sc.border * sc.scale, sc.border * sc.scale))
        pygame.display.flip()
        self.clock.tick(self.cfg.timing.logic_hz)

    def _screenshot(self) -> None:
        if self.screenshots is None:
            return
        self.screenshots.mkdir(parents=True, exist_ok=True)
        n = len(list(self.screenshots.glob("shot*.png")))
        pygame.image.save(self.frame, str(self.screenshots / f"shot{n:03d}.png"))
