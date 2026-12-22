"""The sprite pipeline: rigs, rasterising, and every character's moves."""

from __future__ import annotations

import math

import pygame
import pytest

from MeiLee.animation import Pose
from MeiLee.figures import CHARACTERS, FigureDrawer
from MeiLee.poses import Rig, cloth, run_cycle, solve
from MeiLee.raster import Canvas, Material

pygame.init()
GREY = Material(((20, 20, 20), (80, 80, 80), (150, 150, 150), (230, 230, 230)))


def opaque(surface: pygame.Surface) -> int:
    w, h = surface.get_size()
    return sum(surface.get_at((x, y)).a > 0 for x in range(w) for y in range(h))


@pytest.mark.parametrize("style", list(CHARACTERS))
def test_every_move_of_every_character_renders(style: str) -> None:
    drawer = FigureDrawer()
    for name, rigs in CHARACTERS[style].moves.items():
        for k in range(len(rigs)):
            surface, (ax, ay) = drawer.figure(style, Pose(name, k))
            assert opaque(surface) > 60, (style, name, k)
            assert -2 <= ax <= surface.get_width() + 2 and 0 < ay <= surface.get_height() + 8, (style, name, k)


def test_standing_figures_stand_on_their_feet() -> None:
    drawer = FigureDrawer()
    for style in CHARACTERS:
        surface, (ax, ay) = drawer.figure(style, Pose("stand"))
        rows = [y for y in range(surface.get_height()) for x in range(surface.get_width())
                if surface.get_at((x, y)).a]
        if style != "mei_punting":                          # her pole reaches down into the water
            assert ay - 1 <= max(rows) <= ay + 1, style
        assert max(rows) - min(rows) >= 26, style           # a full figure, not a blob


def test_facing_left_is_a_mirror_image() -> None:
    drawer = FigureDrawer()
    right, (ax, ay) = drawer.figure("mei", Pose("kick", 1, 1))
    left, (bx, by) = drawer.figure("mei", Pose("kick", 1, -1))
    w, h = right.get_size()
    assert (bx, by) == (w - ax, ay)
    assert all(right.get_at((x, y)) == left.get_at((w - 1 - x, y)) for x in range(w) for y in range(0, h, 3))


def test_flash_keeps_the_silhouette() -> None:
    drawer = FigureDrawer()
    plain, _ = drawer.figure("crow", Pose("stagger"))
    white, _ = drawer.figure("crow", Pose("stagger"), flash=True)
    assert opaque(plain) == opaque(white)
    lit = [white.get_at((x, y)) for x in range(white.get_width()) for y in range(white.get_height())
           if white.get_at((x, y)).a]
    assert all(c.r == c.g == c.b == 255 for c in lit)


def test_canvas_outlines_and_tones() -> None:
    canvas = Canvas(20, 20, (10, 18), {"grey": GREY})
    canvas.ellipse((0.0, -8.0), 6.0, 6.0, "grey", 0)
    surface = canvas.to_surface()
    colours = {tuple(surface.get_at((x, y)))[:3] for x in range(20) for y in range(20) if surface.get_at((x, y)).a}
    assert len(colours & set(GREY.ramp)) >= 3                  # shaded, not flat
    outline = tuple(round(c * 0.42) for c in GREY.ramp[0])
    assert any(abs(c[0] - outline[0]) <= 1 for c in colours)  # a dark outline around it
    lit, shaded = surface.get_at((8, 6)), surface.get_at((12, 14))
    assert sum(lit[:3]) > sum(shaded[:3])                      # light from the front and above


def test_contact_shadow_between_parts() -> None:
    canvas = Canvas(24, 20, (12, 18), {"grey": GREY})
    canvas.capsule((-8.0, -8.0), (8.0, -8.0), 3.0, 3.0, "grey", 0)
    canvas.capsule((0.0, -16.0), (0.0, 0.0), 1.5, 1.5, "grey", 5)
    surface = canvas.to_surface()
    beside = surface.get_at((12 - 3, 10))       # the back part, right next to the front one
    away = surface.get_at((12 - 7, 10))
    assert sum(beside[:3]) <= sum(away[:3])


def test_rigs_keep_limb_lengths() -> None:
    build = CHARACTERS["mei"].build
    for rig in run_cycle(8):
        j = solve(rig, build)
        for i in (0, 1):
            assert math.dist(j.hips[i], j.knees[i]) == pytest.approx(build.thigh)
            assert math.dist(j.knees[i], j.ankles[i]) == pytest.approx(build.shin)
            assert math.dist(j.shoulders[i], j.elbows[i]) == pytest.approx(build.upper_arm)


