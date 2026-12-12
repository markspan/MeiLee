"""The ending: the shards of the great jade seal come home, and the valley comes back to life.

Like the backdrops, everything here is a pure function of the time, so any
moment can be drawn on its own. :class:`Cues` says when things happen:

* **the summit** - shards fly in out of the night and lock together over
  Mei Lee; with the last one the great seal is whole, the Warden dissolves
  into petals of light and the day breaks;
* **the village** - grey and silent by the river, until the seal's light
  sweeps over it; smoke rises, the mill turns, people come out and cheer, and
  Mei Lee comes home on the ferry;
* **the festival** - evening falls, the lanterns burn, fireworks go up.

:meth:`Cues.sounds` names the sounds due between two moments, for the app.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, replace

import numpy as np
import pygame

from .ambience import Scene, _scaled, backdrop_scene
from .animation import Pose
from .config import BackdropConfig, EndingConfig
from .figures import FigureDrawer
from .palette import PALETTES, Colour, mix, shade
from .raster import soft_light
from .scenery import SOFT_SHRINK, TileArt, _cap
from .village import DOCK, LAMP, STREET, VILLAGERS, Places, daylight, draw_ferry, draw_wheel, paint_village

WIDTH, HEIGHT = 320, 200                 # units
GROUND = 176.0                           # the summit's floor
SEAL = (160.0, 82.0, 33.0)               # the great seal: centre and radius
JADE_LIGHT, GOLD_LIGHT = (150, 255, 206), (255, 214, 120)
SHARD_NOTES = 8                          # chimes in rising order (``audio``: "shard 0" to "shard 7")
FLIGHT = 2.6                             # how long a shard flies (s)
SPARKS = 34                              # sparks in a firework
BURN = 2.2                               # how long a firework lasts (s)


@dataclass(frozen=True, slots=True)
class Cues:
    """When things happen (s)."""

    whole: float                 # the last shard is in place
    village: float               # the picture changes to the village
    sweep: float                 # the light sets out over the village
    alive: float                 # ... and has reached its far end
    evening: float               # the sun begins to set
    night: float                 # the festival
    landings: tuple[float, ...]  # every shard, in the order they arrive
    firework_every: float

    @classmethod
    def of(cls, cfg: EndingConfig) -> Cues:
        n = max(2, cfg.shards)
        first = min(FLIGHT + 0.6, cfg.gather_time * 0.5)
        breath = min(1.2, (cfg.gather_time - first) * 0.2)            # held before the last one
        gathered = cfg.gather_time - breath
        landings = [first + (gathered - first) * (k / max(1, n - 2)) ** 0.8 for k in range(n - 1)]
        village = cfg.gather_time + cfg.dawn_time
        sweep = village + cfg.grey_time
        alive = sweep + cfg.sweep_time
        evening = alive + cfg.morning_time
        return cls(cfg.gather_time, village, sweep, alive, evening, evening + cfg.dusk_time,
                   (*landings, cfg.gather_time), cfg.firework_every)

    def next_stop(self, time: float) -> float | None:
        """Where a press of fire takes the story: the whole seal, the village, the festival; then None (done)."""
        return next((stop for stop in (self.whole, self.village, self.night) if time < stop), None)

    def sounds(self, before: float, now: float) -> list[str]:
        """The sounds due after ``before`` and up to ``now``."""
        out = [f"shard {k * SHARD_NOTES // (len(self.landings) - 1)}" for k, at in enumerate(self.landings[:-1])
               if before < at <= now]
        if before < self.whole <= now:
            out.append("whole")
        if self.firework_every > 0 and now >= self.night:
            k = math.floor((now - self.night) / self.firework_every)
            if before < self.night + k * self.firework_every <= now:
                out.append("firework")
        return out


def ease(t: float) -> float:
    """0 to 1 with a soft start and end."""
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


# ------------------------------------------------------------- the great seal
@dataclass(frozen=True, slots=True)
class Shard:
    sprite: pygame.Surface
    home: tuple[float, float]        # its centre, pixels from the seal's centre
    start: tuple[float, float]       # where it comes from, pixels from its home
    spin: float                      # degrees it is turned by when it sets out
    swirl: float                     # how far round the seal it curves (radians)


def paint_seal(radius: int) -> pygame.Surface:
    """The great seal of the Jade Peak: a disc of carved jade, a peak over a river in a ring of studs."""
    k = 3                                                             # painted larger, then smoothed
    r = radius * k
    size = 2 * r + 2 * k
    c = size / 2
    big = pygame.Surface((size, size), pygame.SRCALPHA)
    deep, dark, body, pale = (14, 74, 56), (28, 118, 86), (66, 178, 128), (158, 236, 190)
    pygame.draw.circle(big, deep, (c, c), r)
    pygame.draw.circle(big, body, (c, c), r * 0.975)

    def groove(at: float, width: float) -> None:
        pygame.draw.circle(big, pale, (c + r * 0.008, c + r * 0.012), r * at, max(1, round(r * width)))
        pygame.draw.circle(big, dark, (c, c), r * at, max(1, round(r * width)))

    groove(0.95, 0.018)
    groove(0.74, 0.022)
    for i in range(16):                                               # a ring of studs
        a = i * math.tau / 16
        x, y = c + math.cos(a) * r * 0.84, c + math.sin(a) * r * 0.84
        pygame.draw.circle(big, deep, (x + r * 0.008, y + r * 0.012), r * 0.058)
        pygame.draw.circle(big, body, (x, y), r * 0.05)
        pygame.draw.circle(big, pale, (x - r * 0.014, y - r * 0.016), r * 0.022)
    pygame.draw.circle(big, shade(body, 0.86), (c, c), r * 0.7)
    pygame.draw.circle(big, dark, (c + r * 0.3, c - r * 0.34), r * 0.125)                 # the sun beside the peak
    pygame.draw.circle(big, pale, (c + r * 0.29, c - r * 0.35), r * 0.105)
    foot = c + r * 0.2
    for dx, height, half, tone in ((-0.3, 0.42, 0.3, dark), (0.32, 0.34, 0.28, dark), (0.0, 0.72, 0.4, deep)):
        outline = ((dx - half, 0.0), (dx - half * 0.35, 0.52), (dx - half * 0.18, 0.5), (dx, 1.0),
                   (dx + half * 0.28, 0.46), (dx + half * 0.4, 0.5), (dx + half, 0.0))
        pts = [(c + px * r, foot - up * height * r) for px, up in outline]
        pygame.draw.polygon(big, tone, pts)
        pygame.draw.lines(big, pale, False, pts[:4], max(1, round(r * 0.016)))
    for row in range(3):                                              # the river in three carved waves
        down = 0.31 + 0.11 * row
        half = math.sqrt(max(0.0, 0.64 ** 2 - down ** 2))
        wave = [(c + x * r, c + r * down + math.sin(x * 21 + row * 1.6) * r * 0.026)
                for x in np.linspace(-half, half, 60)]
        pygame.draw.lines(big, pale, False, [(x, y + r * 0.012) for x, y in wave], max(1, round(r * 0.024)))
        pygame.draw.lines(big, deep, False, wave, max(1, round(r * 0.026)))
    seal = pygame.transform.smoothscale(big, (size // k, size // k))
    n = seal.get_width()                                              # polished: lit from the upper left, cloudy
    ys, xs = np.mgrid[0:n, 0:n]
    u, v = (xs - n / 2) / radius, (ys - n / 2) / radius
    light = 1.04 - 0.2 * (u + v) / 1.4 + 0.26 * np.exp(-((u + 0.42) ** 2 + (v + 0.5) ** 2) * 9)
    light += 0.05 * np.sin(u * 7 + 3 * np.sin(v * 5)) * np.sin(v * 6 + 2 * np.sin(u * 4))
    rgb = pygame.surfarray.pixels3d(seal)
    rgb[:] = np.clip(rgb * light.T[..., None], 0, 255).astype(np.uint8)
    del rgb
    return seal


def break_seal(seal: pygame.Surface, count: int, reach: float, seed: int = 9) -> tuple[list[Shard], pygame.Surface]:
    """Break the seal into ``count`` shards (in landing order) and light its seams gold, where it is mended."""
    n = seal.get_width()
    radius = n / 2 - 1
    rng = np.random.default_rng(seed)
    ys, xs = np.mgrid[0:n, 0:n].astype(np.float32)
    inside = np.hypot(xs - n / 2, ys - n / 2) <= radius + 1
    angle, dist = rng.uniform(0, math.tau, count), np.sqrt(rng.random(count)) * radius
    sites = np.stack([n / 2 + np.cos(angle) * dist, n / 2 + np.sin(angle) * dist], axis=1)

    def nearest() -> tuple[np.ndarray, np.ndarray]:
        """For every pixel the closest site, and how much further the next one is."""
        away = np.stack([np.hypot(xs - x, ys - y) for x, y in sites])
        closest = np.partition(away, 1, axis=0)
        return away.argmin(axis=0), closest[1] - closest[0]

    for _ in range(2):                                                # even the pieces out a little
        owner, _ = nearest()
        for i in range(count):
            mine = inside & (owner == i)
            if mine.any():
                sites[i] = 0.5 * sites[i] + 0.5 * np.array([xs[mine].mean(), ys[mine].mean()])
    owner, gap = nearest()
    # the rim first, round and round towards the middle; the piece nearest the middle lands last
    far = np.hypot(sites[:, 0] - n / 2, sites[:, 1] - n / 2) / radius
    turn = np.arctan2(sites[:, 1] - n / 2, sites[:, 0] - n / 2)
    order = sorted(range(count), key=lambda i: (-round(far[i] * 2.4), turn[i]))
    order.append(order.pop(order.index(int(far.argmin()))))
    rgb, alpha = pygame.surfarray.array3d(seal), pygame.surfarray.array_alpha(seal)
    edge = np.clip(gap / max(1.0, radius * 0.035), 0, 1)
    shards = []
    for i in order:
        mask = inside & (owner == i)
        x0, x1 = int(xs[mask].min()), int(xs[mask].max()) + 1
        y0, y1 = int(ys[mask].min()), int(ys[mask].max()) + 1
        sprite = pygame.Surface((x1 - x0, y1 - y0), pygame.SRCALPHA)
        part = rgb[x0:x1, y0:y1] * (0.62 + 0.38 * edge.T[x0:x1, y0:y1, None])
        pygame.surfarray.blit_array(sprite, part.astype(np.uint8))
        pixels = pygame.surfarray.pixels_alpha(sprite)
        pixels[:] = np.where(mask.T[x0:x1, y0:y1], alpha[x0:x1, y0:y1], 0)
        del pixels
        a = float(rng.uniform(0, math.tau))
        shards.append(Shard(sprite, ((x0 + x1) / 2 - n / 2, (y0 + y1) / 2 - n / 2),
                            (math.cos(a) * reach, math.sin(a) * reach * 0.75),
                            float(rng.uniform(200, 620) * rng.choice((-1, 1))), float(rng.uniform(0.8, 1.9))))
    glow = np.where(inside, np.clip(1 - gap / max(1.0, radius * 0.03), 0, 1), 0)[..., None]
    seams = pygame.surfarray.make_surface((np.array(GOLD_LIGHT, np.float32) * glow).astype(np.uint8).swapaxes(0, 1))
    return shards, seams


# ------------------------------------------------------------------ the ending
class Ending:
    """Draws the ending at any moment; what it needs is painted once, when it is made."""

    def __init__(self, detail: int, cfg: EndingConfig, life: BackdropConfig, figures: FigureDrawer):
        self.d, self.cfg, self.life, self.figures = detail, cfg, life, figures
        self.cues = Cues.of(cfg)
        self.size = (WIDTH * detail, HEIGHT * detail)
        self.people = FigureDrawer(detail, VILLAGERS)
        self.seal = paint_seal(round(SEAL[2] * detail))
        self.shards, self.seams = break_seal(self.seal, max(2, cfg.shards), 200.0 * detail)
        self.night = self._summit("night")
        self.dawn = self._summit("outdoor").still()
        self.morning, self.by_day = self._village("outdoor", lit=False)
        self.evening, self.by_night = self._village("night", lit=True)
        self.grey = pygame.transform.grayscale(self.morning.still())
        self.grey.fill((104, 112, 134), special_flags=pygame.BLEND_RGB_MULT)
        self._lights: dict[tuple[int, int, Colour], pygame.Surface] = {}
        self._layer = pygame.Surface(self.size)
        self._fade = soft_light(2 * WIDTH, 3 * HEIGHT, (255, 255, 255))

    # -------------------------------------------------------------- painting
    def _scene(self, theme: str, seed: int, backdrop: str = "mountains") -> Scene:
        return backdrop_scene(theme, self.size, seed, self.d, replace(self.life, volcano_chance=0.0), backdrop)

    def _summit(self, theme: str) -> Scene:
        """The summit's temple court, with a floor of snowy stone."""
        scene, d = self._scene(theme, 12, "great-temple"), self.d
        tiles, art, rng = pygame.Surface(self.size, pygame.SRCALPHA), TileArt("night", d), random.Random(4)
        floor = round(GROUND * d)
        for x in range(0, self.size[0], art.t):
            for y in range(floor, self.size[1], art.t):
                tiles.blit(art.stone(rng.randrange(TileArt.VARIANTS)), (x, y))
            _cap(tiles, art.p, x, floor, art.t, d, rng)
        scene.tiles = tiles
        return scene

    def _village(self, theme: str, lit: bool) -> tuple[Scene, Places]:
        scene = self._scene(theme, 21)
        land = scene.layers.land
        assert land is not None                                       # the open-air themes all have one
        places = paint_village(land, PALETTES[theme], random.Random(5), self.d, lit)
        return scene, places

    def warm(self, budget: float) -> bool:
        """Prepare the villagers for up to ``budget`` seconds; True once all are ready."""
        return self.people.warm(budget)

    # --------------------------------------------------------------- drawing
    def draw(self, frame: pygame.Surface, time: float) -> None:
        if time < self.cues.village:
            self._draw_summit(frame, time)
        else:
            self._draw_village(frame, time)

    def _u(self, v: float) -> int:
        return round(v * self.d)

    def _glow(self, target: pygame.Surface, x: float, y: float, rx: float, ry: float, colour: Colour,
              strength: float = 1.0) -> None:
        """A soft light at (x, y) units, added to what is there; its strength goes in sixteen steps."""
        level = max(0, min(16, round(strength * 16)))
        if not level:
            return
        size = (max(2, 2 * self._u(rx)), max(2, 2 * self._u(ry)))
        key = (*size, _scaled(colour, level / 16))
        if key not in self._lights:
            if len(self._lights) > 300:
                self._lights.clear()
            small = soft_light(max(2, size[0] // SOFT_SHRINK), max(2, size[1] // SOFT_SHRINK), key[2])
            self._lights[key] = pygame.transform.smoothscale(small, size)
        target.blit(self._lights[key], (round(x * self.d - size[0] / 2), round(y * self.d - size[1] / 2)),
                    special_flags=pygame.BLEND_RGB_ADD)

    def _spark(self, target: pygame.Surface, x: float, y: float, size: int, colour: Colour) -> None:
        """A dot of light at (x, y) units."""
        target.fill(colour, (self._u(x), self._u(y), size, size), special_flags=pygame.BLEND_RGB_ADD)

    def _blend(self, frame: pygame.Surface, share: float, draw) -> None:
        """Draw another picture over the frame, ``share`` opaque."""
        if share <= 0:
            return
        self._layer.set_alpha(None)
        draw(self._layer)
        self._layer.set_alpha(round(255 * min(1.0, share)))
        frame.blit(self._layer, (0, 0))
        self._layer.set_alpha(None)

    def _backdrop(self, target: pygame.Surface, scene: Scene, time: float) -> None:
        if self.life.animate:
            scene.draw(target, time)
        else:
            target.blit(scene.still(), (0, 0))

    # ------------------------------------------------------------ the summit
    def _draw_summit(self, frame: pygame.Surface, time: float) -> None:
        cues, d = self.cues, self.d
        cx, cy, radius = SEAL
        since = time - cues.whole
        day = ease(since / max(0.1, self.cfg.dawn_time * 0.6))
        if day < 1:
            self._backdrop(frame, self.night, time)
        self._blend(frame, day, lambda layer: layer.blit(self.dawn, (0, 0)))
        share = sum(at <= time for at in cues.landings) / len(cues.landings)
        if since > 0:
            self._rays(frame, cx, cy, time, min(1.0, since / 1.2))
        self._glow(frame, cx, cy, radius * 2.6, radius * 2.4, (44, 150, 108),
                   0.15 + 0.6 * share + 0.06 * math.sin(time * 2.2))
        self._glow(frame, cx, GROUND + 2, 70, 10, (50, 160, 116), 0.1 + 0.7 * share)     # light on the snow
        self._warden(frame, since)
        pose = Pose("raise" if time > 1.4 else "stand", int(time / 0.32) % 4)
        self.figures.blit(frame, "mei", pose, cx * d, GROUND * d)
        if since < 0:
            pygame.draw.circle(frame, (46, 120, 96), (cx * d, cy * d), round((radius + 1.2) * d), max(1, d // 2))
            self._gathering(frame, time)
        else:
            self._whole(frame, time, since)

    def _warden(self, frame: pygame.Surface, since: float) -> None:
        """The fallen Warden; when the seal is whole he dissolves into petals of light."""
        d, x = self.d, 252.0
        fade = 1.0 if since < 0.6 else max(0.0, 1 - (since - 0.6) / 1.8)
        if fade > 0:
            sprite, (ax, ay) = self.figures.figure("warden", Pose("down", 0, -1))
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
                self._spark(frame, px + vx * age + math.sin(age * 2 + phase) * 4, py - vy * age, size,
                            _scaled(colour, 1 - age / 3.2))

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
                self._spark(frame, (cx + gx) / d, (cy + gy) / d, max(1, round(d * (1.5 - 0.2 * k))),
                            _scaled(JADE_LIGHT, 0.7 - 0.1 * k))
            gx, gy = self._flight(shard, left)
            turned = pygame.transform.rotate(shard.sprite, shard.spin * (left / FLIGHT) ** 1.6)
            frame.blit(turned, (round(cx + gx - turned.get_width() / 2), round(cy + gy - turned.get_height() / 2)))
        for shard, at in arrivals:
            if 0 <= time - at < 0.35:                                 # a glint where one has just locked in
                self._glow(frame, SEAL[0] + shard.home[0] / d, SEAL[1] + shard.home[1] / d, 12, 12, JADE_LIGHT,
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
                self._layer.fill((0, 0, 0))
                pygame.draw.circle(self._layer, _scaled(JADE_LIGHT if k % 2 == 0 else GOLD_LIGHT, fade),
                                   (cx * d, cy * d), (radius + 190 * age ** 0.8) * d, max(1, round(4 * d * fade)))
                frame.blit(self._layer, (0, 0), special_flags=pygame.BLEND_RGB_ADD)
        rng = random.Random(31)                                       # motes rising off the jade
        for _ in range(40):
            rate, phase, px = rng.uniform(0.2, 0.45), rng.random(), rng.uniform(-1, 1)
            rise = (phase + since * rate) % 1.0
            self._spark(frame, cx + px * (radius + 14) + math.sin(since * 1.5 + phase * 9) * 4,
                        cy + radius + 12 - rise * 110, max(1, d // 2),
                        _scaled(JADE_LIGHT, math.sin(math.pi * rise) * min(1.0, since)))
        flash = max(0.0, 1 - since / 0.7) ** 2
        flood = ease((since - self.cfg.dawn_time + 1.1) / 1.0)        # at the end the light fills the picture
        self._lighten(frame, max(flash, flood))

    @staticmethod
    def _lighten(frame: pygame.Surface, share: float) -> None:
        white = round(255 * max(0.0, min(1.0, share)))
        if white:
            frame.fill((white, white, white), special_flags=pygame.BLEND_RGB_ADD)

    def _rays(self, frame: pygame.Surface, cx: float, cy: float, time: float, strength: float) -> None:
        """Beams of light turning slowly behind the seal: drawn small, softened, and dying away outwards."""
        w, h = WIDTH, HEIGHT
        small = pygame.Surface((w, h))
        colour = _scaled((110, 130, 88), strength)
        for i in range(14):
            a, half = time * 0.12 + i * math.tau / 14, 0.07 + 0.03 * math.sin(i * 2.4)
            edges = [(cx + math.cos(b) * 300, cy + math.sin(b) * 300) for b in (a - half, a + half)]
            pygame.draw.polygon(small, colour if i % 2 else _scaled(colour, 0.6), [(cx, cy), *edges])
        small.blit(self._fade, (cx - w, cy - 1.5 * h), special_flags=pygame.BLEND_RGB_MULT)
        soft = pygame.transform.smoothscale(pygame.transform.smoothscale(small, (w // 4, h // 4)), (w, h))
        frame.blit(pygame.transform.smoothscale(soft, self.size), (0, 0), special_flags=pygame.BLEND_RGB_ADD)

    # ----------------------------------------------------------- the village
    def _draw_village(self, frame: pygame.Surface, time: float) -> None:
        cues, (w, h) = self.cues, self.size
        reach = (time - cues.sweep) / max(0.1, self.cfg.sweep_time)
        if reach > 0:
            dusk = ease((time - cues.evening) / max(0.1, self.cfg.dusk_time))
            if dusk < 1:
                self._alive(frame, "outdoor", time, 0.0)
                self._blend(frame, dusk, lambda layer: self._alive(layer, "night", time, dusk))
            else:
                self._alive(frame, "night", time, 1.0)
            if time > cues.night:
                self._fireworks(frame, time - cues.night)
        if reach < 1:                                                 # still grey where the light has not come
            edge = round(w * max(0.0, reach))
            frame.blit(self.grey, (edge, 0), (edge, 0, w - edge, h))
            if reach > 0:
                self._glow(frame, edge / self.d, HEIGHT * 0.5, 42, 210, (120, 220, 170))
                self._glow(frame, edge / self.d, HEIGHT * 0.5, 12, 260, (220, 255, 230))
        self._lighten(frame, 1 - ease((time - cues.village) / 1.2))   # out of the seal's light

    def _alive(self, target: pygame.Surface, theme: str, time: float, lamps: float) -> None:
        """The village full of life; ``lamps`` is how brightly the lanterns burn."""
        scene, places = (self.evening, self.by_night) if theme == "night" else (self.morning, self.by_day)
        d, p = self.d, PALETTES[theme]
        col = daylight(p)
        since = time - self.cues.sweep
        self._backdrop(target, scene, time)
        bx, by = places.beacon
        self._glow(target, bx, by, 16, 16, JADE_LIGHT, 0.6 + 0.2 * math.sin(time * 2))     # the seal, on the peak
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
        shadow = pygame.Surface((self._u(width), self._u(2.4)), pygame.SRCALPHA)
        pygame.draw.ellipse(shadow, (20, 14, 30, 60), shadow.get_rect())
        target.blit(shadow, (self._u(x - width / 2), self._u(y - 1.2)))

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
                self._glow(target, x, y, 9, 9, (190, 84, 34),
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
                        (self._u(x), self._u(y0 + fall * (STREET + 6 - y0)), size, max(1, d // 2)))

    def _lights_afloat(self, target: pygame.Surface, time: float, lamps: float) -> None:
        """Little lamps floating down the river, and paper lanterns rising into the evening."""
        rng, d = random.Random(17), self.d
        for _ in range(15):
            x = (rng.uniform(0, WIDTH) - time * rng.uniform(1.5, 3)) % (WIDTH + 20) - 10
            y = rng.uniform(181, 197)
            self._glow(target, x, y, 8, 4.5, (200, 120, 50), lamps * (0.7 + 0.2 * math.sin(time * 4 + y)))
            pygame.draw.polygon(target, (250, 150, 160), [(px * d, py * d) for px, py in (
                (x - 2, y), (x + 2, y), (x + 1.2, y + 1.2), (x - 1.2, y + 1.2))])
            pygame.draw.rect(target, (255, 236, 170), ((x - 0.4) * d, (y - 1.2) * d, 0.9 * d, 1.3 * d))
        for _ in range(16):
            rate, phase, x0 = rng.uniform(0.018, 0.034), rng.random(), rng.uniform(10, WIDTH - 10)
            rise = (phase + time * rate) % 1.0
            size = 2.6 - 1.5 * rise
            x, y = x0 + math.sin(time * 0.4 + phase * 9) * 5 + rise * 14, 108 - rise * 124
            self._glow(target, x, y, 7, 7, (190, 100, 36), lamps * 0.85 * min(1.0, rise * 12))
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
            self._glow(target, x, y, 52, 52, _scaled(colour, 0.4), max(0.0, 1 - age / 0.6))
            for j in range(SPARKS):
                a, pace = j * math.tau / SPARKS + rng.uniform(-0.06, 0.06), rng.uniform(0.82, 1.0)
                inner = j % 3 == 0
                for trail in range(4):
                    then = age - trail * 0.05
                    if then <= 0:
                        continue
                    far = size * pace * (0.55 if inner else 1.0) * (1 - math.exp(-3.4 * then))
                    self._spark(target, x + math.cos(a) * far, y + math.sin(a) * far + 7 * then * then,
                                max(1, round(d * (1.2 - 0.24 * trail))),
                                _scaled(heart if inner else colour, fade * (1 - 0.24 * trail)))
