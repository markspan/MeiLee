"""A handwritten script for the title scroll, drawn with a broad pen.

Every letter is a few pen strokes through points on a small grid (baseline
0, x-height 5, capitals 8, ascenders 9, descenders down to -3.5). Strokes
are smoothed into curves and drawn with a broad nib held at an angle, so
downstrokes come out thick and hairlines thin, and they taper where the pen
lands and lifts. Letters lean, sit a little unevenly and the ink is never
quite the same twice, as on an old hand-written scroll. Each letter is drawn
in a few variants, which the text picks from at random.
"""

from __future__ import annotations

import math
import random

import numpy as np
import pygame

Colour = tuple[int, int, int]
Point = tuple[float, float]

ASCENT, DESCENT = 9.8, 4.2          # grid units above and below the baseline that a line needs
LETTER_GAP = 0.7                    # grid units between letters
WORD_GAP = 3.4                      # grid units for a space
SLANT = 0.2                         # forward lean (x shift per unit of height)
NIB_ANGLE = 38.0                    # degrees from horizontal
NIB = 1.05                          # nib width, grid units
HAIRLINE = 0.16                     # thinnest line, grid units
TAPER = 0.2                         # share of a stroke over which the pen lands or lifts
SUPERSAMPLE = 3
VARIANTS = 3

