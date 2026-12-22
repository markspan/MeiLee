"""The ending from beginning to end."""

from __future__ import annotations

import pygame

from ..config import BackdropConfig, EndingConfig
from ..figures import FigureDrawer
from .cues import Cues
from .homecoming import Homecoming
from .stage import Stage
from .summit import Summit


class Ending:
    """Draws the ending at any moment; what it needs is painted once, when it is made."""

    def __init__(self, detail: int, cfg: EndingConfig, life: BackdropConfig, figures: FigureDrawer) -> None:
        stage = Stage(detail, life)
        self.cues = Cues.of(cfg)
        self.summit = Summit(stage, cfg, self.cues, figures)
        self.homecoming = Homecoming(stage, cfg, self.cues, figures)

    def warm(self, budget: float) -> bool:
        """Prepare the villagers for up to ``budget`` seconds; True once all are ready."""
        return self.homecoming.people.warm(budget)

    def draw(self, frame: pygame.Surface, time: float) -> None:
        act = self.summit if time < self.cues.village else self.homecoming
        act.draw(frame, time)
