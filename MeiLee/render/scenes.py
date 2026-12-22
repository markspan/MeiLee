"""Painting the title and the ending."""

from __future__ import annotations

import dataclasses

import pygame

from ..ambience import Scene, backdrop_scene
from ..animation import Pose
from ..config import EndingConfig
from ..ending import Cues, Ending
from ..palette import DIM, HUD_LINE, JADE, TEXT
from ..scroll import Scroll
from ..world import Game
from .kit import Kit, Painter


class ScenePainter(Painter):
    """The pictures before and after the game: the title, and the ending with its captions."""

    def __init__(self, kit: Kit, size: tuple[int, int], ending: EndingConfig) -> None:
        super().__init__(kit)
        self.size, self._ending_cfg = size, ending
        self._ending: Ending | None = None
        self._scroll: Scroll | None = None
        self._backdrops: dict[str, Scene] = {}

    def _backdrop(self, theme: str, seed: int) -> Scene:
        """A whole-screen backdrop for the title and the ending (calm: no volcano behind their peaks)."""
        key = f"{theme}{seed}"
        if key not in self._backdrops:
            calm = dataclasses.replace(self.kit.life, volcano_chance=0.0)
            self._backdrops[key] = backdrop_scene(theme, self.size, seed, self.d, calm)
        return self._backdrops[key]

    def title(self, frame: pygame.Surface, time: float, high_score: int) -> None:
        """The title, the backstory unrolling on a hanging scroll, and Mei Lee facing her foes."""
        d = self.d
        self.kit.scene(frame, self._backdrop("night", 7), time)
        w, h = frame.get_size()
        peak = [(0, h), (self.u(70), self.u(128)), (self.u(160), self.u(70)), (self.u(250), self.u(126)), (w, h)]
        pygame.draw.polygon(frame, (22, 20, 44), peak)
        pygame.draw.lines(frame, (70, 74, 120), False, peak[1:-1], max(1, d // 2))
        self.text.centred(frame, "THE ADVENTURES OF", self.u(4), HUD_LINE, self.px(1.25))
        self.text.centred(frame, "MEI LEE", self.u(16), JADE, self.px(3))
        if self._scroll is None:
            self._scroll = Scroll(d)
        self._scroll.draw(frame, self.u(160), self.u(46), time)
        self._standoff(frame, time)
        self.text.centred(frame, "ARROWS OR WASD: RUN, JUMP, CLIMB, DUCK    M: MAP", self.u(160), DIM,
                          self.px(0.5))
        self.text.centred(frame, "FIRE: PUNCH  -  FIRE WHILE MOVING: FLYING KICK", self.u(168), DIM, self.px(0.5))
        if int(time * 2) % 2 == 0:
            self.text.centred(frame, "PRESS FIRE TO START", self.u(180), HUD_LINE, self.px(1))
        if high_score:
            self.text.draw(frame, f"HIGH {high_score:06d}", self.u(4), self.u(4), TEXT, self.px(0.75))

    def _standoff(self, frame: pygame.Surface, time: float) -> None:
        """Mei Lee on the left, her foes on the right; now and then the Crow tries its luck."""
        beat = time % 4
        breath = int(time / 0.32) % 4
        mei = Pose("kick", 0 if beat < 3.08 else 1) if 3 <= beat < 3.6 else Pose("stand", breath)
        if 2.6 <= beat < 3.1:
            crow = Pose("windup", 0, -1)
        elif 3.1 <= beat < 3.6:
            crow = Pose("stagger", 0, -1)
        else:
            crow = Pose("stand", (breath + 1) % 4, -1)
        ground = self.u(152)
        frame.fill((52, 50, 80), (0, ground, frame.get_width(), self.u(0.75)))
        for x, width in ((36, 18), (272, 18), (302, 22)):
            self.kit.shadow(frame, self.u(x), ground, width)
        self.figures.blit(frame, "mei", mei, self.u(36), ground)
        self.figures.blit(frame, "crow", crow, self.u(272), ground, crow.name == "stagger" and beat < 3.17)
        self.figures.blit(frame, "golem", Pose("stand", (breath + 2) % 4, -1), self.u(302), ground)

    @property
    def ending(self) -> Ending:
        """The ending's pictures, painted the first time they are needed."""
        if self._ending is None:
            self._ending = Ending(self.d, self._ending_cfg, self.kit.life, self.figures)
        return self._ending

    def victory(self, frame: pygame.Surface, game: Game, time: float) -> None:
        """The ending at ``time``, with its captions and, on the festival night, the final score."""
        self.ending.draw(frame, time)
        cues = self.ending.cues
        self._captions(frame, cues, time)
        if time < cues.night:
            return
        self.text.centred(frame, "THE VALLEY IS FREE", self.u(12), JADE, self.px(2))
        self.text.centred(frame, f"FINAL SCORE {game.state.score:06d}", self.u(33), HUD_LINE, self.px(1.25))
        if int(time * 2) % 2 == 0:
            self.text.centred(frame, "PRESS FIRE", self.u(188), TEXT, self.px(1))

    def _captions(self, frame: pygame.Surface, cues: Cues, time: float) -> None:
        """What is happening, in a line at the top of the picture."""
        lines = ((0.8, cues.whole - 0.6, "ONE BY ONE THE SHARDS OF JADE COME HOME"),
                 (cues.whole + 0.8, cues.village - 0.9, "THE GREAT SEAL IS WHOLE AGAIN"),
                 (cues.village + 0.6, cues.sweep + 0.5, "AND DOWN BY THE RIVER..."),
                 (cues.alive + 0.5, cues.alive + 6, "THE BELL RINGS ACROSS THE WATER"),
                 (cues.alive + 7, cues.evening, "MEI LEE IS HOME"))
        for start, end, line in lines:
            if start <= time < end:
                self.text.centred(frame, line, self.u(14), TEXT, self.px(1))
