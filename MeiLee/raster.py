"""Turning lit vector shapes into crisp pixel art.

Figures are built from three kinds of shape (tapered capsules for limbs,
ellipses, polygons for cloth and armour), each made of a *material*: a ramp
of four tones from deep shadow to highlight. Shapes are rasterised at
:data:`SUPERSAMPLE` times the final resolution with simple 3D lighting (a
capsule is shaded like a cylinder, an ellipse like a sphere, a polygon like
a pillow), then reduced to pixels:

1. a pixel is opaque when at least half of its samples are covered;
2. it takes the material most of its samples show, and their mean light;
3. the light is quantised to one of the material's four tones;
4. where a body part meets a part drawn in front of it, the part behind
   gets one tone darker (a contact shadow that keeps limbs readable);
5. a one-pixel outline is added outside the silhouette, in a very dark shade
   of the material it borders.

Coordinates are figure units with the origin at the feet, y down;
``detail`` pixels make one unit, and outlines and contact shadows grow with
it so a sprite keeps its look at any size.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np
import pygame

SUPERSAMPLE = 6                         # samples per pixel edge at detail 1; fewer at higher detail
LIGHT = np.array([0.42, -0.72, 0.55]) / np.linalg.norm([0.42, -0.72, 0.55])   # from the front, above
AMBIENT = 0.16
TONE_STEPS = (0.30, 0.54, 0.80)        # light levels that separate the four tones
OCCLUSION_GAP = 2                       # layers this far apart cast a contact shadow
OUTLINE_DARKEN = 0.42

Colour = tuple[int, int, int]
Point = tuple[float, float]
RGB_MASKS = (0xFF0000, 0xFF00, 0xFF, 0)  # 32 bits a pixel, none of them for transparency


def opaque(size: tuple[int, int]) -> pygame.Surface:
    """A picture without transparency, the same on every computer.

    A plain ``pygame.Surface(size)`` takes the window's format, and on a Mac that has an alpha channel. Blending
    a layer onto it leaves that at nought, and a figure drawn over such pixels lands as a filled box.
    """
    return pygame.Surface(size, 0, 32, RGB_MASKS)


def soft_light(width: int, height: int, colour: Colour) -> pygame.Surface:
    """A glow for additive blending that dies away to nothing inside its own edges."""
    ys, xs = np.mgrid[0:height, 0:width]
    r2 = ((xs - width / 2) / (width / 2)) ** 2 + ((ys - height / 2) / (height / 2)) ** 2
    rgb = (np.array(colour, np.float32) * (np.clip(1 - r2, 0, 1) ** 2 * np.exp(-1.6 * r2))[..., None]).astype(np.uint8)
    return pygame.surfarray.make_surface(rgb.swapaxes(0, 1))


@dataclass(frozen=True, slots=True)
class Material:
    """Four tones, darkest first; emissive materials glow at full tone."""

    ramp: tuple[Colour, Colour, Colour, Colour]
    emissive: bool = False
    shine: float = 0.0          # added to the light: polished metal catches more highlight


def ramp(base: Colour, shadow: float = 0.55, deep: float = 0.32, light: float = 1.32,
         hue_shift: Colour = (0, 0, 0)) -> tuple[Colour, Colour, Colour, Colour]:
    """A four-tone ramp around ``base``; shadows lean towards ``hue_shift``."""
    def scale(f: float, shift: float) -> Colour:
        return tuple(max(0, min(255, round(c * f + s * shift))) for c, s in zip(base, hue_shift, strict=True))  # type: ignore[return-value]
    return scale(deep, 1.0), scale(shadow, 0.6), base, scale(light, -0.3)


class Canvas:
    """Collects lit shapes at high resolution and reduces them to a sprite."""

    def __init__(self, width: int, height: int, anchor: tuple[int, int], materials: dict[str, Material],
                 detail: int = 1) -> None:
        self.detail = detail
        self.samples = max(2, math.ceil(SUPERSAMPLE / detail))
        self.width, self.height = width * detail, height * detail       # pixels
        self.anchor = anchor                                            # units
        self.names = list(materials)
        self.materials = [materials[n] for n in self.names]
        self.index = {n: i for i, n in enumerate(self.names)}
        self.rate = detail * self.samples                               # samples per unit
        shape = (self.height * self.samples, self.width * self.samples)
        self.mat = np.full(shape, -1, np.int16)
        self.light = np.zeros(shape, np.float32)
        self.layer = np.full(shape, -1, np.int16)
        self._pixels: list[tuple[Point, str, int]] = []

    # ------------------------------------------------------------ sampling
    def _grid(self, x0: float, y0: float, x1: float, y1: float) -> tuple:
        """Sample positions (figure units) covering a box, and the slices they occupy."""
        ax, ay, rate = self.anchor[0], self.anchor[1], self.rate
        j0 = max(0, math.floor((x0 + ax) * rate))
        j1 = min(self.width * self.samples, math.ceil((x1 + ax) * rate))
        i0 = max(0, math.floor((y0 + ay) * rate))
        i1 = min(self.height * self.samples, math.ceil((y1 + ay) * rate))
        if j1 <= j0 or i1 <= i0:
            return None
        xs = (np.arange(j0, j1) + 0.5) / rate - ax
        ys = (np.arange(i0, i1) + 0.5) / rate - ay
        x, y = np.meshgrid(xs, ys)
        return (slice(i0, i1), slice(j0, j1)), x, y

    def _put(self, where: tuple[slice, slice], inside: np.ndarray, light: np.ndarray, material: str, layer: int,
             dim: float) -> None:
        mat = self.materials[self.index[material]]
        value = np.ones_like(light) if mat.emissive else (AMBIENT + (1 - AMBIENT) * light) * dim
        self.mat[where][inside] = self.index[material]
        self.light[where][inside] = value[inside]
        self.layer[where][inside] = layer

    @staticmethod
    def _lambert(nx: np.ndarray, ny: np.ndarray) -> np.ndarray:
        nz = np.sqrt(np.clip(1 - nx * nx - ny * ny, 0, 1))
        return np.clip(nx * LIGHT[0] + ny * LIGHT[1] + nz * LIGHT[2], 0, 1)

    # -------------------------------------------------------------- shapes
    def capsule(self, a: Point, b: Point, ra: float, rb: float, material: str, layer: int,
                dim: float = 1.0) -> None:
        """A limb: a capsule from ``a`` (radius ``ra``) to ``b`` (radius ``rb``), lit like a cylinder."""
        r = max(ra, rb)
        grid = self._grid(min(a[0], b[0]) - r, min(a[1], b[1]) - r, max(a[0], b[0]) + r, max(a[1], b[1]) + r)
        if grid is None:
            return
        where, x, y = grid
        dx, dy = b[0] - a[0], b[1] - a[1]
        length2 = dx * dx + dy * dy or 1e-9
        t = np.clip(((x - a[0]) * dx + (y - a[1]) * dy) / length2, 0, 1)
        ox, oy = x - (a[0] + t * dx), y - (a[1] + t * dy)
        radius = ra + (rb - ra) * t
        inside = ox * ox + oy * oy <= radius * radius
        self._put(where, inside, self._lambert(ox / radius, oy / radius), material, layer, dim)

    def ellipse(self, centre: Point, rx: float, ry: float, material: str, layer: int, angle: float = 0.0,
                dim: float = 1.0) -> None:
        """An ellipse turned by ``angle`` degrees, lit like a ball."""
        r = max(rx, ry)
        grid = self._grid(centre[0] - r, centre[1] - r, centre[0] + r, centre[1] + r)
        if grid is None:
            return
        where, x, y = grid
        c, s = math.cos(math.radians(angle)), math.sin(math.radians(angle))
        dx, dy = x - centre[0], y - centre[1]
        u, v = (dx * c + dy * s) / rx, (-dx * s + dy * c) / ry
        inside = u * u + v * v <= 1
        self._put(where, inside, self._lambert(u * c - v * s, u * s + v * c), material, layer, dim)

    def polygon(self, points: Sequence[Point], material: str, layer: int, dim: float = 1.0,
                soft: float = 0.75) -> None:
        """A filled polygon, lit like a cushion (``soft`` = how rounded)."""
        xs, ys = [p[0] for p in points], [p[1] for p in points]
        grid = self._grid(min(xs), min(ys), max(xs), max(ys))
        if grid is None:
            return
        where, x, y = grid
        inside = np.zeros(x.shape, bool)
        n = len(points)
        for k in range(n):
            (x1, y1), (x2, y2) = points[k], points[(k + 1) % n]
            if y1 == y2:
                continue
            crosses = (y1 > y) != (y2 > y)
            inside ^= crosses & (x < (x2 - x1) * (y - y1) / (y2 - y1) + x1)
        cx, cy = sum(xs) / n, sum(ys) / n
        ex, ey = max(1e-3, (max(xs) - min(xs)) / 2), max(1e-3, (max(ys) - min(ys)) / 2)
        nx, ny = (x - cx) / ex * soft, (y - cy) / ey * soft
        norm = np.maximum(1.0, np.hypot(nx, ny) / 0.95)
        self._put(where, inside, self._lambert(nx / norm, ny / norm), material, layer, dim)

    def chain(self, points: Sequence[Point], r0: float, r1: float, material: str, layer: int,
              dim: float = 1.0) -> None:
        """Capsules along a path, tapering from ``r0`` to ``r1`` (hair, sashes, tails)."""
        steps = len(points) - 1
        for k in range(steps):
            ra = r0 + (r1 - r0) * k / steps
            rb = r0 + (r1 - r0) * (k + 1) / steps
            self.capsule(points[k], points[k + 1], ra, rb, material, layer, dim)

    def pixel(self, point: Point, material: str, tone: int = 0) -> None:
        """Set one final dot (eyes, glints) after the reduction, half a unit across at high detail."""
        self._pixels.append((point, material, tone))

    # ------------------------------------------------------------- reduce
    def _drawn_on(self, margin: int) -> tuple[int, int, int, int]:
        """The pixel rows and columns (top, bottom, left, right) that hold the figure, with a margin round it."""
        covered = self.mat >= 0
        rows, columns = np.flatnonzero(covered.any(axis=1)), np.flatnonzero(covered.any(axis=0))
        if not len(rows):
            return 0, 1, 0, 1
        s = self.samples
        return (max(0, int(rows[0]) // s - margin), min(self.height, int(rows[-1]) // s + 1 + margin),
                max(0, int(columns[0]) // s - margin), min(self.width, int(columns[-1]) // s + 1 + margin))

    def to_surface(self) -> pygame.Surface:
        """Reduce to a sprite with tones, contact shadows and an outline."""
        s, reach = self.samples, max(1, self.detail // 2)       # reach: outline and contact-shadow thickness, pixels
        top, bottom, left, right = self._drawn_on(reach + 1)
        h, w = bottom - top, right - left

        def blocks(a: np.ndarray) -> np.ndarray:
            return a[top * s:bottom * s, left * s:right * s].reshape(h, s, w, s).swapaxes(1, 2).reshape(h, w, s * s)

        mat, light, layer = blocks(self.mat), blocks(self.light), blocks(self.layer)
        covered = mat >= 0
        opaque = covered.mean(axis=2) >= 0.5
        counts = np.stack([(mat == i).sum(axis=2) for i in range(len(self.materials))], axis=-1)
        chosen = counts.argmax(axis=-1)
        same = mat == chosen[..., None]
        level = (light * same).sum(axis=2) / np.maximum(same.sum(axis=2), 1)
        front = np.where(same, layer, -1).max(axis=2)
        shine = np.array([m.shine for m in self.materials], np.float32)
        tone = np.digitize(level + shine[chosen], TONE_STEPS)
        for i, m in enumerate(self.materials):
            if m.emissive:
                tone[chosen == i] = 3

        # contact shadows: darker where a part drawn well in front touches this one
        shadow = np.zeros((h, w), bool)
        steps = [(dy * k, dx * k) for k in range(1, reach + 1) for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1))]
        for dy, dx in steps:
            nb_front = np.full((h, w), -1, np.int16)
            nb_opaque = np.zeros((h, w), bool)
            ys, yd = slice(max(0, dy), h + min(0, dy)), slice(max(0, -dy), h + min(0, -dy))
            xs, xd = slice(max(0, dx), w + min(0, dx)), slice(max(0, -dx), w + min(0, -dx))
            nb_front[yd, xd] = front[ys, xs]
            nb_opaque[yd, xd] = opaque[ys, xs]
            shadow |= opaque & nb_opaque & (nb_front - front >= OCCLUSION_GAP)
        emissive = np.isin(chosen, [i for i, m in enumerate(self.materials) if m.emissive])
        tone = np.where(shadow & ~emissive, np.maximum(tone - 1, 0), tone)

        rgba = np.zeros((h, w, 4), np.uint8)
        palette = np.array([m.ramp for m in self.materials], np.uint8)      # (materials, 4, 3)
        rgba[..., :3] = palette[chosen, tone]
        rgba[..., 3] = np.where(opaque, 255, 0)

        # outline: transparent pixels next to the figure, in a deep shade of the neighbour
        filled, owner = opaque.copy(), chosen.copy()
        for _ in range(reach):
            grown, grown_owner = filled.copy(), owner.copy()
            for dy, dx in ((0, -1), (0, 1), (-1, 0), (1, 0)):
                ys, yd = slice(max(0, dy), h + min(0, dy)), slice(max(0, -dy), h + min(0, -dy))
                xs, xd = slice(max(0, dx), w + min(0, dx)), slice(max(0, -dx), w + min(0, -dx))
                target = np.zeros((h, w), bool)
                target[yd, xd] = filled[ys, xs]
                target &= ~grown
                source = np.zeros((h, w), np.intp)
                source[yd, xd] = owner[ys, xs]
                grown_owner[target] = source[target]
                grown |= target
            ring = grown & ~filled
            dark = (palette[grown_owner, 0].astype(np.float32) * OUTLINE_DARKEN).astype(np.uint8)
            rgba[ring, :3] = dark[ring]
            rgba[ring, 3] = 255
            filled, owner = grown, grown_owner
        picture = np.zeros((self.height, self.width, 4), np.uint8)
        picture[top:bottom, left:right] = rgba
        dot = max(1, self.detail // 2)
        for (x, y), material, t in self._pixels:
            px = math.floor((x + self.anchor[0]) * self.detail)
            py = math.floor((y + self.anchor[1]) * self.detail)
            if 0 <= px < self.width - dot and 0 <= py < self.height - dot:
                picture[py:py + dot, px:px + dot, :3] = palette[self.index[material], t]
                picture[py:py + dot, px:px + dot, 3] = 255
        return pygame.image.frombytes(picture.tobytes(), (self.width, self.height), "RGBA")