# Each glyph: "advance | stroke | stroke ...", a stroke being "x,y x,y ...".
_GLYPHS = {
    "a": "6|4.6,4.2 3.2,5.1 1.4,4.4 0.6,2.4 1.2,0.5 2.6,0.1 3.8,1.2 4.6,3.4|4.9,5 4.4,1.2 4.8,0.1 5.8,0.6",
    "b": "6|1.4,9 0.9,4 0.6,0.6 1.4,0|0.9,3.0 2.4,4.9 4.3,4.6 5.1,2.6 4.3,0.6 2.6,0 1.0,0.6",
    "c": "5|4.4,4.2 3.0,5.0 1.2,4.2 0.5,2.2 1.2,0.4 2.8,0 4.4,0.8",
    "d": "6|4.6,4.2 3.2,5.1 1.4,4.4 0.6,2.4 1.2,0.5 2.6,0.1 3.8,1.2 4.6,3.4|5.6,9 4.6,1.2 4.9,0.1 5.9,0.6",
    "e": "5|0.8,2.4 3.6,3.0 4.2,4.2 3.0,5.0 1.2,4.2 0.5,2.2 1.2,0.4 2.8,0 4.3,0.8",
    "f": "4.5|4.6,8.4 3.4,9.0 2.4,8.2 2.0,4.5 1.5,0 0.8,-3.0 -0.2,-3.4|0.4,5 3.6,5.1",
    "g": "6|4.6,4.2 3.2,5.1 1.4,4.4 0.6,2.4 1.2,0.5 2.6,0.1 3.8,1.2 4.6,3.4|4.9,5 4.5,0 4.0,-2.6 2.6,-3.6 1.0,-3.0",
    "h": "6|1.4,9 0.9,4 0.5,0|0.7,2.8 2.0,4.6 3.6,5 4.6,4.0 4.4,1 4.7,0.1 5.7,0.6",
    "i": "3|1.4,5 1.1,1.0 1.5,0.1 2.5,0.6|1.7,7.0 1.8,7.4",
    "j": "3.5|2.0,5 1.7,0 1.2,-2.8 0.0,-3.4|2.3,7.0 2.4,7.4",
    "k": "5.5|1.4,9 0.9,4 0.5,0|4.4,5 0.9,2.4|2.0,3.0 3.6,0.8 4.4,0.1 5.2,0.5",
    "l": "3|1.8,9 1.1,1.0 1.5,0.1 2.5,0.6",
    "m": "8.5|0.9,5 0.5,0|0.7,3 1.8,4.7 3,5 3.8,4 3.6,0|3.7,3 4.9,4.7 6.1,5 6.9,4 6.7,1 7.0,0.1 8.0,0.6",
    "n": "6|0.9,5 0.5,0|0.7,3 1.9,4.7 3.4,5 4.4,4 4.2,1 4.5,0.1 5.5,0.6",
    "o": "5.5|2.8,5.0 1.0,4.2 0.4,2.2 1.2,0.3 2.7,0 4.2,0.8 4.9,2.8 4.1,4.7 2.8,5.0",
    "p": "6|1.1,5 0.6,0 0.2,-3.5|0.8,3 2.2,4.8 4.1,4.7 4.9,2.7 4.1,0.6 2.5,0 0.8,0.6",
    "q": "6|4.6,4.2 3.2,5.1 1.4,4.4 0.6,2.4 1.2,0.5 2.6,0.1 3.8,1.2 4.6,3.4|4.9,5 4.4,0 4.0,-3.5 5.0,-3.2",
    "r": "4.5|0.9,5 0.5,0|0.7,3 1.8,4.6 3.2,5.0 4.2,4.4",
    "s": "4.5|3.9,4.5 2.6,5.0 1.2,4.5 1.0,3.4 2.2,2.6 3.4,1.8 3.4,0.6 2.0,0 0.4,0.6",
    "t": "4|2.2,7.2 1.6,1.0 2.0,0.1 3.2,0.6|0.4,5 3.4,5.1",
    "u": "6|0.9,5 0.6,1.4 1.4,0.1 2.8,0.2 4.4,2.4|4.8,5 4.4,1.0 4.7,0.1 5.7,0.6",
    "v": "5.5|0.4,5.0 1.4,2.6 2.2,0 3.6,2.8 4.6,4.8 5.2,5.0",
    "w": "8|0.4,5 1.6,0 3.6,3.6 4.6,0 6.8,4.6 7.6,5",
    "x": "5|0.4,5 4.6,0|4.6,5 0.4,0",
    "y": "5.5|0.4,5.0 1.5,2.4 2.4,0.4|5.0,5.0 3.2,1.4 1.8,-1.8 0.4,-3.4",
    "z": "5|0.6,5 4.4,5 0.6,0 4.6,0",
    "A": "7|0.4,0 3.4,8 6.4,0|1.6,3 5.2,3",
    "B": "6.5|1.0,8 0.8,0|0.9,8 3.8,8 5.4,7 5.2,5.2 3.4,4.2 0.9,4.2|3.4,4.2 5.6,3.4 5.8,1.2 4.2,0 0.8,0",
    "C": "7|6.2,6.8 4.8,8.0 2.4,7.4 0.8,5.0 0.6,2.4 2.0,0.4 4.2,0 6.2,1.0",
    "D": "7|1.0,8 0.8,0|0.9,8 3.6,8 5.8,6.6 6.4,4.0 5.6,1.4 3.4,0 0.8,0",
    "E": "6|5.4,8 1,8 0.8,0 5.6,0|0.9,4.2 4.2,4.2",
    "F": "6|5.6,8 1,8 0.7,0|0.9,4.2 4.2,4.2",
    "G": "7|6.2,6.8 4.8,8 2.4,7.4 0.8,5 0.6,2.4 2.0,0.4 4.2,0 6.0,0.8 6.2,3.4 4.0,3.4",
    "H": "7|1,8 0.7,0|6.2,8 5.9,0|0.9,4.2 6.0,4.2",
    "I": "3|1.6,8 1.3,0",
    "J": "5|4.0,8 3.8,1.6 2.6,0 1.0,0.4 0.4,1.6",
    "K": "6.5|1,8 0.7,0|5.8,8 0.9,3.4|2.4,4.6 4.6,1.2 6.2,0",
    "L": "5.5|1,8 0.8,0 5.4,0",
    "M": "8.5|0.6,0 1.2,8 4.2,2 7.2,8 7.8,0",
    "N": "7|0.6,0 1.0,8 5.8,0 6.2,8",
    "O": "7.5|3.8,8 1.4,7 0.4,4 1.4,1 3.8,0 6.0,1 7.0,4 6.0,7 3.8,8",
    "P": "6|1,8 0.7,0|0.9,8 3.8,8 5.4,6.8 5.2,5 3.6,4.0 0.9,4.0",
    "Q": "7.5|3.8,8 1.4,7 0.4,4 1.4,1 3.8,0 6.0,1 7.0,4 6.0,7 3.8,8|4.2,1.6 6.6,-1.0",
    "R": "6.5|1,8 0.7,0|0.9,8 3.8,8 5.4,6.8 5.2,5 3.6,4.0 0.9,4.0|3.0,4.0 4.8,1.6 6.2,0",
    "S": "6|5.4,7.0 4.0,8.0 2.0,7.6 1.2,6.0 2.4,4.6 4.4,3.6 5.2,2.0 4.0,0.2 1.8,0 0.4,1.0",
    "T": "6.5|0.2,8 6.2,8|3.2,8 3.0,0",
    "U": "7|1,8 0.8,2.4 2.0,0.3 3.6,0 5.2,0.6 6.0,2.6 6.2,8",
    "V": "7|0.4,8 3.4,0 6.6,8",
    "W": "9.5|0.4,8 2.4,0 4.7,6 7.0,0 9.0,8",
    "X": "6.5|0.4,8 6.0,0|6.0,8 0.4,0",
    "Y": "6.5|0.4,8 3.2,4|6.2,8 3.2,4 3.0,0",
    "Z": "6.5|0.6,8 6.0,8 0.4,0 6.2,0",
    "0": "5.5|2.8,7 1.2,6.2 0.6,3.6 1.0,1.0 2.6,0 4.2,0.8 4.8,3.4 4.4,6.0 2.8,7",
    "1": "4|1.0,5.6 2.6,7 2.3,0",
    "2": "5.5|0.8,5.6 2.0,7 3.8,7 4.8,5.6 4.0,3.6 0.6,0 5.0,0",
    "3": "5.5|0.8,6.2 2.4,7 4.2,6.6 4.4,5.0 2.8,4.0 4.6,3.0 4.6,1.0 2.8,0 0.6,0.8",
    "4": "5.5|4.0,0 4.2,7 0.4,2.2 5.2,2.2",
    "5": "5.5|4.8,7 1.4,7 1.0,4.2 3.2,4.6 4.6,3.4 4.4,1.0 2.6,0 0.6,0.8",
    "6": "5.5|4.4,6.8 2.8,7 1.2,5.6 0.6,2.6 1.4,0.4 3.0,0 4.4,1.0 4.4,2.8 3.0,3.8 1.2,3.0",
    "7": "5.5|0.6,7 5.0,7 2.2,0",
    "8": "5.5|2.8,4.0 1.2,5.0 1.4,6.6 2.8,7 4.2,6.6 4.4,5.0 2.8,4.0 0.8,2.8 0.8,0.8 2.8,0 4.6,0.8 4.6,2.8 2.8,4.0",
    "9": "5.5|4.4,4.0 2.8,3.2 1.2,4.0 1.0,5.8 2.6,7 4.2,6.4 4.6,4.0 3.8,1.2 2.0,0 0.8,0.4",
    ".": "2|0.8,0.3 1.0,0.6",
    ",": "2|1.0,0.6 1.0,0.2 0.4,-1.4",
    "'": "2|1.4,8.6 0.8,6.6",
    "!": "2.5|1.6,8 1.1,2.2|1.0,0.3 1.1,0.6",
    "?": "5|0.6,6.8 1.8,8 3.6,8 4.6,6.6 3.8,5 2.4,4 2.3,2.4|2.3,0.3 2.4,0.6",
    "-": "4|0.6,3 3.4,3.2",
    ":": "2|1.2,4.6 1.3,4.9|0.8,0.3 1.0,0.6",
    ";": "2|1.2,4.6 1.3,4.9|1.0,0.6 1.0,0.2 0.4,-1.4",
    "(": "3|2.6,8.6 1.0,5.6 0.6,2.0 1.6,-1.6",
    ")": "3|0.6,8.6 2.0,5.6 2.4,2.0 1.0,-1.6",
}


