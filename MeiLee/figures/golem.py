"""The Golem: a hunched brute of mossy stone with a glowing heart-stone; asleep it is a weathered statue."""

from __future__ import annotations

import math

from ..poses import Build, Joints, Rig, add, breathe, lerp, walk_cycle
from ..raster import Canvas, Material
from .frame import FAR, Frame, frames, leg, sub, unit

GOLEM_MATERIALS = {
    "stone": Material(((44, 44, 46), (92, 92, 86), (142, 140, 122), (194, 190, 164))),
    "slab": Material(((26, 26, 30), (56, 56, 58), (92, 92, 88), (132, 130, 118))),
    "moss": Material(((18, 42, 18), (42, 88, 32), (86, 136, 52), (146, 186, 86))),
    "rune": Material(((120, 255, 236),) * 4, emissive=True),
    "core": Material(((220, 255, 250),) * 4, emissive=True),
}
GOLEM_BUILD = Build(head=2.8, neck=0.2, torso=11.0, shoulder=5.5, hip=3.4, thigh=6.6, shin=6.2, ankle=2.0,
                    upper_arm=7.6, forearm=7.6, foot=3.6)


def _golem_arm(cv: Canvas, j: Joints, i: int, layer: int, dim: float) -> None:
    s, e, w = j.shoulders[i], j.elbows[i], j.wrists[i]
    cv.capsule(s, e, 2.4, 2.0, "stone", layer, dim)
    cv.capsule(e, w, 2.2, 2.9, "stone", layer, dim)
    cv.capsule(lerp(e, w, 0.42), lerp(e, w, 0.5), 2.6, 2.6, "slab", layer, dim)
    direction = unit(sub(w, e))
    fist = add(w, direction, 1.6)
    cv.ellipse(fist, 3.2, 2.8, "stone", layer, dim=dim, angle=math.degrees(math.atan2(direction[1], direction[0])))
    cv.capsule(add(fist, direction, 1.2), add(add(fist, direction, 1.2), (direction[1], -direction[0]), 1.6),
               0.3, 0.3, "slab", layer, dim)


def draw_golem(cv: Canvas, j: Joints, rig: Rig, b: Build) -> None:
    p, t, h = frames(j)
    stone_leg = (("stone", 2.8, 2.4), ("stone", 2.6, 2.2), ("slab", 2.0, 1.7))
    _golem_arm(cv, j, 1, 8, FAR)
    cv.ellipse(add(j.shoulders[1], t.up, 1.4), 3.4, 3.0, "stone", 8, dim=FAR, angle=t.angle)
    leg(cv, j, 1, 10, FAR, *stone_leg)
    body = [t.at(-4.4, 0.4), t.at(-3.0, 3.2), t.at(0.4, 3.8), t.at(3.6, 2.6), t.at(5.4, -0.6), t.at(4.6, -4.0),
            p.at(2.8, 2.4), p.at(2.6, -0.6), p.at(-2.6, -0.6), p.at(-3.6, 3.6), t.at(-5.0, -2.6)]
    cv.polygon(body, "stone", 20, soft=0.9)
    cv.capsule(t.at(-4.2, -1.2), t.at(2.0, -2.2), 0.32, 0.32, "slab", 21)
    cv.capsule(t.at(-3.4, -4.6), p.at(1.8, 2.8), 0.3, 0.3, "slab", 21)
    cv.capsule(t.at(-0.6, 3.4), t.at(-1.8, 0.6), 0.3, 0.3, "slab", 21)
    cv.ellipse(t.at(-2.0, 3.0), 2.8, 1.3, "moss", 21, angle=t.angle)
    for k, (x, length) in enumerate(((-3.6, 2.8), (-2.4, 2.0), (-1.0, 1.3))):
        cv.capsule(t.at(x, 2.6), t.at(x - 0.2, 2.6 - length), 0.45 - k * 0.05, 0.3, "moss", 21)
    core = t.at(4.3, -1.3)
    for end in (t.at(5.0, 0.4), t.at(4.0, -3.4), t.at(2.6, -0.6)):
        cv.capsule(core, end, 0.3, 0.25, "rune", 22)
    cv.ellipse(core, 1.2, 1.2, "core", 22)
    leg(cv, j, 0, 30, 1.0, *stone_leg)
    cv.polygon([p.at(-2.6, 1.6), p.at(2.8, 1.4), p.at(2.4, -2.0), p.at(-2.2, -1.8)], "slab", 32)
    shoulder = add(j.shoulders[0], t.up, 1.4)
    cv.ellipse(shoulder, 3.9, 3.4, "stone", 36, angle=t.angle)
    cv.capsule(add(shoulder, t.forward, -2.6), add(shoulder, t.forward, 2.2), 0.3, 0.3, "slab", 37)
    cv.capsule(add(add(shoulder, t.forward, 0.8), t.up, -0.4), add(add(shoulder, t.forward, 2.0), t.up, -2.4),
               0.28, 0.25, "rune", 37)
    cv.ellipse(add(shoulder, t.up, 2.0), 2.4, 1.1, "moss", 37, angle=t.angle)
    hd = Frame(t.at(4.2, 2.2), h.up)                 # jutting forward from the top of the chest
    cv.polygon([hd.at(-2.4, 2.2), hd.at(1.4, 2.8), hd.at(3.2, 1.2), hd.at(3.2, -1.6), hd.at(1.0, -2.6),
                hd.at(-2.2, -1.8)], "stone", 38, soft=0.8)
    cv.capsule(hd.at(-1.0, 1.6), hd.at(3.6, 1.2), 0.85, 0.8, "slab", 39)
    cv.capsule(hd.at(1.0, 0.2), hd.at(3.1, 0.1), 0.45, 0.45, "rune", 40)
    cv.ellipse(hd.at(-1.0, 2.5), 1.9, 0.8, "moss", 40, angle=hd.angle)
    _golem_arm(cv, j, 0, 42, 1.0)


