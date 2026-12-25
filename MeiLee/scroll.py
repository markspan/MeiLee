"""The title screen's hanging scroll, with the backstory drifting up it.

The scroll is drawn as one would hang on a wall: a wooden rod and its cord
at the top, a silk mounting with a gold brocade and two hanging ribbons,
aged paper, and a heavy roller with jade knobs at the bottom. When the title
appears the roller drops and the scroll unrolls (the roller turns as it
goes); then the story from ``data/story.txt`` drifts slowly up the paper,
fading in at the bottom and out at the top, and starts again once it has
passed. Sizes are in world units; ``detail`` is pixels per unit.

The pages of the monastery's chronicle (``data/chronicle.txt``), found in
books during the game, are shown on cards of the same paper
(:class:`PageCards`).
"""

from __future__ import annotations

import math
import random
from collections.abc import Callable
from dataclasses import dataclass
from importlib import resources

import numpy as np
import pygame

from .palette import shade
from .raster import opaque
from .scenery import noise, surface_from
from .script import Script, wrap_to_width

UNROLL_TIME = 1.6          # s for the roller to drop
SCROLL_SPEED = 9.0         # units per second the story drifts up
PAUSE = 2.0                # s between the end of the story and its next start
FADE = 12                  # units over which the text fades at the paper's edges

INK = (52, 34, 24)
RED_INK = (170, 38, 30)
PAPER = (230, 210, 164)
SILK = (28, 72, 76)
GOLD = (218, 176, 86)
WOOD = (112, 64, 34)
JADE = (72, 176, 124)

# Layout in units, from the top of the rod.
ROD_H, TOP_BAND, PAPER_H, BOTTOM_BAND, ROLLER_H = 3, 9, 80, 7, 6
SILK_W, PAPER_W, ROD_W = 170, 150, 176
TEXT_PAD = 7


@dataclass(frozen=True, slots=True)
class Line:
    """One line on the scroll."""

    text: str
    kind: str              # "heading", "text", "red" or "gap"


def load_story(text: str | None = None) -> list[tuple[str, str]]:
    """Paragraphs of the backstory as (kind, text), kind "heading", "text" or "red"."""
    if text is None:
        text = resources.files(__package__).joinpath("data/story.txt").read_text(encoding="utf-8")
    paragraphs: list[tuple[str, str]] = []
    current: list[str] = []

    def close() -> None:
        if current:
            paragraphs.append(("text", " ".join(current)))
            current.clear()

    for raw in text.splitlines():
        line = raw.strip()
        if line.startswith(";"):
            continue
        if not line:
            close()
        elif line.startswith("#"):
            close()
            paragraphs.append(("heading", line.lstrip("# ").strip()))
        elif line.startswith("!"):
            close()
            paragraphs.append(("red", line.lstrip("! ").strip()))
        else:
            current.append(line)
    close()
    return paragraphs


def load_chronicle(text: str | None = None) -> list[tuple[str, list[str]]]:
    """The pages of the chronicle as (heading, paragraphs)."""
    if text is None:
        text = resources.files(__package__).joinpath("data/chronicle.txt").read_text(encoding="utf-8")
    pages: list[tuple[str, list[str]]] = []
    for kind, words in load_story(text):
        if kind == "heading":
            pages.append((words, []))
        elif pages:
            pages[-1][1].append(words)
    return pages


