"""The terracotta army: archers of baked clay in lamellar armour, their bolts, and the war chariot."""

from __future__ import annotations

import math

from ..poses import Build, Joints, Point, Rig, add, breathe, lerp, walk_cycle
from ..raster import Canvas, Material
from .frame import FAR, Frame, fist_at, flap, frames, leg, sub, unit
from .mei_lee import CLIMB

ARCHER_MATERIALS = {
    "clay": Material(((70, 38, 26), (126, 72, 48), (174, 112, 78), (214, 160, 120))),
    "armour": Material(((54, 34, 26), (98, 64, 46), (138, 98, 70), (180, 140, 104))),
    "rivet": Material(((60, 40, 22), (110, 84, 46), (160, 128, 74), (206, 178, 120))),
    "robe": Material(((52, 28, 34), (96, 52, 56), (140, 82, 80), (182, 122, 112))),   # faded red paint
    "paint": Material(((24, 44, 50), (44, 80, 86), (70, 118, 118), (112, 160, 150))),  # faded green paint
    "wood": Material(((40, 24, 12), (82, 52, 26), (126, 86, 46), (170, 124, 72))),
    "bronze": Material(((58, 40, 18), (118, 86, 38), (176, 136, 64), (226, 192, 118)), shine=0.1),
    "string": Material(((150, 140, 120),) * 4),
    "eye": Material(((30, 16, 12),) * 4),
}
ARCHER_BUILD = Build(head=3.1, neck=1.2, torso=9.0, shoulder=3.8, hip=2.8, thigh=7.0, shin=6.8, ankle=1.2,
                     upper_arm=5.0, forearm=4.6, foot=3.0)


def crossbow(cv: Canvas, grip: Point, aim: float, layer: int, drawn: bool = True) -> None:
    """A crossbow held at ``grip``, pointing ``aim`` degrees (0 = forward)."""
    d = (math.cos(math.radians(aim)), -math.sin(math.radians(aim)))
    n = (-d[1], d[0])
    butt, nose = add(grip, d, -3.0), add(grip, d, 6.5)
    cv.capsule(butt, nose, 0.7, 0.55, "wood", layer)                                  # stock
    cv.capsule(add(grip, d, -0.6), add(add(grip, d, -0.6), n, -1.6), 0.35, 0.35, "bronze", layer)  # trigger
    bow_mid = add(nose, d, -0.8)
    tips = (add(add(bow_mid, n, 4.0), d, -1.6), add(add(bow_mid, n, -4.0), d, -1.6))
    for tip in tips:
        cv.capsule(bow_mid, tip, 0.5, 0.3, "wood", layer + 1)                         # bow arms
    pull = add(grip, d, 0.4) if drawn else add(bow_mid, d, -1.2)
    for tip in tips:
        cv.capsule(tip, pull, 0.12, 0.12, "string", layer + 2)
    if drawn:
        cv.capsule(pull, add(nose, d, 1.4), 0.22, 0.18, "bronze", layer + 2)          # the bolt, loaded


def _archer_arm(cv: Canvas, j: Joints, i: int, layer: int, dim: float) -> None:
    s, e, w = j.shoulders[i], j.elbows[i], j.wrists[i]
    cv.capsule(s, e, 1.3, 1.1, "robe", layer, dim)
    cv.capsule(e, w, 1.0, 0.9, "clay", layer, dim)
    cv.capsule(lerp(e, w, 0.8), w, 1.1, 1.0, "robe", layer, dim)                       # cuff
    cv.ellipse(fist_at(j, i, 0.6), 1.1, 1.0, "clay", layer, dim=dim)


