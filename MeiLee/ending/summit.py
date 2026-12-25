"""The first act: on the summit."""

from __future__ import annotations

import math
import random

import pygame

from ..ambience import Scene, scaled
from ..animation import Pose
from ..config import EndingConfig
from ..figures import FigureDrawer, together
from ..raster import opaque, soft_light
from ..scenery import TileArt, draw_cap
from .cues import FLIGHT, Cues
from .seal import Shard, break_seal, paint_seal
from .stage import GOLD_LIGHT, HEIGHT, JADE_LIGHT, WIDTH, Stage, ease

GROUND = 176.0                           # the summit's floor
SEAL = (160.0, 82.0, 33.0)               # the great seal: centre and radius


class Summit:
    """The first act: the shards lock together, the Warden dissolves, and the day breaks."""

    def __init__(self, stage: Stage, cfg: EndingConfig, cues: Cues, figures: FigureDrawer) -> None:
        self.stage, self.d, self.cfg, self.cues, self.figures = stage, stage.d, cfg, cues, figures
        self.seal = paint_seal(round(SEAL[2] * stage.d))
        self.shards, self.seams = break_seal(self.seal, max(2, cfg.shards), 200.0 * stage.d)
        self.night = self._court("night")
        self.dawn = self._court("outdoor").still()
        self._fade = soft_light(2 * WIDTH, 3 * HEIGHT, (255, 255, 255))

    def draw(self, frame: pygame.Surface, time: float) -> None:
        cues, d = self.cues, self.d
        cx, cy, radius = SEAL
        since = time - cues.whole
        day = ease(since / max(0.1, self.cfg.dawn_time * 0.6))
        if day < 1:
            self.stage.play(frame, self.night, time)
        self.stage.blend(frame, day, lambda layer: layer.blit(self.dawn, (0, 0)))
        share = sum(at <= time for at in cues.landings) / len(cues.landings)
        if since > 0:
            self._rays(frame, cx, cy, time, min(1.0, since / 1.2))
        self.stage.glow(frame, cx, cy, radius * 2.6, radius * 2.4, (44, 150, 108),
                   0.15 + 0.6 * share + 0.06 * math.sin(time * 2.2))
        self.stage.glow(frame, cx, GROUND + 2, 70, 10, (50, 160, 116), 0.1 + 0.7 * share)     # light on the snow
        self._warden(frame, since)
        pose = Pose("raise" if time > 1.4 else "stand", int(time / 0.32) % 4)
        self.figures.blit(frame, "mei", pose, cx * d, GROUND * d)
        if since < 0:
            pygame.draw.circle(frame, (46, 120, 96), (cx * d, cy * d), round((radius + 1.2) * d), max(1, d // 2))
            self._gathering(frame, time)
        else:
            self._whole(frame, time, since)

    def _court(self, theme: str) -> Scene:
        """The summit's temple court, with a floor of snowy stone."""
        scene, d = self.stage.scene(theme, 12, "great-temple"), self.d
        tiles, art, rng = pygame.Surface(self.stage.size, pygame.SRCALPHA), TileArt("night", d), random.Random(4)
        floor = round(GROUND * d)
        for x in range(0, self.stage.size[0], art.t):
            for y in range(floor, self.stage.size[1], art.t):
                tiles.blit(art.stone(rng.randrange(TileArt.VARIANTS)), (x, y))
            draw_cap(tiles, art.p, x, floor, art.t, d, rng)
        scene.tiles = tiles
        return scene

    def _warden(self, frame: pygame.Surface, since: float) -> None:
        """The fallen Warden; when the seal is whole he dissolves into petals of light."""
        d, x = self.d, 208.0
        fade = 1.0 if since < 0.6 else max(0.0, 1 - (since - 0.6) / 1.8)
        if fade > 0:
            sprite, (ax, ay) = together(self.figures.figure("warden_body", Pose("down", 0, -1)),
                                        self.figures.figure("warden", Pose("down", 0, -1)))
            if fade < 1:
                sprite = sprite.copy()
                sprite.fill((255, 255, 255, round(255 * fade)), special_flags=pygame.BLEND_RGBA_MULT)
            frame.blit(sprite, (round(x * d - ax), round(GROUND * d - ay)))
        if since <= 0.6:
            return
        rng = random.Random(77)
        for _ in range(90):
            born, px, py = 0.6 + rng.uniform(0, 1.8), x + rng.uniform(-34, 34), GROUND - rng.uniform(1, 22)
            vx, vy, phase = rng.uniform(-16, -4), rng.uniform(14, 34), rng.uniform(0, math.tau)
            colour = rng.choice(((255, 120, 80), (255, 206, 110), (255, 170, 150), (255, 240, 210)))
            age = since - born
            if 0 < age < 3.2:
                size = max(1, round((1.5 - age * 0.35) * d * (0.6 + 0.4 * math.sin(age * 5 + phase))))
                self.stage.spark(frame, px + vx * age + math.sin(age * 2 + phase) * 4, py - vy * age, size,
                            scaled(colour, 1 - age / 3.2))

    def _gathering(self, frame: pygame.Surface, time: float) -> None:
        """Shards in place, and shards on their way with a trail of sparks."""
        d = self.d
        cx, cy = SEAL[0] * d, SEAL[1] * d
        arrivals = list(zip(self.shards, self.cues.landings, strict=True))
        for shard, at in arrivals:
            w, h = shard.sprite.get_size()
            left = at - time
            if left <= 0:
                frame.blit(shard.sprite, (round(cx + shard.home[0] - w / 2), round(cy + shard.home[1] - h / 2)))
                continue
            if left >= FLIGHT:
                continue
            for k in range(6, 0, -1):                                 # the trail
                gx, gy = self._flight(shard, left + k * 0.035)
                self.stage.spark(frame, (cx + gx) / d, (cy + gy) / d, max(1, round(d * (1.5 - 0.2 * k))),
                            scaled(JADE_LIGHT, 0.7 - 0.1 * k))
            gx, gy = self._flight(shard, left)
            turned = pygame.transform.rotate(shard.sprite, shard.spin * (left / FLIGHT) ** 1.6)
            frame.blit(turned, (round(cx + gx - turned.get_width() / 2), round(cy + gy - turned.get_height() / 2)))
        for shard, at in arrivals:
            if 0 <= time - at < 0.35:                                 # a glint where one has just locked in
                self.stage.glow(frame, SEAL[0] + shard.home[0] / d, SEAL[1] + shard.home[1] / d, 12, 12, JADE_LIGHT,
                           1 - (time - at) / 0.35)

    @staticmethod
    def _flight(shard: Shard, left: float) -> tuple[float, float]:
        """Where a shard is ``left`` seconds before it lands: in from the dark on a curve round the seal."""
        u = min(1.0, left / FLIGHT)
        out, turn = u ** 1.5, shard.swirl * u
        dx, dy = shard.start[0] * out, shard.start[1] * out
        c, s = math.cos(turn), math.sin(turn)
        return shard.home[0] + dx * c - dy * s, shard.home[1] + dx * s + dy * c

    def _whole(self, frame: pygame.Surface, time: float, since: float) -> None:
        """The mended seal: a flash, rings of light, seams of gold that cool to a soft shimmer."""
        d = self.d
        cx, cy, radius = SEAL
        bob = math.sin(since * 1.3) * 1.2 * ease(since / 2)
        corner = (round(cx * d - self.seal.get_width() / 2), round((cy + bob) * d - self.seal.get_height() / 2))
        frame.blit(self.seal, corner)
        heat = max(0.4 + 0.12 * math.sin(time * 2.4), 1 - since / 3)
        seams = self.seams.copy()
        seams.fill((round(255 * min(1.0, heat)),) * 3, special_flags=pygame.BLEND_RGB_MULT)
        frame.blit(seams, corner, special_flags=pygame.BLEND_RGB_ADD)
        for k in range(3):                                            # rings of light running out over the mountain
            age = since - 0.28 * k
            if 0 < age < 1.8:
                fade = (1 - age / 1.8) ** 1.5
                self.stage.layer.fill((0, 0, 0))
                pygame.draw.circle(self.stage.layer, scaled(JADE_LIGHT if k % 2 == 0 else GOLD_LIGHT, fade),
                                   (cx * d, cy * d), (radius + 190 * age ** 0.8) * d, max(1, round(4 * d * fade)))
                frame.blit(self.stage.layer, (0, 0), special_flags=pygame.BLEND_RGB_ADD)
        rng = random.Random(31)                                       # motes rising off the jade
        for _ in range(40):
            rate, phase, px = rng.uniform(0.2, 0.45), rng.random(), rng.uniform(-1, 1)
            rise = (phase + since * rate) % 1.0
            self.stage.spark(frame, cx + px * (radius + 14) + math.sin(since * 1.5 + phase * 9) * 4,
                        cy + radius + 12 - rise * 110, max(1, d // 2),
                        scaled(JADE_LIGHT, math.sin(math.pi * rise) * min(1.0, since)))
        flash = max(0.0, 1 - since / 0.7) ** 2
        flood = ease((since - self.cfg.dawn_time + 1.1) / 1.0)        # at the end the light fills the picture
        self.stage.lighten(frame, max(flash, flood))

    def _rays(self, frame: pygame.Surface, cx: float, cy: float, time: float, strength: float) -> None:
        """Beams of light turning slowly behind the seal: drawn small, softened, and dying away outwards."""
        w, h = WIDTH, HEIGHT
        small = opaque((w, h))
        colour = scaled((110, 130, 88), strength)
        for i in range(14):
            a, half = time * 0.12 + i * math.tau / 14, 0.07 + 0.03 * math.sin(i * 2.4)
            edges = [(cx + math.cos(b) * 300, cy + math.sin(b) * 300) for b in (a - half, a + half)]
            pygame.draw.polygon(small, colour if i % 2 else scaled(colour, 0.6), [(cx, cy), *edges])
        small.blit(self._fade, (cx - w, cy - 1.5 * h), special_flags=pygame.BLEND_RGB_MULT)
        soft = pygame.transform.smoothscale(pygame.transform.smoothscale(small, (w // 4, h // 4)), (w, h))
        frame.blit(pygame.transform.smoothscale(soft, self.stage.size), (0, 0), special_flags=pygame.BLEND_RGB_ADD)
