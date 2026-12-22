"""Seals, flames and blades, drawn every frame."""

from __future__ import annotations

import math

import pygame

from .texture import soft_glow


def draw_seal(surface: pygame.Surface, cx: float, cy: float, time: float, d: int) -> None:
    """A jade disc with a carved ring, bobbing, with a gold cord and a glint."""
    cy += math.sin(time * 3 + cx * 0.01) * 1.5 * d
    r = 3.3 * d
    pygame.draw.line(surface, (222, 176, 60), (cx, cy + r * 0.6), (cx, cy + r * 1.5), max(1, d // 2))
    pygame.draw.circle(surface, (210, 160, 50), (cx, cy + r * 1.6), max(1, d // 2) + 1)
    pygame.draw.circle(surface, (16, 70, 50), (cx, cy), r + max(1, d // 2))
    pygame.draw.circle(surface, (52, 168, 118), (cx, cy), r)
    pygame.draw.circle(surface, (120, 222, 170), (cx - r * 0.25, cy - r * 0.25), r * 0.7)
    pygame.draw.circle(surface, (70, 192, 138), (cx, cy), r * 0.68)
    pygame.draw.circle(surface, (30, 110, 80), (cx, cy), r * 0.62, max(1, d // 2))
    pygame.draw.circle(surface, (18, 60, 44), (cx, cy), r * 0.26)
    if int(time * 1.5 + cx) % 4 == 0:
        g = (cx - r * 0.45, cy - r * 0.5)
        pygame.draw.line(surface, (255, 255, 255), (g[0] - d, g[1]), (g[0] + d, g[1]), max(1, d // 2))
        pygame.draw.line(surface, (255, 255, 255), (g[0], g[1] - d), (g[0], g[1] + d), max(1, d // 2))


def draw_flame(surface: pygame.Surface, x: float, bottom: float, height: float, width: float, time: float,
               d: int) -> None:
    """A jet of fire from a vent: flickering tongues, a hot core, sparks and a glow."""
    x, width = x - width * 0.2, width * 1.4
    glow = soft_glow(int(width * 3.2), int(height * 1.3), (150, 60, 14))
    gw, gh = glow.get_size()
    flicker = 0.85 + 0.15 * math.sin(time * 13 + x)
    if flicker < 1:
        glow = glow.copy()
        glow.fill((round(255 * flicker),) * 3, special_flags=pygame.BLEND_MULT)
    surface.blit(glow, (x + width / 2 - gw / 2, bottom - gh * 0.8), special_flags=pygame.BLEND_ADD)
    layers = (((200, 52, 20), 1.0, 1.0), ((246, 128, 34), 0.78, 0.86), ((255, 204, 90), 0.52, 0.66),
              ((255, 246, 212), 0.26, 0.4))
    centre = x + width / 2
    for i, (colour, wide, tall) in enumerate(layers):
        half = width / 2 * wide
        tongues = 3
        pts = [(centre - half, bottom)]
        for k in range(tongues):
            f0, f1 = k / tongues, (k + 0.5) / tongues
            flick = 0.75 + 0.25 * math.sin(time * (17 + 3 * k) + i * 1.3 + x * 0.1 + k * 2.1)
            tip_height = height * tall * flick * (0.7 + 0.3 * math.sin(math.pi * f1))
            sway = math.sin(time * 11 + k + i) * width * 0.08
            pts.append((centre - half + 2 * half * f0 + sway * 0.5, bottom - tip_height * 0.45))
            pts.append((centre - half + 2 * half * f1 + sway, bottom - tip_height))
        pts.append((centre + half, bottom - height * tall * 0.3))
        pts.append((centre + half, bottom))
        pygame.draw.polygon(surface, colour, pts)
    for k in range(4):
        rise = (time * 1.6 + k * 0.27) % 1
        sx = centre + math.sin(time * 7 + k * 2.4) * width * 0.4 * rise
        sy = bottom - rise * height * 1.15
        size = max(1, round(d * (1 - rise))) + 1
        surface.fill((255, 226, 140), (sx, sy, size, size))


class BladeArt:
    """A spinning saw blade, drawn in a few turning steps."""

    STEPS = 6

    def __init__(self, detail: int) -> None:
        self.d = detail
        self.frames = [self._frame(k) for k in range(self.STEPS)]

    def _frame(self, k: int) -> pygame.Surface:
        d = self.d
        r = 4.2 * d
        size = int(2 * r + 2 * d)
        s = pygame.Surface((size, size), pygame.SRCALPHA)
        c = size / 2
        angle = k * (2 * math.pi / 8) / self.STEPS
        teeth = 8
        pts = []
        for i in range(teeth * 2):
            a = angle + i * math.pi / teeth
            rr = r if i % 2 == 0 else r * 0.74
            pts.append((c + math.cos(a) * rr, c + math.sin(a) * rr))
        pygame.draw.polygon(s, (60, 62, 72), [(c + (x - c) * 1.08, c + (y - c) * 1.08) for x, y in pts])
        pygame.draw.polygon(s, (178, 182, 196), pts)
        pygame.draw.circle(s, (210, 214, 226), (c - r * 0.15, c - r * 0.15), r * 0.6)
        pygame.draw.circle(s, (150, 154, 170), (c, c), r * 0.6, max(1, d // 2))
        pygame.draw.arc(s, (255, 255, 255), (c - r * 0.5, c - r * 0.5, r, r), 2.2 + angle, 3.4 + angle, max(1, d // 2))
        pygame.draw.circle(s, (60, 62, 72), (c, c), r * 0.22)
        pygame.draw.circle(s, (120, 124, 140), (c, c), r * 0.12)
        return s

    def blit(self, surface: pygame.Surface, cx: float, cy: float, time: float) -> None:
        frame = self.frames[int(time * 30) % self.STEPS]
        surface.blit(frame, (round(cx - frame.get_width() / 2), round(cy - frame.get_height() / 2)))