def _parse(spec: str) -> tuple[float, tuple[tuple[Point, ...], ...]]:
    advance, *strokes = spec.split("|")
    return float(advance), tuple(tuple((float(x), float(y)) for x, y in (p.split(",") for p in s.split()))
                                 for s in strokes)


GLYPHS = {char: _parse(spec) for char, spec in _GLYPHS.items()}


def _catmull_rom(points: list[Point], step: float) -> list[Point]:
    """A smooth curve through the points, sampled about every ``step``."""
    if len(points) < 3:
        a, b = points[0], points[-1]
        n = max(2, math.ceil(math.dist(a, b) / step))
        return [(a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n) for k in range(n + 1)]
    padded = [points[0], *points, points[-1]]
    out = [points[0]]
    for i in range(1, len(padded) - 2):
        p0, p1, p2, p3 = padded[i - 1], padded[i], padded[i + 1], padded[i + 2]
        n = max(2, math.ceil(math.dist(p1, p2) / step))
        for k in range(1, n + 1):
            t = k / n
            t2, t3 = t * t, t * t * t
            out.append(tuple(0.5 * (2 * p1[j] + (-p0[j] + p2[j]) * t + (2 * p0[j] - 5 * p1[j] + 4 * p2[j] - p3[j]) * t2
                                    + (-p0[j] + 3 * p1[j] - 3 * p2[j] + p3[j]) * t3) for j in (0, 1)))  # type: ignore[arg-type]
    return out


