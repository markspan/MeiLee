"""Window, fixed-timestep loop and the two scenes (title and play)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pygame

from . import render
from .assets import GameAssets
from .config import Config
from .render import SCREEN_H, SCREEN_W, Pose, centred_text, draw_figure, draw_text
from .sprites import PLAYER_POSES, PlayerAction
from .terrain import build_all
from .world import Action, Controls, EnemyKind, Game, Phase, Player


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


def player_pose(player: Player) -> tuple[int, bool]:
    """Tape pose number for the player's state, and whether to mirror it.

    Only the right-facing versions of most poses have been identified, so
    left-facing ones are mirrored, except running, which has its own images.
    """
    b = player.body
    left = b.facing < 0
    match b.action:
        case Action.RUN:
            cycle = PLAYER_POSES[PlayerAction.RUN_LEFT if left else PlayerAction.RUN_RIGHT]
            return cycle[int(b.stride * len(cycle)) % len(cycle)], False
        case Action.AIR:
            seq = PLAYER_POSES[PlayerAction.LEAP if b.vx else PlayerAction.JUMP]
            step = 0 if b.vy < 0 else len(seq) - 1
            return seq[step], left
        case Action.STRIKE:
            return PLAYER_POSES[PlayerAction.PUNCH][0], left
        case Action.DUCK:
            return PLAYER_POSES[PlayerAction.DUCK][0], left
        case _:
            return PLAYER_POSES[PlayerAction.STAND][0], left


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
        self._poses: dict[tuple[int, bool], pygame.Surface] = {}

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
        game = Game(self.cfg, self.terrain)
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
        self.frame.blit(self.room_images[s.room], (0, top))
        draw_text(self.frame, f"SCORE {s.score:06d}", 8, 4, cfg.colours.status_text)
        draw_text(self.frame, f"FALLS {s.falls}", 140, 4, cfg.colours.status_text)
        draw_text(self.frame, f"ROOM {s.room + 1:02d}", 250, 4, cfg.colours.status_text)

        height = cfg.player.height
        for enemy in s.enemies:
            b = enemy.body
            colour = cfg.colours.ninja if enemy.kind is EnemyKind.NINJA else cfg.colours.yamo
            bulk = 1.0 if enemy.kind is EnemyKind.NINJA else 2.0
            pose = Pose(b.facing, b.stride, b.action is Action.AIR, False, False,
                        "punch" if enemy.strike_timer > 0 else "", b.action is Action.DOWN, bulk)
            draw_figure(self.frame, b.x, top + b.y, height, colour, pose)
        p, b = s.player, s.player.body
        pose = Pose(b.facing, b.stride, b.action is Action.AIR, b.action is Action.CLIMB,
                    b.action is Action.DUCK, p.strike, b.action is Action.DOWN)
        draw_figure(self.frame, b.x, top + b.y, height, cfg.colours.player, pose)
        if paused:
            centred_text(self.frame, "PAUSED", 100, cfg.colours.status_text)
        if s.phase is Phase.GAME_OVER:
            centred_text(self.frame, "GAME OVER", 100, cfg.colours.status_text)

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