def _lamellar(cv: Canvas, t: Frame, p: Frame, layer: int) -> None:
    """Armour of small plates laced in rows, with bronze rivets."""
    cv.polygon([t.at(-2.6, 1.8), t.at(2.8, 1.8), t.at(2.9, -2.0), p.at(2.6, 0.6), p.at(-2.4, 0.6),
                t.at(-2.8, -2.0)], "armour", layer)
    for row in range(4):
        y = 1.0 - 1.4 * row
        for col in range(4):
            x = -1.9 + 1.3 * col + (0.6 if row % 2 else 0.0)
            cv.ellipse(t.at(x, y), 0.18, 0.18, "rivet", layer + 1)
        cv.capsule(t.at(-2.6, y - 0.7), t.at(2.8, y - 0.7), 0.08, 0.08, "clay", layer + 1)
    cv.capsule(t.at(-2.4, 2.0), t.at(2.6, 2.0), 0.5, 0.5, "paint", layer + 1)          # painted collar


def _archer_head(cv: Canvas, h: Frame, layer: int) -> None:
    cv.ellipse(h.at(0.7, -0.1), 2.3, 2.6, "clay", layer, angle=h.angle)
    cv.polygon([h.at(1.0, -1.2), h.at(2.8, -0.9), h.at(2.6, -2.2), h.at(1.2, -2.6)], "clay", layer)     # square jaw
    cv.polygon([h.at(2.8, 0.2), h.at(3.3, -0.6), h.at(2.8, -0.7)], "clay", layer)                        # nose
    cv.ellipse(h.at(-0.9, 1.3), 1.9, 1.5, "armour", layer + 1, angle=h.angle)                            # combed hair
    for k in range(3):
        cv.capsule(h.at(-2.2 + 0.8 * k, 2.4), h.at(-1.6 + 0.8 * k, 0.6), 0.08, 0.08, "rivet", layer + 2)
    cv.ellipse(h.at(-1.2, 3.0), 1.1, 0.9, "armour", layer + 2)                                           # topknot
    cv.capsule(h.at(-2.1, 2.7), h.at(-0.3, 3.2), 0.28, 0.28, "paint", layer + 3)                         # hair tie
    if cv.detail >= 3:
        cv.capsule(h.at(1.7, 0.25), h.at(2.5, 0.2), 0.18, 0.14, "eye", layer + 3)                        # calm eye
        cv.capsule(h.at(1.5, 0.8), h.at(2.6, 0.75), 0.16, 0.1, "armour", layer + 3)                      # brow
        cv.capsule(h.at(1.9, -1.0), h.at(2.9, -0.9), 0.2, 0.12, "armour", layer + 3)                     # moustache
    else:
        cv.pixel(h.at(2.1, 0.25), "eye")


def draw_archer(cv: Canvas, j: Joints, rig: Rig, b: Build) -> None:
    p, t, h = frames(j)
    trousers, shin, shoe = ("robe", 1.9, 1.6), ("clay", 1.4, 1.1), ("armour", 1.2, 0.9)
    leg(cv, j, 1, 10, FAR, trousers, shin, shoe)
    _archer_arm(cv, j, 1, 12, FAR)
    # long robe skirt under the armour
    bottom, side, _ = flap(j, 1, b.thigh * 0.85, 0.3)
    cv.polygon([p.at(-2.8, 1.0), p.at(2.8, 1.0), add(bottom, side, 2.6), add(bottom, side, -2.8)], "robe", 18)
    _lamellar(cv, t, p, 20)
    cv.capsule(p.at(-2.6, 0.9), p.at(2.6, 0.9), 0.7, 0.7, "paint", 23)                                  # sash
    leg(cv, j, 0, 30, 1.0, trousers, shin, shoe)
    bottom, side, _ = flap(j, 0, b.thigh * 0.8, 0.3)
    cv.polygon([p.at(-1.0, 1.0), p.at(2.8, 1.0), add(bottom, side, 2.4), add(bottom, side, -1.6)], "robe", 32)
    cv.capsule(t.at(0.0, 0.4), j.neck, 1.1, 1.0, "clay", 33)
    _archer_head(cv, h, 34)
    if rig.holding:                                    # the crossbow, levelled from the shoulder
        grip = fist_at(j, 0, 0.6)
        crossbow(cv, grip, -rig.weapon, 42, drawn=rig.flow < 50)
    _archer_arm(cv, j, 0, 44, 1.0)


