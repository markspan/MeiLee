"""The Dragon Warden's long body: a wave runs to the tail over a second dancer's legs."""

from __future__ import annotations

import math

from ..animation import DANCE_BEATS, DANCE_WAVES, TURN_FRAMES, TURN_STARTS
from ..poses import Build, Joints, Point, Rig, add, lerp
from ..raster import Canvas
from .frame import FAR, fur, sub, tube, unit
from .warden import WARDEN_BUILD

# The festival costume: the front dancer wears the head and a cape, and behind him the
# long body dances on the legs of a second dancer. The body is a figure of its own
# ("warden_body"), drawn just behind the front one, so its wave never stops whatever
# the front dancer does. It is costume only: neither part of the hit box, nor hurt.
DRAGON_LENGTH = 100.0                 # along the body from the front dancer's waist to the tail tip (units)
DRAGON_GIRTH = 6.8                    # tube radius at the front dancer's waist (units)
DRAGON_HIND_GIRTH = 5.4               # tube radius over the second dancer (units)
DRAGON_TIP_GIRTH = 1.4                # tube radius at the tail (units)
DRAGON_SAMPLES = 60                   # points along the spine: more is smoother
DRAGON_HIND = 0.35                    # where along the body (0-1) the second dancer is
DRAGON_WAVES = 1.7                    # waves along the body at any moment
TURN_LAG = 1.1                        # how far the tail lags behind the front in a turn (shares of one)
TURN_BEATS = 9.0                      # beats of the dance that go by in a turn
DRAGON_SWELL = 4.2                    # height of the wave over the second dancer (units)


def dragon_girth(share: float) -> float:
    """Tube radius at ``share`` of the way from the waist (0) to the tail tip (1)."""
    if share < DRAGON_HIND:
        return DRAGON_GIRTH + (DRAGON_HIND_GIRTH - DRAGON_GIRTH) * share / DRAGON_HIND
    return DRAGON_HIND_GIRTH + (DRAGON_TIP_GIRTH - DRAGON_HIND_GIRTH) * (share - DRAGON_HIND) / (1 - DRAGON_HIND)


def dragon_spine(rig: Rig) -> list[Point]:
    """The body's centre line, from the front dancer's waist to the tail tip.

    A wave runs along it from front to back; ``rig.wave`` is its phase. Between
    the two dancers it lifts and lowers the body. Behind them the tail is free
    and beats like a flagellum: the wave bends it, more and more towards the
    tip, so it can whip, rear up and curl over. ``rig.extras`` gives the heights
    of the waist (``front``) and the second dancer (``hind``), the wave's size
    (``sway``, 1 = full), and for the tail, in radians, how steeply it rises
    (``rise``), how far its end curls over (``curl``) and how wide the tip
    lashes (``lash``). Every point keeps clear of the floor.
    """
    shape, sway = rig.extras, rig.extras["sway"]
    step = DRAGON_LENGTH / (DRAGON_SAMPLES - 1)
    slope = 2 * math.pi * DRAGON_WAVES * DRAGON_SWELL * sway / DRAGON_LENGTH      # of the wave, over the second dancer
    x, y, out = -1.0, 0.0, []
    for k in range(DRAGON_SAMPLES):
        s = k / (DRAGON_SAMPLES - 1)
        phase, before, backwards = 2 * math.pi * DRAGON_WAVES * s - rig.wave, -y, True
        if s <= DRAGON_HIND:
            share = s / DRAGON_HIND
            height = shape["front"] + (shape["hind"] - shape["front"]) * share
            height += sway * DRAGON_SWELL * share ** 0.8 * math.sin(phase)
        else:
            free = (s - DRAGON_HIND) / (1 - DRAGON_HIND)
            angle = shape["rise"] * min(1.0, 3 * free) + shape["curl"] * free ** 2
            angle += (slope + (shape["lash"] - slope) * free) * math.cos(phase)
            height, backwards = before + step * math.sin(angle), math.cos(angle) >= 0
        y = -max(height, 0.95 * dragon_girth(s))
        if k:
            along = step * math.sqrt(max(0.0, 1 - ((y + before) / step) ** 2))    # it keeps its length
            x += -along if backwards else along
        out.append((x, y))
    if "turn" in shape:
        out = [(x * turned(shape["turn"], k / (DRAGON_SAMPLES - 1)), y) for k, (x, y) in enumerate(out)]
    return out