class Script:
    """Text in the scroll hand at one size and ink colour."""

    def __init__(self, size: float, colour: Colour, seed: int = 1) -> None:
        self.unit = size / 10                # pixels per grid unit
        self.colour = colour
        self.rng = random.Random(seed)
        self._glyphs: dict[tuple[str, int], tuple[pygame.Surface, Point]] = {}

    @property
    def line_height(self) -> int:
        return math.ceil((ASCENT + DESCENT) * self.unit)

    @property
    def ascent(self) -> int:
        return math.ceil(ASCENT * self.unit)

    def advance(self, char: str) -> float:
        if char == " ":
            return WORD_GAP * self.unit
        glyph = GLYPHS.get(char) or GLYPHS.get(char.lower()) or GLYPHS["?"]
        return (glyph[0] + LETTER_GAP) * self.unit

    def width(self, text: str) -> int:
        return math.ceil(sum(self.advance(c) for c in text))

    def _glyph(self, char: str, variant: int) -> tuple[pygame.Surface, Point]:
        """A letter drawn once at high resolution and smoothed down; returns it and its origin."""
        key = (char, variant)
        if key in self._glyphs:
            return self._glyphs[key]
        advance, strokes = GLYPHS.get(char) or GLYPHS.get(char.lower()) or GLYPHS["?"]
        rng = random.Random(hash((char, variant)) & 0xFFFF)
        scale = self.unit * SUPERSAMPLE
        margin = 2.5
        width = (advance + SLANT * ASCENT + 2 * margin) * scale
        height = (ASCENT + DESCENT + 2 * margin) * scale
        surface = pygame.Surface((math.ceil(width), math.ceil(height)), pygame.SRCALPHA)
        origin = (margin * scale, (ASCENT + margin) * scale)                      # baseline-left, pixels
        turn = math.radians(rng.uniform(-2.5, 2.5))
        grow = rng.uniform(0.97, 1.04)
        shift = (rng.uniform(-0.15, 0.15), rng.uniform(-0.2, 0.2))
        nib = math.radians(NIB_ANGLE + rng.uniform(-4, 4))
        nib_dir = (math.cos(nib), -math.sin(nib))
        ink = tuple(max(0, min(255, round(c * rng.uniform(0.88, 1.1)))) for c in self.colour)

        def place(p: Point) -> Point:
            x, y = (p[0] - advance / 2) * grow, (p[1] - 4) * grow
            x, y = x * math.cos(turn) - y * math.sin(turn), x * math.sin(turn) + y * math.cos(turn)
            x, y = x + advance / 2 + shift[0], y + 4 + shift[1]
            return origin[0] + (x + SLANT * y) * scale, origin[1] - y * scale

        for stroke in strokes:
            pts = _catmull_rom([place(p) for p in stroke], 0.35 * scale)
            lengths = [0.0]
            for a, b in zip(pts, pts[1:], strict=False):
                lengths.append(lengths[-1] + math.dist(a, b))
            total = lengths[-1] or 1.0
            pressure = rng.uniform(0.9, 1.08)

            def half_width(s: float, total: float = total, pressure: float = pressure) -> float:
                f = min(1.0, s / (TAPER * total), (total - s) / (TAPER * total)) if total > 2 * scale else 1.0
                return NIB * scale * pressure * (0.5 + 0.5 * max(0.0, f)) / 2

            hair = HAIRLINE * scale
            for (a, b), sa, sb in zip(zip(pts, pts[1:], strict=False), lengths, lengths[1:], strict=False):
                wa, wb = half_width(sa), half_width(sb)
                na, nb = (nib_dir[0] * wa, nib_dir[1] * wa), (nib_dir[0] * wb, nib_dir[1] * wb)
                quad = [(a[0] + na[0], a[1] + na[1]), (b[0] + nb[0], b[1] + nb[1]),
                        (b[0] - nb[0], b[1] - nb[1]), (a[0] - na[0], a[1] - na[1])]
                pygame.draw.polygon(surface, ink, quad)
                pygame.draw.circle(surface, ink, b, max(1.0, hair))
            pygame.draw.circle(surface, ink, pts[0], max(1.0, hair))
        small = pygame.transform.smoothscale(surface, (max(1, round(surface.get_width() / SUPERSAMPLE)),
                                                       max(1, round(surface.get_height() / SUPERSAMPLE))))
        self._soak(small, rng)
        result = (small, (origin[0] / SUPERSAMPLE, origin[1] / SUPERSAMPLE))
        self._glyphs[key] = result
        return result

    @staticmethod
    def _soak(surface: pygame.Surface, rng: random.Random) -> None:
        """Uneven ink: thin it here and there as paper would."""
        alpha = pygame.surfarray.pixels_alpha(surface)
        noise = np.random.default_rng(rng.randrange(1 << 30)).uniform(0.78, 1.0, alpha.shape)
        alpha[:] = (alpha * noise).astype(np.uint8)
        del alpha

    def render(self, text: str) -> pygame.Surface:
        """One line of text; its baseline is :attr:`ascent` pixels from the top."""
        surface = pygame.Surface((max(1, self.width(text) + round(4 * self.unit)), self.line_height), pygame.SRCALPHA)
        x = 0.0
        for char in text:
            if char != " ":
                glyph, (ox, oy) = self._glyph(char, self.rng.randrange(VARIANTS))
                wobble = self.rng.uniform(-0.25, 0.25) * self.unit       # letters do not sit quite on the line
                surface.blit(glyph, (round(x - ox), round(self.ascent - oy + wobble)))
            x += self.advance(char)
        return surface


def wrap_to_width(text: str, width: int, script: Script) -> list[str]:
    """Words wrapped into lines no wider than ``width`` pixels."""
    lines, line = [], ""
    for word in text.split():
        trial = f"{line} {word}" if line else word
        if line and script.width(trial) > width:
            lines.append(line)
            line = word
        else:
            line = trial
    if line:
        lines.append(line)
    return lines
