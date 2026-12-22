"""The panel on the right of the editor's window."""

from __future__ import annotations

from functools import partial

import pygame

from ..level import GATE_GROUPS, SIDES, layout
from ..palette import DIM, HUD_BG, HUD_LINE, JADE, PALETTES, RED, TEXT, mix, shade
from .catalogue import BLOCKS, BY_CHAR, GROUPS
from .view import ARROW_SIGNS, HAND, PANEL_W, TOP_BAR, Tab, View
from .widgets import EDGE, FACE, LINE

PITCH, PER_ROW = 35, 9           # the palette's squares
SWATCH = PITCH - 3
MARGIN = 13
HAND_ABOUT = "Drag any figure, prop or treasure to another place."


class Panel(View):
    """The three tabs on the right: blocks, this room, and the world."""

    def draw(self) -> None:
        x0 = self.editor.room_size[0]
        self.screen.fill(shade(HUD_BG, 1.4), (x0, TOP_BAR, PANEL_W, self.screen.get_height() - TOP_BAR))
        width = (PANEL_W - 2 * MARGIN) // len(Tab)
        for i, tab in enumerate(Tab):
            words = f"{tab.value} {len(self.doc.problems)}!" if tab is Tab.WORLD and self.doc.problems else tab.value
            self.ui.button(words, pygame.Rect(x0 + MARGIN + i * width, TOP_BAR + 8, width - 4, 28),
                           partial(self.editor.show, tab), on=self.editor.tab is tab,
                           colour=RED if words.endswith("!") else TEXT)
        painters = {Tab.BLOCKS: self._blocks, Tab.ROOM: self._room, Tab.WORLD: self._world}
        painters[self.editor.tab](x0 + MARGIN, TOP_BAR + 46)

    def _blocks(self, x0: int, y: int) -> None:
        """Every block there is, by group, and what the chosen one does."""
        ui, theme = self.ui, self.doc.draft.theme
        slot, wrapped = 0, False
        for group in GROUPS:
            members = [b.char for b in BLOCKS if b.group == group]
            if group == GROUPS[0]:
                members.insert(0, HAND)
            if slot and (wrapped or slot + len(members) > PER_ROW):          # no room beside the last group
                y, slot, wrapped = y + PITCH + LINE + 4, 0, False
            ui.label(group, x0 + slot * PITCH, y, DIM)
            for char in members:
                if slot == PER_ROW:
                    y, slot, wrapped = y + PITCH, 0, True
                self._swatch(char, pygame.Rect(x0 + slot * PITCH, y + LINE, SWATCH, SWATCH), theme)
                slot += 1
        y += PITCH + LINE + 12
        block = BY_CHAR.get(self.editor.selected)
        ui.label(block.name if block else "The hand", x0, y, HUD_LINE)
        key = self.editor.selected if block else "Tab"
        ui.label(f"Key {key}", x0 + PANEL_W - 2 * MARGIN - ui.text.width(f"Key {key}", 2), y, DIM)
        y = ui.paragraph(block.about if block else HAND_ABOUT, x0, y + LINE + 2, PANEL_W - 2 * MARGIN) + 10
        for words in ("Right button: erase", "Shift+drag: rectangle", "Ctrl+click: fill area",
                      "Middle click: pick"):
            ui.label(words, x0, y, DIM)
            y += LINE

    def _swatch(self, char: str, rect: pygame.Rect, theme: str) -> None:
        block = BY_CHAR.get(char)
        over = self.ui.zone(rect, partial(self.editor.choose, char) if block else self.editor.toggle_hand,
                            f"{block.name}: {block.about}" if block else f"The hand (Tab): {HAND_ABOUT}")
        if char == HAND:
            _paint_hand(self.screen, rect)
        else:
            self.screen.blit(self.swatches.get(char, theme), rect)
            if char == ".":
                pygame.draw.line(self.screen, RED, rect.move(5, 5).topleft, rect.move(-6, -6).bottomright, 2)
        chosen = char == self.editor.selected
        pygame.draw.rect(self.screen, HUD_LINE if chosen or over else (60, 60, 80), rect.inflate(2, 2),
                         3 if chosen else 1)

    def _room(self, x0: int, y: int) -> None:
        """This room: its name, its look, the gates it helps to open and the ways out."""
        ui, doc, draft = self.ui, self.doc, self.doc.draft
        width = PANEL_W - 2 * MARGIN
        ui.button(draft.name, pygame.Rect(x0, y, width, 28), self.editor.start_typing, "Rename this room (F2)")
        y += 36
        frame = pygame.Rect(x0, y, width, round(width * 11 / 20))
        still, _ = self.stills.room(draft.room(), doc.versions.get(draft.key, 0))
        over = ui.zone(frame, self.editor.toggle_look, "Choose the light, backdrop, bricks and grass (F8)")
        self.screen.blit(pygame.transform.smoothscale(still, frame.size), frame)
        pygame.draw.rect(self.screen, HUD_LINE if over else EDGE, frame.inflate(4, 4), 2)
        ui.button("Done" if self.editor.choosing_look else "Change the look",
                  pygame.Rect(frame.x + 40, frame.bottom - 34, width - 80, 26), self.editor.toggle_look,
                  "Choose the light, backdrop, bricks and grass (F8)", on=True)
        y = frame.bottom + 14
        ui.label("Clearing it helps to open", x0, y, DIM)
        size = (width + 4) // 8
        for i, group in enumerate(GATE_GROUPS):
            rect = pygame.Rect(x0 + i % 8 * size, y + LINE + 2 + i // 8 * 30, size - 4, 26)
            ui.button(group, rect, partial(doc.toggle_unlock, group),
                      f"Whether this room must be cleared for gate {group}", on=group in draft.unlocks)
        y += LINE + 72
        ui.label("Ways out", x0, y, DIM)
        y += LINE + 2
        for side in SIDES:
            target = draft.exits.get(side)
            words = f"{ARROW_SIGNS[side]} {doc.drafts[target].name}" if target in doc.drafts else \
                f"{ARROW_SIGNS[side]} + a room {side}"
            action = partial(doc.goto, target) if target else partial(doc.extend, side)
            ui.button(words, pygame.Rect(x0, y, width, 26), action,
                      "Go there" if target else f"Make a room {side}, or link the one that lies there",
                      colour=TEXT if target else DIM)
            y += 30
        ui.button("Remove this room", pygame.Rect(x0, y + 8, width, 26), doc.remove,
                  "Take this room out of the map (undo brings it back)", colour=RED)

    def _world(self, x0: int, y: int) -> None:
        """The whole map, and everything that is wrong with it."""
        ui, doc = self.ui, self.doc
        width = PANEL_W - 2 * MARGIN
        problems = doc.problems
        bad = {p.split(":")[0] for p in problems}
        places = layout(doc.rooms())
        columns = max((x for x, _ in places.values()), default=0) + 1
        cw = min(39, width // columns)
        ch = cw * 2 // 3
        for key, (x, row) in places.items():
            draft = doc.drafts[key]
            rect = pygame.Rect(x0 + x * cw, y + row * ch, cw - 4, ch - 4)
            over = ui.zone(rect, partial(doc.goto, key), f"Go to {draft.name}")
            p = PALETTES[draft.theme]
            pygame.draw.rect(self.screen, shade(mix(p.top, p.bottom, 0.45), 1.2 if over else 0.85), rect)
            if draft.cells("P"):
                ui.label("P", rect.centerx - 5, rect.centery - 6, TEXT)
            if key in bad:
                pygame.draw.rect(self.screen, RED, rect, 2)
            if key == doc.key:
                pygame.draw.rect(self.screen, HUD_LINE, rect.inflate(4, 4), 2)
        y += (max((row for _, row in places.values()), default=0) + 1) * ch + 10
        ui.label("P: where the game begins", x0, y, DIM)
        y += LINE + 8
        ui.button("Can it be finished?", pygame.Rect(x0, y, width, 28), doc.full_check, "Run all the checks (F5)")
        y += 38
        if not problems:
            ui.label("No problems", x0, y, JADE)
            return
        ui.label(f"{len(problems)} problems (click to go)", x0, y, RED)
        y += LINE + 2
        for problem in problems:
            if y > self.screen.get_height() - 3 * LINE:
                ui.label("...", x0, y, DIM)
                break
            key, _, what = problem.partition(": ")
            top = y
            words = f"{doc.drafts[key].name}: {what}" if key in doc.drafts else problem
            y = ui.paragraph(words, x0, y, width) + 4
            if key in doc.drafts:
                ui.zone(pygame.Rect(x0, top, width, y - top), partial(doc.goto, key), f"Go to {doc.drafts[key].name}")


def _paint_hand(screen: pygame.Surface, rect: pygame.Rect) -> None:
    """The hand's sign: arrows four ways."""
    pygame.draw.rect(screen, FACE, rect)
    cx, cy = rect.center
    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        tip = (cx + dx * 12, cy + dy * 12)
        pygame.draw.line(screen, TEXT, (cx, cy), (cx + dx * 9, cy + dy * 9), 2)
        pygame.draw.polygon(screen, TEXT, [tip, (tip[0] - dx * 5 + dy * 4, tip[1] - dy * 5 + dx * 4),
                                           (tip[0] - dx * 5 - dy * 4, tip[1] - dy * 5 - dx * 4)])
