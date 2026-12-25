"""Putting the painters to work, one frame at a time."""

from __future__ import annotations

import pygame

from ..config import BackdropConfig, EndingConfig
from ..ending import Ending
from ..level import FIELD_H, FIELD_W
from ..palette import HUD_BG
from ..text import Text
from ..world import Game, Mode
from .action import ActionPainter
from .hud import HudPainter
from .kit import Kit
from .map import MapPainter
from .river import RiverPainter
from .room import RoomPainter
from .scenes import ScenePainter

SCREEN_W, SCREEN_H = 320, 200          # units


class Renderer:
    """Draws whole frames; every part of the picture has its own painter."""

    def __init__(self, detail: int = 4, playfield_top: int = 24, backdrops: BackdropConfig | None = None,
                 ending: EndingConfig | None = None) -> None:
        self.kit = Kit(detail, backdrops or BackdropConfig())
        self.top = playfield_top * detail
        self.size = (SCREEN_W * detail, SCREEN_H * detail)
        self.room = RoomPainter(self.kit)
        self.river = RiverPainter(self.kit)
        self.action = ActionPainter(self.kit)
        self.hud = HudPainter(self.kit, self.top)
        self.map = MapPainter(self.kit)
        self.scenes = ScenePainter(self.kit, self.size, ending or EndingConfig())

    @property
    def text(self) -> Text:
        return self.kit.text

    @property
    def ending(self) -> Ending:
        return self.scenes.ending

    def forget_rooms(self) -> None:
        """Drop the kept room pictures (after the rooms were edited)."""
        for painter in (self.room, self.river, self.map):
            painter.forget()

    def warm(self, budget: float) -> bool:
        """Prepare figure sprites for up to ``budget`` seconds; True once all are ready."""
        return self.kit.figures.warm(budget)

    def draw_game(self, frame: pygame.Surface, game: Game, paused: bool = False, show_map: bool = False) -> None:
        frame.fill(HUD_BG)
        self._field(frame.subsurface((0, self.top, self.kit.u(FIELD_W), self.kit.u(FIELD_H))), game)
        self.hud.draw(frame, game)
        if show_map or paused:
            self.map.draw(frame, game, "PAUSED" if paused else "")
        self.hud.fallen(frame, game)

    def _field(self, field: pygame.Surface, game: Game) -> None:
        """The room with everyone in it, back to front."""
        p, t = game.state.player, game.state.time
        self.room.draw(field, game, t)
        self.room.props_standing(field, game)
        self.river.hides(field, game, t)
        self.room.things(field, game, t)
        self.action.shadows(field, game)
        self.action.foes(field, game, t)
        self.action.missiles(field, game, t)
        bob = self.river.punt(field, game, t)
        if p.mode is Mode.TROPHY:
            self.river.glory(field, game)
        self.action.mei_lee(field, game, t, bob)
        self.river.water(field, game, t)
        self.action.bursts(field, game, t)
        if p.mode is Mode.TROPHY:
            self.river.trophy(field, game)
        elif p.mode in (Mode.STAND, Mode.RUN, Mode.DUCK) and game.voyage.spot() is not None:
            self.river.prompt(field, "FIRE: SEARCH", p.body.x * self.kit.d, (p.body.top - 7) * self.kit.d, t)
        self.action.shake(field, game, t)
        if game.state.reading is not None:
            self.hud.page(field, game.state.reading)

    def draw_title(self, frame: pygame.Surface, time: float, high_score: int) -> None:
        self.scenes.title(frame, time, high_score)

    def draw_question(self, frame: pygame.Surface, question: str, warning: str = "") -> None:
        """A question to answer with yes or no, over whatever is in the frame."""
        self.hud.question(frame, question, warning)

    def draw_victory(self, frame: pygame.Surface, game: Game, time: float) -> None:
        self.scenes.victory(frame, game, time)