ARCHER_STAND = Rig(lean=2, thigh=(14, -10), knee=(8, 6), shoulder=(70, 60), elbow=(20, 40), weapon=0, flow=10)
ARCHER_MOVES: dict[str, tuple[Rig, ...]] = {
    "stand": breathe(ARCHER_STAND, depth=0.012),
    "run": walk_cycle(8, stride=20, knee_lift=26, lean=4, arm=4, elbow=40, flow=20),
    "windup": (Rig(lean=-10, thigh=(26, -18), knee=(14, 8), shoulder=(150, 120), elbow=(30, 40), weapon=-60,
                   flow=20),),
    "strike": (Rig(lean=16, head=-6, thigh=(34, -24), knee=(20, 8), shoulder=(70, 30), elbow=(10, 30), weapon=-20,
                   flow=40),),
    "shoot": (Rig(lean=-4, thigh=(18, -14), knee=(10, 8), shoulder=(84, 74), elbow=(6, 24), weapon=0, flow=60),),
    "stagger": (Rig(lean=-18, head=14, thigh=(-8, 14), knee=(14, 6), shoulder=(40, 90), elbow=(50, 40), tilt=-5,
                    weapon=30, flow=50),),
    "down": (Rig(lean=0, head=-12, thigh=(22, 8), knee=(34, 14), foot=(30, 30), shoulder=(140, 100), elbow=(22, 34),
                 tilt=-90, flow=90, holding=False),),
    "fall": (Rig(lean=4, thigh=(24, -10), knee=(30, 20), shoulder=(100, 50), elbow=(30, 30), weapon=30, flow=90),),
    "leap": (Rig(lean=12, thigh=(70, 34), knee=(96, 80), foot=(10, 20), shoulder=(100, 40), elbow=(40, 50),
                 weapon=30, flow=110),),
    "climb": CLIMB,
}