def turned(way: float, share: float) -> float:
    """How far round the body is at ``share`` of its length, ``way`` (0-1) through a turn: -1 still on the old side,
    1 on the new one, and in between coming round towards us. The front goes first and the tail swings after it."""
    own = max(0.0, min(1.0, way * (1 + TURN_LAG) - TURN_LAG * share))
    return -math.cos(math.pi * own)


def _bent(hip: Point, foot: Point, forward: bool) -> tuple[Point, Point]:
    """Knee and ankle of the second dancer's leg reaching from ``hip`` towards ``foot``."""
    a, b = WARDEN_BUILD.thigh, WARDEN_BUILD.shin
    way = unit(sub(foot, hip))
    far = max(abs(a - b) + 0.5, min(math.dist(hip, foot), a + b - 0.2))
    along_ = (a * a - b * b + far * far) / (2 * far)
    out = math.sqrt(max(0.0, a * a - along_ * along_)) * (1 if forward else -1)
    return add(add(hip, way, along_), (-way[1], way[0]), -out), add(hip, way, far)


def hind_legs(rig: Rig) -> list[tuple[Point, Point, Point, Point]]:
    """Hip, knee, ankle and toe of the second dancer's legs (near, far), stepping in time with the wave."""
    shape, spine = rig.extras, dragon_spine(rig)
    x, y = spine[round(DRAGON_HIND * (DRAGON_SAMPLES - 1))]
    legs = []
    for i in (0, 1):
        hip = (x + 0.6 - 1.4 * i, min(y + 1.5, -5.0))
        if shape.get("buck"):                                              # both feet flung out behind
            foot, toe_way = (hip[0] - 17.0, hip[1] + 1.5 + 4.0 * i), (-0.45, -0.9)
        elif shape.get("flat"):
            foot, toe_way = (hip[0] + 13.0 + 3.0 * i, -1.5), (0.6, -0.8)
        else:
            beat = rig.wave + math.pi * i
            raised = shape["lift"] * max(0.0, math.cos(beat))
            foot = (x + 1.5 - 4.0 * i + shape["stride"] * math.sin(beat), -WARDEN_BUILD.ankle - raised)
            toe_way = unit((1.0, 0.25 * raised / max(0.1, shape["lift"])))
        knee, ankle = _bent(hip, foot, forward=not shape.get("buck"))
        legs.append((hip, knee, ankle, add(ankle, toe_way, WARDEN_BUILD.foot)))
    return legs


def _hind_leg(cv: Canvas, joints: tuple[Point, Point, Point, Point], layer: int, dim: float) -> None:
    hip, knee, ankle, toe = joints
    cv.capsule(hip, knee, 2.6, 2.0, "silk", layer, dim)
    cv.capsule(knee, ankle, 1.9, 1.5, "silk", layer, dim)
    cv.capsule(add(ankle, sub(ankle, toe), 0.22), toe, 1.5, 1.0, "claw", layer, dim)
    fur(cv, [lerp(knee, ankle, 0.72), lerp(knee, ankle, 0.9)], 1.8, layer + 1, dim)