def paint_paper(w: int, h: int, d: int, rng: random.Random) -> pygame.Surface:
    """Aged paper: stains, fibres, a darker edge, yellowed patches and faint folds."""
    nrng = np.random.default_rng(rng.randrange(1 << 30))
    base = np.array(PAPER, np.float32)
    stains = noise(w, h, 30 * d, nrng)
    fibres = noise(w, -(-h // 6), 2 * d, nrng).repeat(6, axis=0)[:h]
    ys, xs = np.mgrid[0:h, 0:w]
    edge = np.minimum(np.minimum(xs, w - 1 - xs) / (10 * d), np.minimum(ys, h - 1 - ys) / (8 * d))
    vignette = 0.78 + 0.22 * np.clip(edge, 0, 1) ** 0.6
    tone = (0.9 + 0.12 * stains + 0.05 * fibres) * vignette
    rgb = base[None, None, :] * tone[..., None]
    rgb[..., 2] *= 0.94 + 0.06 * stains                     # older patches go yellow
    for _ in range(4):
        cx, cy, r = rng.uniform(0, w), rng.uniform(0, h), rng.uniform(6, 16) * d
        spot = np.exp(-((xs - cx) ** 2 + (ys - cy) ** 2) / (2 * r * r))[..., None]
        rgb *= 1 - 0.12 * spot * np.array([0.6, 0.8, 1.0], np.float32)
    paper = surface_from(np.clip(rgb, 0, 255).astype(np.uint8))
    for k in range(1, 3):                                    # faint fold marks
        y = k * h // 3
        paper.fill(shade(PAPER, 0.94), (0, y, w, max(1, d // 3)))
        paper.fill(shade(PAPER, 1.02), (0, y + max(1, d // 3), w, max(1, d // 3)))
    return paper


def layout_story(paragraphs: list[tuple[str, str]], wrap: Callable[[str], list[str]]) -> list[Line]:
    """The story as lines on the scroll: headings and red lines alone, paragraphs wrapped by ``wrap``."""
    out: list[Line] = []
    for kind, text in paragraphs:
        if kind == "heading":
            out += [Line(text, "heading"), Line("", "gap")]
        elif kind == "red":
            out.append(Line(text, "red"))
        else:
            out += [Line(t, "text") for t in wrap(text)] + [Line("", "gap")]
    return out


class Scroll:
    """Draws the hanging scroll; build once per detail, then :meth:`draw` every frame."""

    def __init__(self, detail: int, paragraphs: list[tuple[str, str]] | None = None) -> None:
        self.d = d = detail
        self.text_width = (PAPER_W - 2 * TEXT_PAD) * d
        self.hands = {"text": Script(7.2 * d, INK, seed=11), "red": Script(7.8 * d, RED_INK, seed=12),
                      "heading": Script(10.5 * d, RED_INK, seed=13)}
        body = self.hands["text"]
        self.lines = layout_story(paragraphs if paragraphs is not None else load_story(),
                                  lambda text: wrap_to_width(text, self.text_width, body))
        rng = random.Random(1987)
        self.body = self._body(rng)
        self.text = self._text(rng)
        self.window = pygame.Rect((SILK_W - PAPER_W) // 2 * d + TEXT_PAD * d, (TOP_BAND + 2) * d,
                                  (PAPER_W - 2 * TEXT_PAD) * d, (PAPER_H - 4) * d)
        self.mask = self._mask(self.window.size)

    # ------------------------------------------------------------ pieces
    def _paper(self, w: int, h: int, rng: random.Random) -> pygame.Surface:
        return paint_paper(w, h, self.d, rng)

    def _body(self, rng: random.Random) -> pygame.Surface:
        """Silk mounting with the paper in it (rod and roller are drawn separately)."""
        d = self.d
        w, h = SILK_W * d, (TOP_BAND + PAPER_H + BOTTOM_BAND) * d
        body = opaque((w, h))
        for y in range(h):
            body.fill(shade(SILK, 0.92 + 0.12 * math.sin(math.pi * y / h)), (0, y, w, 1))
        motif = shade(SILK, 1.45)
        step = 6 * d
        for y in range(step // 2, h, step):
            for x in range(step // 2 + (step // 2 if (y // step) % 2 else 0), w, step):
                pygame.draw.polygon(body, motif, [(x, y - d), (x + d, y), (x, y + d), (x - d, y)], max(1, d // 3))
        px0 = (SILK_W - PAPER_W) // 2 * d
        paper_rect = pygame.Rect(px0, TOP_BAND * d, PAPER_W * d, PAPER_H * d)
        pygame.draw.rect(body, GOLD, paper_rect.inflate(3 * d, 3 * d), max(1, d // 2))
        pygame.draw.rect(body, shade(SILK, 0.6), paper_rect.inflate(d, d))
        body.blit(self._paper(*paper_rect.size, rng), paper_rect)
        for fx in (0.36, 0.64):                                  # the two hanging ribbons
            ribbon = pygame.Rect(round(w * fx) - 2 * d, 0, 4 * d, TOP_BAND * d - d)
            body.fill(shade(SILK, 0.75), ribbon)
            body.fill(GOLD, (ribbon.x, 0, max(1, d // 3), ribbon.h))
            body.fill(GOLD, (ribbon.right - max(1, d // 3), 0, max(1, d // 3), ribbon.h))
            body.fill(GOLD, (ribbon.x, ribbon.bottom - max(1, d // 2), ribbon.w, max(1, d // 2)))
        return body

    def _text(self, rng: random.Random) -> pygame.Surface:
        """The whole story in ink, top to bottom, ending with a seal."""
        d, width = self.d, self.text_width
        rows: list[tuple[pygame.Surface | None, int, bool]] = []
        for ln in self.lines:
            if ln.kind == "gap":
                rows.append((None, self.hands["text"].line_height // 2, False))
                continue
            hand = self.hands[ln.kind]
            line = hand.render(ln.text)
            if line.get_width() > width:
                line = pygame.transform.smoothscale_by(line, width / line.get_width())
            rows.append((line, round(hand.line_height * 0.86), ln.kind != "text"))
        height = sum(h for _, h, _ in rows) + 30 * d
        surface = pygame.Surface((width, height), pygame.SRCALPHA)
        y = 0
        for line, h, centred in rows:
            if line is not None:
                surface.blit(line, ((width - line.get_width()) // 2 if centred else 0, y))
            y += h
        self._stamp(surface, width // 2, y + 6 * d, rng)
        return surface

    def _stamp(self, surface: pygame.Surface, cx: int, top: int, rng: random.Random) -> None:
        """A square red seal with a carved mountain and river, slightly worn."""
        d = self.d
        size = 14 * d
        stamp = pygame.Surface((size, size), pygame.SRCALPHA)
        stamp.fill((*RED_INK, 235))
        carve = (*PAPER, 0)
        pygame.draw.rect(stamp, carve, stamp.get_rect().inflate(-2 * d, -2 * d), max(1, d // 2))
        peaks = [(2.5 * d, 9 * d), (5 * d, 4 * d), (7 * d, 7 * d), (9 * d, 3 * d), (11.5 * d, 9 * d)]
        pygame.draw.lines(stamp, carve, False, peaks, max(1, d // 2) + 1)
        river = [(2.5 * d + k * d, 11 * d + math.sin(k) * d * 0.6) for k in range(10)]
        pygame.draw.lines(stamp, carve, False, river, max(1, d // 2))
        for _ in range(size * size // (6 * d)):                 # worn spots
            x, y = rng.randrange(size), rng.randrange(size)
            stamp.fill((0, 0, 0, 0), (x, y, max(1, d // 2), max(1, d // 2)))
        surface.blit(stamp, (cx - size // 2, top))

    @staticmethod
    def _mask(size: tuple[int, int]) -> pygame.Surface:
        """White with alpha fading to nothing at the top and bottom (multiplied onto the text)."""
        w, h = size
        mask = pygame.Surface(size, pygame.SRCALPHA)
        mask.fill((255, 255, 255, 255))
        alpha = pygame.surfarray.pixels_alpha(mask)
        fade = max(1, min(h // 3, round(h * FADE / PAPER_H)))
        ramp = np.linspace(0, 255, fade).astype(np.uint8)
        alpha[:, :fade] = ramp[None, :]
        alpha[:, h - fade:] = ramp[::-1][None, :]
        del alpha
        return mask

    # -------------------------------------------------------------- draw
    def height(self) -> int:
        return (ROD_H + TOP_BAND + PAPER_H + BOTTOM_BAND + ROLLER_H) * self.d

    def draw(self, target: pygame.Surface, centre_x: int, top: int, time: float) -> None:
        """Draw the scroll hanging from ``top`` (pixels), ``time`` seconds after the title appeared."""
        d = self.d
        opened = 1 - (1 - min(1.0, time / UNROLL_TIME)) ** 3
        shown = round(self.body.get_height() * opened)
        left = centre_x - self.body.get_width() // 2
        body_top = top + ROD_H * d
        shadow = pygame.Surface((self.body.get_width() + 4 * d, shown + 8 * d), pygame.SRCALPHA)
        shadow.fill((0, 0, 0, 70))
        target.blit(shadow, (left + d, body_top + 2 * d))
        target.blit(self.body, (left, body_top), (0, 0, self.body.get_width(), shown))
        if time > UNROLL_TIME:
            self._story(target, left, body_top, time - UNROLL_TIME)
        self._rod(target, centre_x, top)
        self._roller(target, centre_x, body_top + shown, shown)

    def _story(self, target: pygame.Surface, left: int, body_top: int, time: float) -> None:
        d = self.d
        window = self.window
        travel = window.h + self.text.get_height()
        period = travel / (SCROLL_SPEED * d) + PAUSE
        offset = window.h - (time % period) * SCROLL_SPEED * d
        view = pygame.Surface(window.size, pygame.SRCALPHA)
        view.blit(self.text, (0, round(offset)))
        view.blit(self.mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
        target.blit(view, (left + window.x, body_top + window.y))

    def _rod(self, target: pygame.Surface, cx: int, top: int) -> None:
        d = self.d
        rod = pygame.Rect(cx - ROD_W * d // 2, top, ROD_W * d, ROD_H * d)
        hook = (cx, top - 5 * d)
        for x in (rod.x + 22 * d, rod.right - 22 * d):
            pygame.draw.line(target, (64, 40, 30), (x, rod.y), hook, max(1, d // 2) + 1)
        pygame.draw.circle(target, GOLD, hook, max(2, d))
        for k in range(rod.h):
            f = 0.7 + 0.6 * math.sin(math.pi * (k + 0.5) / rod.h)
            target.fill(shade(WOOD, f), (rod.x, rod.y + k, rod.w, 1))
        for x in (rod.x, rod.right - 2 * d):
            target.fill(shade(WOOD, 0.5), (x, rod.y, 2 * d, rod.h))

    def _roller(self, target: pygame.Surface, cx: int, top: int, unrolled: int) -> None:
        d = self.d
        roller = pygame.Rect(cx - (SILK_W + 4) * d // 2, top, (SILK_W + 4) * d, ROLLER_H * d)
        for k in range(roller.h):
            f = 0.55 + 0.75 * math.sin(math.pi * (k + 0.5) / roller.h)
            target.fill(shade(WOOD, f), (roller.x, roller.y + k, roller.w, 1))
        turn = unrolled / (roller.h / 2)                        # the roller turns as the paper comes off it
        for k in range(3):
            a = turn + k * 2 * math.pi / 3
            if math.cos(a) > 0.2:
                y = roller.centery + math.sin(a) * roller.h / 2 * 0.85
                target.fill(shade(WOOD, 0.6), (roller.x, round(y), roller.w, max(1, d // 3)))
        for side in (-1, 1):
            x = roller.centerx + side * (roller.w // 2 + 3 * d)
            ring = pygame.Rect(0, 0, 2 * d, roller.h + 2 * d)
            ring.center = (roller.centerx + side * (roller.w // 2 + d), roller.centery)
            target.fill(GOLD, ring)
            knob = pygame.Rect(0, 0, 6 * d, roller.h + 4 * d)
            knob.center = (x + side * d, roller.centery)
            pygame.draw.rect(target, shade(JADE, 0.55), knob, border_radius=2 * d)
            pygame.draw.rect(target, JADE, knob.inflate(-d, -d), border_radius=2 * d)
            target.fill(shade(JADE, 1.5), (knob.x + d, knob.y + d, max(1, d // 2) + 1, knob.h - 2 * d))


class PageCards:
    """Pages of the chronicle on cards of aged paper in a silk border, each drawn once and kept."""

    WIDTH = 228            # units
    PAD = 9                # units of paper around the text
    BORDER = 4             # units of silk around the paper

    def __init__(self, detail: int, pages: list[tuple[str, list[str]]] | None = None) -> None:
        self.d = detail
        self.pages = pages if pages is not None else load_chronicle()
        self.body = Script(6.6 * detail, INK, seed=21)
        self.heading = Script(8.6 * detail, RED_INK, seed=22)
        self._cards: dict[int, pygame.Surface] = {}

    def __len__(self) -> int:
        return len(self.pages)

    def card(self, index: int) -> pygame.Surface:
        """The card for a page (the last page again past the end)."""
        index = max(0, min(index, len(self.pages) - 1))
        if index not in self._cards:
            self._cards[index] = self._make(*self.pages[index], random.Random(index * 7 + 3))
        return self._cards[index]

    def _make(self, heading: str, paragraphs: list[str], rng: random.Random) -> pygame.Surface:
        d = self.d
        inner = (self.WIDTH - 2 * (self.PAD + self.BORDER)) * d
        rows: list[tuple[pygame.Surface | None, int]] = [(self.heading.render(heading), self.heading.line_height)]
        rows.append((None, self.body.line_height // 3))
        for k, paragraph in enumerate(paragraphs):
            if k:
                rows.append((None, self.body.line_height // 3))
            rows += [(self.body.render(line), round(self.body.line_height * 0.86))
                     for line in wrap_to_width(paragraph, inner, self.body)]
        text_h = sum(h for _, h in rows)
        w = self.WIDTH * d
        h = text_h + 2 * (self.PAD + self.BORDER) * d - 2 * d
        card = pygame.Surface((w, h), pygame.SRCALPHA)
        pygame.draw.rect(card, shade(SILK, 0.7), card.get_rect(), border_radius=3 * d)
        pygame.draw.rect(card, SILK, card.get_rect().inflate(-d, -d), border_radius=3 * d)
        paper_rect = card.get_rect().inflate(-2 * self.BORDER * d, -2 * self.BORDER * d)
        pygame.draw.rect(card, GOLD, paper_rect.inflate(2 * d, 2 * d), max(1, d // 2))
        card.blit(paint_paper(*paper_rect.size, d, rng), paper_rect)
        y = paper_rect.y + (self.PAD - 3) * d
        for k, (line, line_h) in enumerate(rows):
            if line is not None:
                x = (w - line.get_width()) // 2 if k == 0 else paper_rect.x + self.PAD * d
                card.blit(line, (x, y))
            y += line_h
        return card