def test_knocked_down_figures_lie_on_the_ground() -> None:
    j = solve(Rig(tilt=-90), CHARACTERS["mei"].build)
    ys = [p[1] for p in j.points()]
    assert max(ys) <= 0 and max(ys) - min(ys) < 10
    assert j.head[0] < j.pelvis[0]                  # fallen backwards


def test_cloth_sags_towards_its_tip() -> None:
    strip = cloth((0.0, 0.0), 6, 2.0, 90, droop=0.8, ripple=0)
    first = math.atan2(strip[1][1] - strip[0][1], strip[0][0] - strip[1][0])
    last = math.atan2(strip[-1][1] - strip[-2][1], strip[-2][0] - strip[-1][0])
    assert last > first                             # the tip hangs lower than the root


def test_figures_scale_with_detail() -> None:
    small, _ = FigureDrawer(1).figure("mei", Pose("stand"))
    large, _ = FigureDrawer(4).figure("mei", Pose("stand"))
    assert 3.5 <= large.get_height() / small.get_height() <= 4.5


def test_the_dragon_stays_above_the_floor_on_four_legs() -> None:
    from MeiLee.figures import DRAGON_SAMPLES, WARDEN_BODY_MOVES, WARDEN_BUILD, dragon_girth, dragon_spine, hind_legs

    for name, rigs in WARDEN_BODY_MOVES.items():
        for rig in rigs:
            spine = dragon_spine(rig)
            assert all(y + 0.9 * dragon_girth(k / (DRAGON_SAMPLES - 1)) <= 0 for k, (_, y) in enumerate(spine)), name
            assert spine[-1][0] < -40, name                                # a long body, whatever the wave
            for hip, knee, ankle, _ in hind_legs(rig):
                assert math.dist(hip, knee) == pytest.approx(WARDEN_BUILD.thigh, abs=0.01), name
                assert math.dist(knee, ankle) == pytest.approx(WARDEN_BUILD.shin, abs=0.01), name
                assert ankle[1] <= 0, name
        if name in ("stand", "run"):                                       # one hind foot is always down
            assert all(max(leg[2][1] for leg in hind_legs(rig)) > -2.5 for rig in rigs), name


def test_the_dragons_tail_comes_round_last_and_ends_on_the_other_side() -> None:
    from MeiLee.figures import WARDEN_TURN_MOVES, dragon_spine
    from MeiLee.figures.dragon import turned

    assert turned(0.0, 0.0) == turned(0.0, 1.0) == -1 and turned(1.0, 0.0) == turned(1.0, 1.0) == 1
    assert turned(0.5, 0.0) > 0 > turned(0.5, 1.0)                         # halfway: the front is round, the tail not
    turn = WARDEN_TURN_MOVES["stand"][:10]
    assert dragon_spine(turn[0])[-1][0] > 40 and dragon_spine(turn[-1])[-1][0] < -40


def test_the_dragons_tail_rears_up_and_sweeps_low_in_one_phrase() -> None:
    from MeiLee.figures import WARDEN_BODY_MOVES, dragon_spine

    spines = [dragon_spine(rig) for rig in WARDEN_BODY_MOVES["stand"]]
    tips = [-spine[-1][1] for spine in spines]
    assert max(tips) > 45 and min(tips) < 25                               # above the Warden's head, and by his knees
    assert any(max(b[0] - a[0] for a, b in zip(s[30:], s[31:], strict=False)) > 0 for s in spines)     # it curls over
    for spine in spines:
        length = sum(math.dist(a, b) for a, b in zip(spine, spine[1:], strict=False))
        assert length == pytest.approx(100, rel=0.03)                      # a body bends, it does not stretch


def test_the_dragons_wave_runs_to_the_tail_and_grows() -> None:
    from MeiLee.figures import DRAGON_SAMPLES, WARDEN_BODY_MOVES, dragon_spine

    frames = [dragon_spine(rig) for rig in WARDEN_BODY_MOVES["stand"]]
    heights = [[-spine[k][1] for spine in frames] for k in range(DRAGON_SAMPLES)]
    swing = [max(h) - min(h) for h in heights]
    assert swing[2] < swing[DRAGON_SAMPLES // 2] < swing[-1]
    crest = [heights[k].index(max(heights[k])) for k in (8, 14, 20)]
    steps = [(late - early) % len(frames) for early, late in zip(crest, crest[1:], strict=False)]
    assert all(0 < step < len(frames) / 2 for step in steps)               # further back, the crest comes later