def draw_warden_body(cv: Canvas, j: Joints, rig: Rig, b: Build) -> None:
    """The dancing body on the second dancer's legs, ending in a fan of fur and gold plumes."""
    spine, legs = dragon_spine(rig), hind_legs(rig)
    _hind_leg(cv, legs[1], 0, FAR)
    tube(cv, spine, [dragon_girth(k / (DRAGON_SAMPLES - 1)) for k in range(DRAGON_SAMPLES)], 14)
    tip, back = spine[-1], unit(sub(spine[-1], spine[-3]))
    for k, spread in enumerate((-50.0, -20.0, 10.0, 40.0)):
        a = math.radians(spread + 10.0 * math.sin(rig.wave + k))
        d = (back[0] * math.cos(a) - back[1] * math.sin(a), back[0] * math.sin(a) + back[1] * math.cos(a))
        end = add(tip, d, 7.5)
        end = (end[0], min(end[1], -1.5))
        cv.capsule(tip, end, 1.6, 0.5, "gold" if k % 2 else "silk", 19)
        fur(cv, [lerp(tip, end, 0.67), end], 1.4, 20)
    fur(cv, [tip, add(tip, back, 1.4)], 2.0, 21)                                              # pom-pom
    _hind_leg(cv, legs[0], 30, 1.0)


def _dance(front: float = 18.0, hind: float = 14.8, sway: float = 1.0, stride: float = 1.5, lift: float = 4.0,
           rise: float = 0.5, curl: float = 0.3, lash: float = 1.0) -> tuple[Rig, ...]:
    """A phrase of the dance: waves run to the tail while it rears up and curls over, then sweeps low and wide.

    The second dancer steps in time with the waves and bobs on every step.
    """
    return tuple(_step(k, front, hind, sway, stride, lift, rise, curl, lash) for k in range(DANCE_BEATS))


def _step(beat: float, front: float, hind: float, sway: float, stride: float, lift: float, rise: float, curl: float,
          lash: float, **more: float) -> Rig:
    """The dance at one ``beat`` of its phrase."""
    along = 2 * math.pi * beat / DANCE_BEATS
    wave, high = DANCE_WAVES * along, math.sin(along)                      # high: 1 reared up, -1 low
    return Rig(wave=wave, extras={
        "front": front, "hind": hind + 0.3 * lift * abs(math.cos(wave)), "sway": sway, "stride": stride, "lift": lift,
        "rise": rise * (1 + 0.75 * high), "curl": curl + 1.3 * rise * high, "lash": lash * (1 - 0.2 * high), **more})


def _turns() -> tuple[Rig, ...]:
    """The body coming round to the new side, from each of ``TURN_STARTS`` places in the phrase; the dance goes on."""
    return tuple(_step(start * DANCE_BEATS / TURN_STARTS + TURN_BEATS * k / TURN_FRAMES,
                       18.0, 14.8, 0.8, 4.0, 4.5, 0.45, 0.2, 0.8, turn=(k + 0.5) / TURN_FRAMES)
                 for start in range(TURN_STARTS) for k in range(TURN_FRAMES))


def _still(wave: float, **shape: float) -> tuple[Rig, ...]:
    return (Rig(wave=wave, extras=shape),)


WARDEN_BODY_MOVES: dict[str, tuple[Rig, ...]] = {
    "stand": _dance(),
    "run": _dance(stride=6.5, lift=4.0, rise=0.35, lash=1.15),
    "duck": _dance(front=11.5, hind=10.5, sway=0.55, stride=0.0, lift=1.0, rise=0.25, lash=0.8),
    "gather": _still(1.6, front=18.0, hind=9.0, sway=0.3, stride=0.0, lift=0.0, rise=1.0, curl=1.5, lash=0.4),
    "buck": _still(1.2, front=15.0, hind=19.0, sway=0.25, rise=0.45, curl=-0.9, lash=0.5, buck=1.0),
    "limp": _dance(front=13.0, hind=10.5, sway=0.45, stride=0.0, lift=0.6, rise=0.1, curl=-0.1, lash=0.45),
    "down": _still(0.6, front=9.0, hind=5.0, sway=0.2, rise=-0.2, curl=0.0, lash=0.25, flat=1.0),
}
#: He comes round ("warden_turn", drawn on a wider canvas: he is on both sides for a moment).
WARDEN_TURN_MOVES: dict[str, tuple[Rig, ...]] = {"stand": _turns()}