def draw_chariot(cv: Canvas, j: Joints, rig: Rig, b: Build) -> None:
    """A terracotta war chariot: galloping clay horse, spoked wheel, an archer standing in the car.

    Drawn about the wheel's ground point; ``rig.wave`` is the gallop phase, ``rig.tilt`` tips it over when wrecked.
    """
    phase = rig.wave
    tip = math.radians(rig.tilt)

    def at(x: float, y: float) -> Point:                     # y up, rotated about the ground point by ``tilt``
        return x * math.cos(tip) + y * math.sin(tip), -(-x * math.sin(tip) + y * math.cos(tip))

    bob = 0.8 * math.sin(phase * 2)
    # horse, in front (+x)
    body_c = at(15.0, 14.0 + bob)
    for k, (hip_x, swing, layer, dim) in enumerate(((19.5, 0.0, 2, FAR), (11.5, math.pi, 2, FAR),
                                                    (20.5, math.pi * 0.5, 9, 1.0), (12.5, math.pi * 1.5, 9, 1.0))):
        a_ = math.sin(phase + swing)
        knee = at(hip_x + 2.4 * a_, 7.0 + bob * 0.5 + max(0.0, a_) * 1.5)
        hoof = at(hip_x + 4.0 * a_ - (1.0 if k % 2 else -1.0), 0.6 + max(0.0, a_) * 2.6)
        cv.capsule(at(hip_x, 12.0 + bob), knee, 1.6, 1.0, "clay", layer, dim)
        cv.capsule(knee, hoof, 0.9, 0.7, "clay", layer, dim)
        cv.ellipse(hoof, 0.9, 0.6, "armour", layer, dim=dim)
    cv.ellipse(body_c, 7.0, 3.6, "clay", 5)
    cv.chain([at(8.5, 15.0 + bob), at(6.4, 13.4 + bob), at(5.8, 10.0 + bob)], 0.9, 0.5, "armour", 4)   # knotted tail
    neck_top = at(23.5, 21.5 + bob)
    cv.capsule(at(19.5, 15.5 + bob), neck_top, 2.6, 1.8, "clay", 6)
    cv.capsule(neck_top, at(27.0, 18.6 + bob), 1.6, 1.0, "clay", 7)                                    # head
    cv.capsule(at(19.8, 17.2 + bob), at(23.0, 22.6 + bob), 0.8, 0.6, "armour", 8)                      # cropped mane
    cv.polygon([at(23.4, 22.6 + bob), at(23.9, 24.4 + bob), at(24.6, 22.4 + bob)], "clay", 8)         # ear
    cv.capsule(at(20.2, 15.2 + bob), at(26.6, 18.2 + bob), 0.28, 0.28, "bronze", 9)                   # bridle and rein
    cv.ellipse(at(25.0, 19.6 + bob), 0.3, 0.3, "eye", 9)
    cv.capsule(at(-2.0, 11.0), at(17.0, 17.6 + bob), 0.45, 0.45, "wood", 10)                         # draught pole
    cv.capsule(at(15.5, 18.4 + bob), at(18.5, 18.4 + bob), 0.6, 0.6, "bronze", 10)                     # yoke
    # car, wheel and axle
    cv.polygon([at(-8.0, 7.0), at(4.0, 7.0), at(4.5, 15.5), at(-8.5, 15.0)], "armour", 12)
    cv.capsule(at(-8.0, 15.2), at(4.4, 15.6), 0.6, 0.6, "paint", 13)                                  # painted rail
    for k in range(3):
        cv.ellipse(at(-5.5 + 4.0 * k, 11.0), 0.5, 0.5, "rivet", 13)
    centre, rim = at(-2.0, 7.0), 6.8
    cv.ellipse(centre, rim, rim, "wood", 14)
    cv.ellipse(centre, rim - 1.2, rim - 1.2, "armour", 15)
    for k in range(8):                                                                                  # turning spokes
        angle = phase + k * math.pi / 8 * 2
        cv.capsule(centre, add(centre, (math.cos(angle) * (rim - 1.0), math.sin(angle) * (rim - 1.0))),
                   0.35, 0.35, "wood", 16)
    cv.ellipse(centre, 1.3, 1.3, "bronze", 17)
    # the archer, from the waist up, crossbow levelled over the horse
    hips = at(-2.0, 15.0)
    chest = at(-1.4, 24.0)
    cv.capsule(hips, chest, 3.0, 2.8, "armour", 20)
    for row in range(3):
        cv.capsule(at(-4.4, 17.0 + 2.2 * row), at(1.6, 17.2 + 2.2 * row), 0.1, 0.1, "rivet", 21)
    cv.capsule(at(-4.2, 24.6), at(1.6, 24.8), 0.5, 0.5, "paint", 21)
    head = Frame(at(-1.0, 28.6), unit(sub(at(0.0, 1.0), at(0.0, 0.0))))
    cv.capsule(chest, head.origin, 1.0, 0.9, "clay", 22)
    _archer_head(cv, head, 23)
    if rig.holding:
        hand = at(4.0, 24.0)
        cv.capsule(at(-1.0, 25.0), hand, 1.1, 0.9, "robe", 27)
        crossbow(cv, hand, 0.0, 28, drawn=rig.flow < 50)


CHARIOT_MOVES: dict[str, tuple[Rig, ...]] = {
    "stand": (Rig(wave=0.0, flow=10),),
    "run": tuple(Rig(wave=k * math.pi / 4, flow=10) for k in range(8)),
    "stagger": (Rig(wave=0.6, tilt=-6, flow=60),),
    "down": (Rig(wave=0.0, tilt=-24, flow=90, holding=False),),
    "strike": (Rig(wave=0.0, flow=60),),
}


def bolt_shape(cv: Canvas, layer: int) -> None:
    """A crossbow bolt flying right: bronze head, wooden shaft, fletching."""
    cv.capsule((-5.0, 0.0), (3.0, 0.0), 0.3, 0.3, "wood", layer)
    cv.polygon([(3.0, -0.8), (5.0, 0.0), (3.0, 0.8)], "bronze", layer + 1)
    cv.polygon([(-5.0, 0.0), (-3.6, -1.0), (-2.8, 0.0)], "paint", layer + 1)
    cv.polygon([(-5.0, 0.0), (-3.6, 1.0), (-2.8, 0.0)], "paint", layer + 1)
