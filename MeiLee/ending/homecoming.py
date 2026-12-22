"""The second act: in the village by the river."""

from __future__ import annotations

import math
import random

import numpy as np
import pygame

from ..ambience import Scene, scaled
from ..animation import Pose
from ..config import EndingConfig
from ..figures import FigureDrawer
from ..palette import PALETTES, Colour, mix
from ..village import DOCK, LAMP, STREET, VILLAGERS, Places, daylight, draw_ferry, draw_wheel, paint_village
from .cues import Cues
from .stage import HEIGHT, JADE_LIGHT, WIDTH, Stage, ease

SPARKS = 34                              # sparks in a firework
BURN = 2.2                               # how long a firework lasts (s)


class Homecoming:
    """The second act: the light sweeps over the village, Mei Lee comes home, and evening brings the festival."""

    def __init__(self, stage: Stage, cfg: EndingConfig, cues: Cues, figures: FigureDrawer) -> None:
        self.stage, self.d, self.cfg, self.cues, self.figures = stage, stage.d, cfg, cues, figures
        self.people = FigureDrawer(stage.d, VILLAGERS)
        self.morning, self.by_day = self._paint("outdoor", lit=False)
        self.evening, self.by_night = self._paint("night", lit=True)
        self.grey = pygame.transform.grayscale(self.morning.still())
        self.grey.fill((104, 112, 134), special_flags=pygame.BLEND_RGB_MULT)

    def draw(self, frame: pygame.Surface, time: float) -> None:
        cues, (w, h) = self.cues, self.stage.size
        reach = (time - cues.sweep) / max(0.1, self.cfg.sweep_time)
        if reach > 0:
            dusk = ease((time - cues.evening) / max(0.1, self.cfg.dusk_time))
            if dusk < 1:
                self._alive(frame, "outdoor", time, 0.0)
                self.stage.blend(frame, dusk, lambda layer: self._alive(layer, "night", time, dusk))
            else:
                self._alive(frame, "night", time, 1.0)
            if time > cues.night:
                self._fireworks(frame, time - cues.night)
        if reach < 1:                                                 # still grey where the light has not come
            edge = round(w * max(0.0, reach))
            frame.blit(self.grey, (edge, 0), (edge, 0, w - edge, h))
            if reach > 0:
                self.stage.glow(frame, edge / self.d, HEIGHT * 0.5, 42, 210, (120, 220, 170))
                self.stage.glow(frame, edge / self.d, HEIGHT * 0.5, 12, 260, (220, 255, 230))
        self.stage.lighten(frame, 1 - ease((time - cues.village) / 1.2))   # out of the seal's light

    def _paint(self, theme: str, lit: bool) -> tuple[Scene, Places]:
        scene = self.stage.scene(theme, 21)
        land = scene.layers.land
        assert land is not None                                       # the open-air themes all have one
        places = paint_village(land, PALETTES[theme], random.Random(5), self.d, lit)
        return scene, places

    def _alive(self, target: pygame.Surface, theme: str, time: float, lamps: float) -> None:
        """The village full of life; ``lamps`` is how brightly the lanterns burn."""
        scene, places = (self.evening, self.by_night) if theme == "night" else (self.morning, self.by_day)
        d, p = self.d, PALETTES[theme]
        col = daylight(p)
        since = time - self.cues.sweep
        self.stage.play(target, scene, time)
        bx, by = places.beacon
        self.stage.glow(target, bx, by, 16, 16, JADE_LIGHT, 0.6 + 0.2 * math.sin(time * 2))     # the seal, on the peak
        for x, y in places.chimneys:
            self._smoke(target, x, y, since, mix((236, 232, 228), p.bottom, 0.3 + 0.3 * lamps))
        draw_wheel(target, time, d, col)
        for k, string in enumerate(places.strings):
            self._lanterns(target, string, k, time, lamps)
        self._people(target, time, since)
        boat = self._boat(since)
        deck = draw_ferry(target, boat, time, d, col)
        if since < self.ashore:
            pose = Pose("raise" if since > self.ashore - 4 else "stand", int(time / 0.32) % 4, -1)
            self.figures.blit(target, "mei", pose, (boat - 6) * d, (deck + 0.4) * d)
        if lamps > 0.3:
            self._lights_afloat(target, time, lamps)
        self._petals(target, places, time)

    @property
    def ashore(self) -> float:
        """When Mei Lee steps off the ferry, seconds after the light sets out."""
        return self.cfg.sweep_time + 7.0

    def _boat(self, since: float) -> float:
        """Where the ferry is: it crosses the river once the light has passed, and stays."""
        leaves, dock = self.cfg.sweep_time * 0.6, DOCK[1] + 24
        return 356 - (356 - dock) * ease((since - leaves) / (self.ashore - leaves - 0.6))

    def _people(self, target: pygame.Surface, time: float, since: float) -> None:
        """Villagers who cheer, walk and run; they come out once the light has passed their door."""
        d, met = self.d, since - self.ashore

        def out(x: float) -> bool:
            return since > self.cfg.sweep_time * x / WIDTH + 0.5

        def person(style: str, pose: Pose, x: float, y: float, hop: float = 0.0) -> None:
            self._shadow(target, x, y, 12)
            (self.figures if style == "mei" else self.people).blit(target, style, pose, x * d, (y - hop) * d)

        def cheering(style: str, x: float, y: float, facing: int, rate: float, phase: float) -> None:
            beat = (time * rate + phase) % 1.0
            person(style, Pose("cheer", (0, 1, 1, 2)[int(beat * 4)], facing), x, y,
                   max(0.0, math.sin(beat * math.tau)) * 3.2)

        for style, speed, offset, y in (("porter", 15.0, 40.0, STREET - 3), ("weaver", -12.0, 250.0, STREET - 2)):
            x = (offset + speed * since) % (WIDTH + 60) - 30          # passers-by at the back of the street
            if out(x):
                person(style, Pose("walk", int(since * abs(speed) * 0.62) % 8, 1 if speed > 0 else -1), x, y)
        for style, x, y, facing, rate, phase in (
                ("farmer", 30, STREET, 1, 1.3, 0.1), ("grandmother", 88, STREET + 1, 1, 0.0, 0.0),
                ("weaver", 160, STREET + 1, -1, 1.5, 0.5), ("farmer", 196, STREET, -1, 1.2, 0.8),
                ("hermit", 236, STREET + 1, -1, 0.0, 0.4), ("potter", 272, STREET, -1, 1.1, 0.3)):
            if not out(x):
                continue
            if rate:
                cheering(style, x, y, facing, rate, phase)
            else:
                person(style, Pose("stand", int(time / 0.4 + phase * 4) % 4, facing), x, y)
        for k, style in enumerate(("girl", "boy")):                   # two children run up and down the street
            track = (since * 34 - k * 15) % 360
            x, facing = (60 + track, 1) if track < 180 else (420 - track, -1)
            if out(x):
                person(style, Pose("run", int(since * 13 + k * 3) % 8, facing), x, STREET + 5)
        father = DOCK[0] + 6                                          # he waits on the landing stage
        if not out(father):
            return
        if met < 0:
            cheering("ferryman", father, 170, 1, 1.4, 0.0)
            return
        person("ferryman", Pose("stand", int(time / 0.4) % 4, 1), father, 170)
        x = max(father + 13, DOCK[1] - 2 - met * 22)
        running = x > father + 13
        move = "run" if running else "raise" if int(met / 2.6) % 3 == 1 else "stand"
        person("mei", Pose(move, int(met * 12) % 8 if running else int(time / 0.32) % 4, -1), x, 170)

    def _shadow(self, target: pygame.Surface, x: float, y: float, width: float) -> None:
        shadow = pygame.Surface((self.stage.u(width), self.stage.u(2.4)), pygame.SRCALPHA)
        pygame.draw.ellipse(shadow, (20, 14, 30, 60), shadow.get_rect())
        target.blit(shadow, (self.stage.u(x - width / 2), self.stage.u(y - 1.2)))

    def _smoke(self, target: pygame.Surface, x: float, y: float, since: float, colour: Colour) -> None:
        """Puffs from a chimney: the hearths are lit again."""
        newest = math.floor(since * 1.4)
        for k in range(max(1, newest - 8), newest + 1):
            age = since - k / 1.4
            if age > 6:
                continue
            radius = (1.4 + age * 0.9) * self.d
            puff = pygame.Surface((round(2 * radius), round(2 * radius)), pygame.SRCALPHA)
            pygame.draw.circle(puff, (*colour, round(150 * (1 - age / 6))), (radius, radius), radius)
            sway = math.sin(k * 2.3 + age) * 1.4 + age * 1.8
            target.blit(puff, (round((x + sway) * self.d - radius), round((y - age * 7) * self.d - radius)))

    def _lanterns(self, target: pygame.Surface, string: tuple[float, float, float, float], index: int, time: float,
                  lamps: float) -> None:
        """Red lanterns on a sagging cord, swaying a little."""
        d = self.d
        x0, y0, x1, y1 = string
        sag, gold = (x1 - x0) * 0.09, (226, 182, 84)

        def cord(u: float) -> tuple[float, float]:
            return x0 + (x1 - x0) * u, y0 + (y1 - y0) * u + sag * math.sin(math.pi * u)

        pygame.draw.lines(target, (70, 44, 44), False, [(x * d, y * d) for x, y in map(cord, np.linspace(0, 1, 13))],
                          max(1, d // 3))
        count = max(1, round((x1 - x0) / 13))
        red = mix((204, 48, 40), (255, 112, 60), lamps)
        for k in range(count):
            x, y = cord((k + 0.5) / count)
            x, y = x + math.sin(time * 1.6 + k + index) * 0.5, y + 3.4
            if lamps > 0:
                self.stage.glow(target, x, y, 9, 9, (190, 84, 34),
                           lamps * (0.75 + 0.15 * math.sin(time * 5 + k * 2 + index)))
            pygame.draw.ellipse(target, red, ((x - 2.1) * d, (y - 2.2) * d, 4.2 * d, 4.6 * d))
            pygame.draw.ellipse(target, mix(red, LAMP, 0.35 + 0.5 * lamps),
                                ((x - 1) * d, (y - 1.5) * d, 2 * d, 3.2 * d))
            for dy in (-2.4, 2.0):
                pygame.draw.rect(target, gold, ((x - 1.1) * d, (y + dy) * d, 2.2 * d, 0.7 * d))
            pygame.draw.line(target, gold, (x * d, (y + 2.6) * d), (x * d, (y + 4.6) * d), max(1, d // 3))

    def _petals(self, target: pygame.Surface, places: Places, time: float) -> None:
        """Blossom drifting down from the trees."""
        rng, d = random.Random(8), self.d
        for k in range(46):
            x0, y0 = places.blossoms[k % len(places.blossoms)]
            rate, phase = rng.uniform(0.08, 0.15), rng.random()
            dx, sway = rng.uniform(-18, 18), rng.uniform(0, math.tau)
            fall = (phase + time * rate) % 1.0
            x = x0 + dx + fall * 46 + math.sin(time * 1.7 + sway) * 3
            size = max(1, round(d * (0.55 + 0.35 * abs(math.sin(time * 3 + sway)))))
            target.fill((255, 198, 212) if k % 3 else (255, 232, 236),
                        (self.stage.u(x), self.stage.u(y0 + fall * (STREET + 6 - y0)), size, max(1, d // 2)))

    def _lights_afloat(self, target: pygame.Surface, time: float, lamps: float) -> None:
        """Little lamps floating down the river, and paper lanterns rising into the evening."""
        rng, d = random.Random(17), self.d
        for _ in range(15):
            x = (rng.uniform(0, WIDTH) - time * rng.uniform(1.5, 3)) % (WIDTH + 20) - 10
            y = rng.uniform(181, 197)
            self.stage.glow(target, x, y, 8, 4.5, (200, 120, 50), lamps * (0.7 + 0.2 * math.sin(time * 4 + y)))
            pygame.draw.polygon(target, (250, 150, 160), [(px * d, py * d) for px, py in (
                (x - 2, y), (x + 2, y), (x + 1.2, y + 1.2), (x - 1.2, y + 1.2))])
            pygame.draw.rect(target, (255, 236, 170), ((x - 0.4) * d, (y - 1.2) * d, 0.9 * d, 1.3 * d))
        for _ in range(16):
            rate, phase, x0 = rng.uniform(0.018, 0.034), rng.random(), rng.uniform(10, WIDTH - 10)
            rise = (phase + time * rate) % 1.0
            size = 2.6 - 1.5 * rise
            x, y = x0 + math.sin(time * 0.4 + phase * 9) * 5 + rise * 14, 108 - rise * 124
            self.stage.glow(target, x, y, 7, 7, (190, 100, 36), lamps * 0.85 * min(1.0, rise * 12))
            pygame.draw.polygon(target, (255, 190, 104), [(px * d, py * d) for px, py in (
                (x - size, y - size * 1.2), (x + size, y - size * 1.2), (x + size * 0.7, y + size),
                (x - size * 0.7, y + size))])

    def _fireworks(self, target: pygame.Surface, since: float) -> None:
        """Shells bursting over the peak, each in its own colours."""
        every, d = self.cfg.firework_every, self.d
        if every <= 0:
            return
        colours = ((255, 90, 80), (255, 206, 90), (120, 240, 180), (150, 180, 255), (250, 150, 230), (255, 240, 220))
        for k in range(max(0, math.floor((since - BURN) / every)), math.floor(since / every) + 1):
            age = since - k * every
            if not 0 <= age < BURN:
                continue
            rng = random.Random(k * 7919 + 5)
            x, y = rng.uniform(30, WIDTH - 30), rng.uniform(16, 78)
            size, colour, heart = rng.uniform(22, 40), rng.choice(colours), rng.choice(colours)
            fade = min(1.0, 1.5 * (1 - age / BURN))
            self.stage.glow(target, x, y, 52, 52, scaled(colour, 0.4), max(0.0, 1 - age / 0.6))
            for j in range(SPARKS):
                a, pace = j * math.tau / SPARKS + rng.uniform(-0.06, 0.06), rng.uniform(0.82, 1.0)
                inner = j % 3 == 0
                for trail in range(4):
                    then = age - trail * 0.05
                    if then <= 0:
                        continue
                    far = size * pace * (0.55 if inner else 1.0) * (1 - math.exp(-3.4 * then))
                    self.stage.spark(target, x + math.cos(a) * far, y + math.sin(a) * far + 7 * then * then,
                                max(1, round(d * (1.2 - 0.24 * trail))),
                                scaled(heart if inner else colour, fade * (1 - 0.24 * trail)))
