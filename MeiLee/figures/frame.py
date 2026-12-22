"""What every figure is drawn with: a place on the body to measure from, limbs, fists, cloth and fur."""

from __future__ import annotations

import math
from dataclasses import dataclass

from ..poses import Joints, Point, add, lerp
from ..raster import Canvas

FAR = 0.74                   # light on the far arm and leg


def unit(v: Point) -> Point:
    length = math.hypot(*v) or 1.0
    return v[0] / length, v[1] / length


def sub(p: Point, q: Point) -> Point:
    return p[0] - q[0], p[1] - q[1]


@dataclass(frozen=True, slots=True)
class Frame:
    """A local frame: ``at(forward, upward)`` gives a point in figure pixels."""

    origin: Point
    up: Point

    @property
    def forward(self) -> Point:
        return -self.up[1], self.up[0]

    @property
    def angle(self) -> float:
        f = self.forward
        return math.degrees(math.atan2(f[1], f[0]))

    def at(self, forward: float, upward: float) -> Point:
        f = self.forward
        return (self.origin[0] + f[0] * forward + self.up[0] * upward,
                self.origin[1] + f[1] * forward + self.up[1] * upward)


def frames(j: Joints) -> tuple[Frame, Frame, Frame]:
    """Pelvis, chest and head frames."""
    up = unit(sub(j.chest, j.pelvis))
    head_up = unit(sub(j.head, j.neck))
    return Frame(j.pelvis, up), Frame(j.chest, up), Frame(j.head, head_up)


def leg(cv: Canvas, j: Joints, i: int, layer: int, dim: float, upper: tuple[str, float, float],
        lower: tuple[str, float, float], shoe: tuple[str, float, float]) -> None:
    cv.capsule(j.hips[i], j.knees[i], upper[1], upper[2], upper[0], layer, dim)
    cv.capsule(j.knees[i], j.ankles[i], lower[1], lower[2], lower[0], layer, dim)
    heel = add(j.ankles[i], sub(j.ankles[i], j.toes[i]), 0.22)
    cv.capsule(heel, j.toes[i], shoe[1], shoe[2], shoe[0], layer, dim)


def fist_at(j: Joints, i: int, out: float = 0.7) -> Point:
    return add(j.wrists[i], unit(sub(j.wrists[i], j.elbows[i])), out)


def flap(j: Joints, i: int, reach: float, follow: float = 0.5) -> tuple[Point, Point, Point]:
    """Where a skirt or tabard hanging in front of thigh ``i`` ends: (centre, front, back unit)."""
    hang = unit(lerp((0.0, 1.0), unit(sub(j.knees[i], j.hips[i])), follow))
    bottom = add(j.hips[i], hang, reach)
    return bottom, (hang[1], -hang[0]), hang


def fur(cv: Canvas, points: list[Point], radius: float, layer: int, dim: float = 1.0) -> None:
    """A fluffy trim: overlapping tufts along a line of points."""
    for k, pt in enumerate(points):
        cv.ellipse(pt, radius * (1.0 if k % 2 else 0.8), radius * (0.9 if k % 2 else 1.05), "fur", layer, dim=dim)


def tube(cv: Canvas, spine: list[Point], girth: list[float], layer: int, bare: int = 0) -> list[Point]:
    """Red silk with a gold belly (not on the last ``bare`` stretches), scales with jade studs and a fur ridge;
    returns the skyward normals."""
    n = len(spine)
    ups: list[Point] = []                                     # the side of the tube facing the sky
    for k in range(n):
        d = unit(sub(spine[min(n - 1, k + 1)], spine[max(0, k - 1)]))       # runs backwards (towards the tail)
        up = (d[1], -d[0])
        ups.append(up if up[1] <= 0 else (-up[0], -up[1]))   # the normal pointing up the screen
    for k in range(n - 1):
        cv.capsule(spine[k], spine[k + 1], girth[k], girth[k + 1], "silk", layer)
        if k >= n - 1 - bare:
            continue
        lo_a, lo_b = add(spine[k], ups[k], -0.55 * girth[k]), add(spine[k + 1], ups[k + 1], -0.55 * girth[k + 1])
        cv.capsule(lo_a, lo_b, 0.42 * girth[k], 0.42 * girth[k + 1], "gold", layer + 1)        # belly
    for k in range(2, n - 2, 2):                                                           # scales
        r = girth[k]
        cv.ellipse(add(spine[k], ups[k], 0.15 * r), 0.55 * r, 0.45 * r, "gold", layer + 2)
        cv.ellipse(add(spine[k], ups[k], 0.25 * r), 0.32 * r, 0.26 * r, "silk", layer + 3)
        if k % 4 == 0:
            cv.ellipse(add(spine[k + 1], ups[k + 1], 0.45 * r), 0.22 * r, 0.22 * r, "jade", layer + 3)
    fur(cv, [add(spine[k], ups[k], 0.9 * girth[k]) for k in range(1, n - 1, 2)], 1.0, layer + 4)
    return ups


def catmull_rom(points: list[Point], samples: int) -> list[Point]:
    """``samples`` points along a smooth curve through ``points`` (ends included)."""
    ext = [points[0], *points, points[-1]]
    out: list[Point] = []
    spans = len(points) - 1
    for k in range(samples):
        u = k / (samples - 1) * spans
        i = min(int(u), spans - 1)
        s = u - i
        p0, p1, p2, p3 = ext[i], ext[i + 1], ext[i + 2], ext[i + 3]
        out.append(tuple(                                                        # type: ignore[arg-type]
            0.5 * (2 * p1[c] + (p2[c] - p0[c]) * s + (2 * p0[c] - 5 * p1[c] + 4 * p2[c] - p3[c]) * s * s
                   + (3 * p1[c] - p0[c] - 3 * p2[c] + p3[c]) * s ** 3) for c in (0, 1)))
    return out
