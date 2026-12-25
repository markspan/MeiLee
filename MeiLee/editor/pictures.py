"""How blocks and rooms look in the editor: things at their place, swatches, stills and pictures to choose from."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace

import pygame

from ..animation import Pose
from ..blockart import BlockArt
from ..figures import FigureDrawer
from ..items import Loot
from ..level import BRICKS, COLUMNS, FIELD_H, FIELD_W, GATE_GROUPS, GRASSES, ROWS, TILE, Room, make_room
from ..palette import PALETTES, Colour, mix, shade
from ..props import PropArt
from ..raster import opaque
from ..river import hide_look, surface_row
from ..scenery import BladeArt, TileArt, backdrop, draw_seal, paint_tiles, render_static, room_seed
from ..text import Text
from ..waterside import RiverArt, Water

FIGURES = {"c": "crow", "g": "golem", "W": "warden", "t": "archer", "R": "chariot", "P": "mei", "p": "mei"}
TREASURES = {"f": Loot.PEACH, "a": Loot.CHARM}
#: Blocks the still picture of a room already shows.
IN_THE_STILL = frozenset(".#=H%~^vid")
GATE_LETTER: Colour = (255, 240, 200)


class Pictures:
    """Draws any block of the map at one detail; keeps what it has painted."""

    def __init__(self, detail: int) -> None:
        self.d, self.t = detail, TILE * detail
        self.text = Text()
        self.figures = FigureDrawer(detail)
        self.props, self.river, self.blade = PropArt(detail), RiverArt(detail), BladeArt(detail)
        self._tiles: dict[str, TileArt] = {}
        self._blocks: dict[str, BlockArt] = {}

    def tiles(self, theme: str) -> TileArt:
        return self._tiles.setdefault(theme, TileArt(theme, self.d))

    def blocks(self, theme: str) -> BlockArt:
        return self._blocks.setdefault(theme, BlockArt(theme, self.d))

    def draw(self, canvas: pygame.Surface, char: str, cell: tuple[int, int], room: Room, time: float = 0.0,
             at: tuple[int, int] | None = None) -> None:
        """A block of ``room`` at its cell, or at another place on the canvas (``at``, its cell's top left)."""
        (col, row), t = cell, self.t
        x, y = at if at is not None else (col * t, row * t)
        theme = room.theme
        if char in FIGURES:
            self._figure(canvas, char, 1 if col < COLUMNS // 2 else -1, x + t // 2, y + t)
        elif char in GATE_GROUPS:
            canvas.blit(self.tiles(theme).gate(), (x, y))
            px = max(1, t // 12)
            self.text.draw(canvas, char, x + (t - 5 * px) // 2, y + (t - 7 * px) // 2, GATE_LETTER, px, shadow=True)
        elif char == "o":
            draw_seal(canvas, x + t / 2, y + t / 2, time, self.d)
        elif char == "b":
            self.blade.blit(canvas, x + t / 2, y + t / 2, time)
        elif char in "jl":
            hanging = self.blocks(theme).icicle(col % 4) if char == "j" else self.blocks(theme).lantern()
            canvas.blit(hanging, (x + (t - hanging.get_width()) // 2, y))
        elif char == "w":
            veil = pygame.Surface((t, t), pygame.SRCALPHA)
            veil.fill((58, 128, 146, 150))
            canvas.blit(veil, (x, y))
        elif char == "m":
            punt = self.river.punt()
            canvas.blit(punt, (x + (t - punt.get_width()) // 2, y + t - round(punt.get_height() * 0.55)))
        elif picture := self._standing(char, theme, room.key, col, row):
            canvas.blit(picture, (x + (t - picture.get_width()) // 2, y + t - picture.get_height()))

    def _figure(self, canvas: pygame.Surface, char: str, facing: int, x: float, y: float) -> None:
        pose = Pose("stand", 0, facing)
        if char == "W":
            self.figures.blit(canvas, "warden_body", pose, x, y)
        if char != "p":
            self.figures.blit(canvas, FIGURES[char], pose, x, y)
            return
        ghost, (ax, ay) = self.figures.figure("mei", pose)              # a waypoint: Mei Lee as she may be one day
        ghost = ghost.copy()
        ghost.fill((90, 220, 170, 130), special_flags=pygame.BLEND_RGBA_MULT)
        canvas.blit(ghost, (x - ax, y - ay))

    def _standing(self, char: str, theme: str, key: str, col: int, row: int) -> pygame.Surface | None:
        """The picture of a tile, a prop or a treasure, which all stand on their cell's lower edge."""
        tiles, blocks, props = self.tiles(theme), self.blocks(theme), self.props
        makers: dict[str, Callable[[], pygame.Surface]] = {
            "#": lambda: tiles.stone(0), "=": tiles.platform, "H": tiles.ladder, "%": tiles.net,
            "~": lambda: tiles.vine(row), "^": tiles.spikes, "v": tiles.vent, "i": lambda: blocks.ice(col % 4),
            "d": lambda: blocks.drum(first=True, last=True), "-": lambda: blocks.ledge((col * 7 + row) % 4),
            "x": lambda: props.crate(theme, col + row), "k": lambda: props.barrel(theme),
            "s": lambda: props.lectern(read=False),
            "h": lambda: self.river.hide(hide_look(key, col, row), searched=False),
            "n": lambda: self.river.hide(hide_look(key, col, row), searched=True),
        }
        if char in TREASURES:
            return props.treasure(TREASURES[char])
        return makers[char]() if char in makers else None


class Swatches:
    """Small pictures of the blocks for the palette: each thing whole, as large as fits."""

    DETAIL = 3

    def __init__(self, size: int) -> None:
        self.size = size
        self.pictures = Pictures(self.DETAIL)
        self._kept: dict[tuple[str, str], pygame.Surface] = {}

    def get(self, char: str, theme: str) -> pygame.Surface:
        key = (char, theme)
        if key not in self._kept:
            self._kept[key] = self._paint(char, theme)
        return self._kept[key]

    def _paint(self, char: str, theme: str) -> pygame.Surface:
        size, p = self.size, PALETTES[theme]
        swatch = opaque((size, size))
        swatch.fill(shade(mix(p.top, p.bottom, 0.5), 0.8))
        if char in GATE_GROUPS:                                           # its letter is what matters
            gate = self.pictures.tiles(theme).gate()
            swatch.blit(pygame.transform.smoothscale(gate, (size, size)), (0, 0))
            self.pictures.text.draw(swatch, char, (size - 10) // 2, (size - 14) // 2, GATE_LETTER, 2, shadow=True)
            return swatch
        wide = pygame.Surface((90 * self.DETAIL, 80 * self.DETAIL), pygame.SRCALPHA)
        room = make_room("swatch", "", theme, [], {}, ())
        cell = (COLUMNS - 1, 0) if char == "W" else (0, 0)                  # the Warden faces left: his front stays in
        self.pictures.draw(wide, char, cell, room, at=(45 * self.DETAIL, 40 * self.DETAIL))
        box = wide.get_bounding_rect()
        if box.w and box.h:
            if box.w > 1.4 * box.h:                                       # long things: show the front
                box.w = round(1.4 * box.h)
            scale = min((size - 4) / box.w, (size - 4) / box.h, 1.35)
            small = pygame.transform.smoothscale(wide.subsurface(box), (max(1, round(box.w * scale)),
                                                                        max(1, round(box.h * scale))))
            swatch.blit(small, ((size - small.get_width()) // 2, (size - small.get_height()) // 2))
        return swatch


class Stills:
    """Pictures of whole rooms: the one being edited, and small ones to choose a look from."""

    def __init__(self, detail: int, volcano_chance: float) -> None:
        self.d, self.volcano_chance = detail, volcano_chance
        self._rooms: dict[str, tuple[int, pygame.Surface, Water | None]] = {}
        self._behind: tuple[tuple[str, str, str], pygame.Surface] | None = None
        self._choices: dict[tuple, pygame.Surface] = {}
        self._waiting: list[tuple[tuple, Callable[[], pygame.Surface]]] = []

    def room(self, room: Room, version: int) -> tuple[pygame.Surface, Water | None]:
        """The room's still picture and its water, painted again when the room has changed."""
        kept = self._rooms.get(room.key)
        if kept is None or kept[0] != version:
            water = Water(room, self.d, room_seed(room)) if _has_river(room) else None
            still = self._backdrop(room).copy()
            still.blit(paint_tiles(room, self.d), (0, 0))
            kept = (version, still, water)
            self._rooms[room.key] = kept
        return kept[1], kept[2]

    def _backdrop(self, room: Room) -> pygame.Surface:
        """What lies behind the room, kept while only its tiles change: painting must feel light."""
        look = (room.key, room.theme, room.look("backdrop"))
        if self._behind is None or self._behind[0] != look:
            self._behind = (look, backdrop(room.theme, FIELD_W * self.d, FIELD_H * self.d, room_seed(room), self.d,
                                           self.volcano_chance, room.look("backdrop")))
        return self._behind[1]

    def preview(self, room: Room, version: int, size: tuple[int, int], **look: str) -> pygame.Surface | None:
        """The room as it would be with another theme or backdrop; None until it has been painted."""
        changed = replace(room, theme=look.pop("theme", room.theme), style={**room.style, **look})
        return self._later(("room", room.key, version, changed.theme, changed.look("backdrop"), size),
                           lambda: _small(changed, size, self.volcano_chance))

    def sample(self, theme: str, size: tuple[int, int], **look: str) -> pygame.Surface | None:
        """A piece of wall with other bricks or grass; None until it has been painted."""
        return self._later(("sample", theme, *look.items(), size), lambda: _wall(theme, look, size))

    def _later(self, key: tuple, paint: Callable[[], pygame.Surface]) -> pygame.Surface | None:
        if key not in self._choices and all(key != waiting for waiting, _ in self._waiting):
            self._waiting.append((key, paint))
        return self._choices.get(key)

    def work(self) -> bool:
        """Paint one of the pictures asked for (once a frame, so the window keeps moving); whether there was one."""
        if not self._waiting:
            return False
        key, paint = self._waiting.pop(0)
        if len(self._choices) > 200:
            self._choices.clear()
        self._choices[key] = paint()
        return True


def _has_river(room: Room) -> bool:
    """Whether the water is a proper river: surfaces drawn halfway through painting it may not be."""
    row = surface_row(room)
    return row is not None and row > 1


def _small(room: Room, size: tuple[int, int], volcano_chance: float) -> pygame.Surface:
    still = render_static(room, 2, volcano_chance)
    if _has_river(room):
        Water(room, 2, room_seed(room)).draw(still, 0.0)
    return pygame.transform.smoothscale(still, size)


def _wall(theme: str, look: dict[str, str], size: tuple[int, int]) -> pygame.Surface:
    """A step of stone with its bricks and what grows on it."""
    assert look.keys() <= {"bricks", "grass"} and set(look.values()) <= {*BRICKS, *GRASSES}
    rows = ["." * COLUMNS] * (ROWS - 5) + ["." * 6 + "#" * (COLUMNS - 6)] * 2 + ["#" * COLUMNS] * 3
    still = render_static(make_room("sample", "", theme, rows, {}, (), look), 3)
    width = 88 * 3
    height = min(round(width * size[1] / size[0]), FIELD_H * 3)
    assert width <= FIELD_W * 3
    return pygame.transform.smoothscale(still.subsurface((18, FIELD_H * 3 - height, width, height)), size)