GOLEM_STAND = Rig(crouch=0.1, lean=20, head=-10, thigh=(16, -10), knee=(18, 12), shoulder=(8, -4),
                  elbow=(14, 10), flow=0)

#: A guardian at rest: the Golem's own stance, frozen in stone.
GOLEM_STATUE = breathe(GOLEM_STAND, depth=0.03)[0]
GOLEM_MOVES: dict[str, tuple[Rig, ...]] = {
    "stand": breathe(GOLEM_STAND, depth=0.03),
    "statue": (GOLEM_STATUE,),
    "crouch": (Rig(crouch=0.32, lean=34, head=-18, thigh=(62, -34), knee=(70, 40), shoulder=(-36, -50),
                   elbow=(30, 24)),),
    "leap": (Rig(lean=16, head=-12, thigh=(74, 30), knee=(92, 84), foot=(20, 30), shoulder=(118, 94),
                 elbow=(18, 26)),),
    "heave": (Rig(crouch=0.06, lean=-8, head=-4, thigh=(18, -16), knee=(14, 10), shoulder=(168, 158),
                  elbow=(34, 40)),),
    "run": walk_cycle(8, stride=18, knee_lift=28, lean=22, arm=16, elbow=14, bob=0.04, head=-10),
    "windup": (Rig(crouch=0.12, lean=10, head=-6, thigh=(28, -20), knee=(22, 12), shoulder=(-74, 6),
                   elbow=(86, 12)),),
    "strike": (Rig(crouch=0.12, lean=30, head=-16, thigh=(38, -26), knee=(26, 10), shoulder=(84, -8),
                   elbow=(0, 18)),),
    "stagger": (Rig(crouch=0.06, lean=2, head=8, thigh=(-6, 14), knee=(12, 8), shoulder=(30, 52), elbow=(40, 30),
                    tilt=-5),),
    "down": (Rig(thigh=(30, 20), knee=(40, 30), shoulder=(24, 10), elbow=(16, 12), tilt=-86),),
    "fall": (Rig(lean=14, thigh=(16, -6), knee=(22, 16), shoulder=(62, 40), elbow=(30, 30)),),
}


def weathered(materials: dict[str, Material]) -> dict[str, Material]:
    """The same materials as plain weathered stone: grey tones, nothing glowing."""
    def grey(colour: tuple[int, int, int]) -> tuple[int, int, int]:
        v = int(0.30 * colour[0] + 0.55 * colour[1] + 0.15 * colour[2])
        return int(v * 0.95), int(v * 0.95), v

    return {name: Material(tuple(grey(c) for c in m.ramp)) for name, m in materials.items()}  # type: ignore[misc]
