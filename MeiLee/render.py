"""Drawing the game at any level of detail: rooms, figures, text, status line, map.

The world is measured in units: the whole picture is 320 x 200 units and a
tile is 8. ``detail`` is pixels per unit, so detail 4 gives a 1280 x 800
picture. A room's layers come from :mod:`MeiLee.ambience` (clouds, birds and
smoke move between them) and are kept for the last few rooms seen; seals,
gates, flames, blades, crates, barrels, books, treasures, discs, figures and
bursts are drawn every frame on top, and a page of the chronicle over it all
while Mei Lee reads.
"""

from __future__ import annotations

import dataclasses
import math
from collections import OrderedDict

import pygame

from . import font
from .ambience import Scene, backdrop_scene, room_scene
from .animation import Pose, enemy_flash, enemy_pose, player_flash, player_pose, player_visible
from .config import BackdropConfig, EndingConfig
from .ending import Cues, Ending
from .figures import FigureDrawer
from .items import Loot
from .level import FIELD_H, FIELD_W, PROPS, TILE, Room, Tile, layout
from .props import PropArt, draw_burst
from .scenery import PALETTES, BladeArt, TileArt, draw_flame, draw_seal, mix, shade
from .scroll import PageCards, Scroll
from .world import SHAKE_TIME, Game, Kind, Mode, Phase

SCREEN_W, SCREEN_H = 320, 200          # units
STATIC_ROOMS_KEPT = 6
SHADOW_ALPHA = 90                      # opacity of the shadow under a figure on the ground
HELD_BARREL = 62                       # units above a Golem's feet where the barrel it heaves sits
STYLE = {Kind.CROW: "crow", Kind.GOLEM: "golem", Kind.WARDEN: "warden", Kind.ARCHER: "archer",
         Kind.CHARIOT: "chariot"}
Colour = tuple[int, int, int]

HUD_BG = (14, 14, 24)
HUD_LINE = (204, 166, 76)
TEXT = (238, 234, 222)
DIM = (150, 148, 160)
JADE = (82, 206, 150)
RED = (222, 70, 60)


class Text:
    """The game's pixel font at any size, cached per character, colour and size."""

    def __init__(self) -> None:
        self._glyphs: dict[tuple[str, Colour, int], pygame.Surface] = {}

    def _glyph(self, char: str, colour: Colour, px: int) -> pygame.Surface:
        key = (char, colour, px)
        if key not in self._glyphs:
            surface = pygame.Surface((font.GLYPH_WIDTH * px, font.GLYPH_HEIGHT * px), pygame.SRCALPHA)
            for gy, row in enumerate(font.glyph(char)):
                for gx, ink in enumerate(row):
                    if ink:
                        surface.fill(colour, (gx * px, gy * px, px, px))
            self._glyphs[key] = surface
        return self._glyphs[key]

    @staticmethod
    def width(text: str, px: int) -> int:
        return font.text_width(text) * px

    def draw(self, target: pygame.Surface, text: str, x: int, y: int, colour: Colour = TEXT, px: int = 2,
             shadow: bool = False) -> None:
        if shadow:
            self.draw(target, text, x + max(1, px // 2), y + max(1, px // 2), (0, 0, 0), px)
        for i, char in enumerate(text):
            target.blit(self._glyph(char, colour, px), (x + i * font.ADVANCE * px, y))

    def centred(self, target: pygame.Surface, text: str, y: int, colour: Colour = TEXT, px: int = 2,
                shadow: bool = True) -> None:
        self.draw(target, text, (target.get_width() - self.width(text, px)) // 2, y, colour, px, shadow)


class Renderer:
    """Draws whole frames; keeps the per-room and per-figure caches."""

    def __init__(self, detail: int = 4, playfield_top: int = 24, backdrops: BackdropConfig | None = None,
                 ending: EndingConfig | None = None):
        self.d = detail
        self.life = backdrops or BackdropConfig()
        self.top = playfield_top * detail
        self.size = (SCREEN_W * detail, SCREEN_H * detail)
        self.text = Text()
        self.figures = FigureDrawer(detail)
        self.icons = FigureDrawer(max(1, detail // 4))
        self.blade = BladeArt(detail)
        self.props = PropArt(detail)
        self._pages: PageCards | None = None
        self._prop_cells: dict[str, list[tuple[int, int, Tile]]] = {}
        self._charm_small: pygame.Surface | None = None
        self._static: OrderedDict[str, Scene] = OrderedDict()
        self._tiles: dict[str, TileArt] = {}
        self._shadows: dict[int, pygame.Surface] = {}
        self._backdrops: dict[str, Scene] = {}
        self._places: dict[str, tuple[int, int]] | None = None
        self._scroll: Scroll | None = None
        self._ending_cfg = ending or EndingConfig()
        self._ending: Ending | None = None

    # ------------------------------------------------------------ helpers
    def u(self, value: float) -> int:
        """Units to pixels."""
        return round(value * self.d)

    def px(self, size: float) -> int:
        """Pixel size of a text 'pixel' for a text size in units (1 = the old 5x7 look)."""
        return max(1, round(size * self.d))

    def forget_rooms(self) -> None:
        """Drop the kept room pictures (after the rooms were edited)."""
        self._static.clear()
        self._prop_cells.clear()
        self._places = None

    def warm(self, budget: float) -> bool:
        """Prepare figure sprites for up to ``budget`` seconds; True once all are ready."""
        return self.figures.warm(budget)

    def static(self, room: Room) -> Scene:
        """A room's picture in layers with its moving parts (kept for the last few rooms)."""
        if room.key in self._static:
            self._static.move_to_end(room.key)
        else:
            self._static[room.key] = room_scene(room, self.d, self.life)
            while len(self._static) > STATIC_ROOMS_KEPT:
                self._static.popitem(last=False)
        return self._static[room.key]

    def tiles(self, theme: str) -> TileArt:
        if theme not in self._tiles:
            self._tiles[theme] = TileArt(theme, self.d)
        return self._tiles[theme]

    def _shadow(self, target: pygame.Surface, x: float, y: float, width_units: float) -> None:
        """A soft dark ellipse on the floor under a figure."""
        width = max(4, self.u(width_units))
        if width not in self._shadows:
            surface = pygame.Surface((width, self.u(3)), pygame.SRCALPHA)
            h = surface.get_height()
            for k in range(4):
                inset = k * width // 10
                pygame.draw.ellipse(surface, (0, 0, 0, SHADOW_ALPHA // 4),
                                    (inset, k * h // 10, width - 2 * inset, h - 2 * (k * h // 10)))
            self._shadows[width] = surface
        shadow = self._shadows[width]
        target.blit(shadow, (round(x - width / 2), round(y - shadow.get_height() / 2)))

    # ------------------------------------------------------------- playing
    def draw_game(self, frame: pygame.Surface, game: Game, paused: bool = False, show_map: bool = False) -> None:
        s, d = game.state, self.d
        room = game.room
        t = s.time
        frame.fill(HUD_BG)
        field = frame.subsurface((0, self.top, self.u(FIELD_W), self.u(FIELD_H)))
        self._scene(field, self.static(room), t)
        art = self.tiles(room.theme)
        tile = TILE * d
        for col, row in game.gates[room.key]:
            kind = game.view.kind(col, row)
            if kind is Tile.GATE:
                field.blit(art.gate(), (col * tile, row * tile))
            elif kind is Tile.LADDER:
                field.blit(art.ladder(), (col * tile, row * tile))
        for col, row in game.seals[room.key] - s.collected[room.key]:
            draw_seal(field, (col + 0.5) * tile, (row + 0.5) * tile, t, d)
        hz = game.cfg.hazards
        for col, row in game.vents[room.key]:
            since = game.vent_since((col, row))
            if game.vent_burning((col, row)):
                draw_flame(field, col * tile + d, row * tile, hz.vent_height * tile, tile - 2 * d, t, d)
            elif since is not None and since < hz.vent_delay:          # catching: a flicker that grows
                lick = (0.25 + 0.5 * since / hz.vent_delay) * tile
                draw_flame(field, col * tile + 2 * d, row * tile, lick, tile - 4 * d, t, d)
        for blade in s.blades:
            self.blade.blit(field, blade.x * d, blade.y * d, t)
        self._draw_things(field, game, t)
        bodies = [e.body for e in s.enemies] + [s.player.body]
        for b in bodies:
            if b.grounded:
                self._shadow(field, b.x * d, b.y * d, b.half_width * 2 + 8)
        for enemy in s.enemies:
            style = "golem_statue" if enemy.mode is Mode.STATUE else STYLE[enemy.kind]
            self.figures.blit(field, style, enemy_pose(enemy, t), enemy.body.x * d, enemy.body.y * d,
                              enemy_flash(enemy))
            if enemy.mode is Mode.WINDUP and enemy.action == "barrel":     # a barrel held overhead
                barrel = self.props.barrel(room.theme)
                x = (enemy.body.x + enemy.body.facing * 2) * d - barrel.get_width() / 2
                field.blit(barrel, (round(x), round((enemy.body.y - HELD_BARREL) * d) - barrel.get_height()))
        for disc in s.discs:
            sprite, (ax, ay) = (self.figures.bolt(disc.vx < 0) if disc.kind == "bolt"
                                else self.figures.disc(int(t * 18)))
            field.blit(sprite, (round(disc.x * d - ax), round(disc.y * d - ay)))
        if player_visible(s.player, t):
            self.figures.blit(field, "mei", player_pose(s.player, t), s.player.body.x * d, s.player.body.y * d,
                              player_flash(s.player))
        for burst in s.bursts:
            draw_burst(field, burst, t, d, self.text)
        if s.shake > 0:                                   # a Golem has landed: the room shakes
            amount = max(1, round(d * 2.5 * s.shake / SHAKE_TIME))
            field.scroll(round(math.sin(t * 93) * amount), round(math.cos(t * 71) * amount * 0.6))
        if s.reading is not None:
            self._draw_page(field, s.reading)
        self._hud(frame, game)
        if show_map or paused:
            self.draw_map(frame, game, "PAUSED" if paused else "")
        if s.phase is Phase.GAME_OVER:
            self.text.centred(frame, "GAME OVER", self.u(92), RED, self.px(3))
        elif game.dying() and s.lives:
            left = "1 LIFE LEFT" if s.lives == 1 else f"{s.lives} LIVES LEFT"
            self.text.centred(frame, "MEI LEE HAS FALLEN", self.u(84), RED, self.px(2))
            self.text.centred(frame, f"{left}  -  BACK TO WHERE SHE BEGAN", self.u(104), TEXT, self.px(0.75))

    def _props_of(self, room: Room) -> list[tuple[int, int, Tile]]:
        if room.key not in self._prop_cells:
            self._prop_cells[room.key] = [(c, r, room.tile(c, r)) for r in range(len(room.rows))
                                          for c in range(len(room.rows[0])) if room.tile(c, r) in PROPS]
        return self._prop_cells[room.key]

    def _draw_things(self, field: pygame.Surface, game: Game, t: float) -> None:
        """Crates and barrels still standing, books on their lecterns, treasures and rolling barrels."""
        s, d, room = game.state, self.d, game.room
        tile = TILE * d
        cleared = s.cleared[room.key]
        for col, row, kind in self._props_of(room):
            if (col, row) not in cleared:
                art = self.props.crate(room.theme, col + row) if kind is Tile.CRATE else self.props.barrel(room.theme)
                # centred on its tile, standing on the tile's floor (big barrels overhang it)
                field.blit(art, (col * tile + (tile - art.get_width()) // 2, (row + 1) * tile - art.get_height()))
        for col, row in game.books[room.key]:
            read = (col, row) in s.read[room.key]
            lectern = self.props.lectern(read)
            x, foot = col * tile + tile // 2, (row + 1) * tile
            if not read:
                level = 0.6 + 0.4 * math.sin(t * 2.4 + col)
                glow = self.props.glow(self.u(22), (round(90 * level), round(70 * level), round(30 * level)))
                field.blit(glow, (x - glow.get_width() // 2, foot - self.u(8) - glow.get_height() // 2),
                           special_flags=pygame.BLEND_RGB_ADD)
            field.blit(lectern, (x - lectern.get_width() // 2, foot - lectern.get_height()))
        for treasure in s.treasures[room.key]:
            art = self.props.treasure(treasure.kind)
            b = treasure.body
            bob = 0.0 if treasure.falls else math.sin(t * 3 + b.x) * 0.8 * d
            x, y = b.x * d - art.get_width() / 2, b.y * d - art.get_height() + bob
            field.blit(art, (round(x), round(y)))
            if (t * 0.6 + b.x * 0.07) % 1 < 0.1:                     # a glint now and then
                gx, gy = x + art.get_width() * 0.3, y + art.get_height() * 0.3
                arm = self.u(1.6)
                pygame.draw.line(field, (255, 250, 230), (gx - arm, gy), (gx + arm, gy), max(1, d // 3))
                pygame.draw.line(field, (255, 250, 230), (gx, gy - arm), (gx, gy + arm), max(1, d // 3))
        for barrel in s.barrels:
            art = self.props.rolling(barrel.spin)
            b = barrel.body
            field.blit(art, (round(b.x * d - art.get_width() / 2), round(b.y * d - art.get_height())))

    def pages(self) -> PageCards:
        if self._pages is None:
            self._pages = PageCards(self.d)
        return self._pages

    def _draw_page(self, field: pygame.Surface, index: int) -> None:
        """The page being read, on its card over the dimmed room, and how to go on."""
        veil = pygame.Surface(field.get_size(), pygame.SRCALPHA)
        veil.fill((8, 8, 16, 120))
        field.blit(veil, (0, 0))
        pages = self.pages()
        card = pages.card(index)
        w, h = field.get_size()
        y = max(self.u(6), (h - card.get_height()) // 2 - self.u(8))
        field.blit(card, ((w - card.get_width()) // 2, y))
        hint = f"PAGE {min(index + 1, len(pages))} OF {len(pages)}    FIRE: READ ON"
        self.text.centred(field, hint, y + card.get_height() + self.u(5), HUD_LINE, self.px(0.5))

    def _hud(self, frame: pygame.Surface, game: Game) -> None:
        s, d = game.state, self.d
        w = frame.get_width()
        frame.fill(HUD_BG, (0, 0, w, self.top))
        frame.fill(shade(HUD_LINE, 0.55), (0, self.top - self.u(1.5), w, self.u(0.5)))
        frame.fill(HUD_LINE, (0, self.top - self.u(1), w, max(1, d // 2)))
        big, small = self.px(0.75), self.px(0.5)
        self.text.draw(frame, "SCORE", self.u(4), self.u(3), DIM, small)
        self.text.draw(frame, f"{s.score:06d}", self.u(4), self.u(9), TEXT, big)
        name = game.room.name.upper()
        self.text.draw(frame, name, (w - self.text.width(name, big)) // 2, self.u(4), HUD_LINE, big, shadow=True)
        visited = len(s.visited)
        hint = f"ROOM {visited} OF {len(game.rooms)} FOUND  -  M: MAP"
        self.text.draw(frame, hint, (w - self.text.width(hint, small)) // 2, self.u(13), DIM, small)
        if game.seals[game.room.key]:
            left = game.seals_left()
            draw_seal(frame, self.u(74), self.u(11), 0.0, max(1, d * 2 // 3))
            self.text.draw(frame, f"X {left}", self.u(80), self.u(8.5), JADE if left else DIM, big)
        lives = f"X {s.lives}"
        left = w - self.u(4) - self.text.width(lives, big)
        self.text.draw(frame, lives, left, self.u(3.5), TEXT, big)
        self.icons.blit(frame, "mei", Pose("stand"), left - self.u(6), self.u(11))
        self._blows(frame, game, w - self.u(4), self.u(14))
        charm = self._charm_icon()
        for i in range(s.charms):
            frame.blit(charm, (left - self.u(12) - (i + 1) * (charm.get_width() + self.u(1.5)), self.u(3.5)))

    def _blows(self, frame: pygame.Surface, game: Game, right: int, y: int) -> None:
        """Mei Lee's strength in this life: a bar that loses a notch with every blow, red when it runs low."""
        total, left = game.cfg.game.blows_per_life, game.blows_left()
        width, height, gap = self.u(50), self.u(4), max(1, self.u(0.5))
        colour = JADE if left * 3 > total else RED
        for i in range(total):
            x0, x1 = right - width + width * i // total, right - width + width * (i + 1) // total
            frame.fill(colour if i < left else shade(DIM, 0.4), (x0, y, max(1, x1 - x0 - gap), height))

    # ------------------------------------------------------------------ map
    def draw_map(self, frame: pygame.Surface, game: Game, title: str = "") -> None:
        """The monastery as a grid: rooms found in their colours, their unexplored neighbours as '?'."""
        s, d = game.state, self.d
        if self._places is None:
            self._places = layout(game.rooms)
        places = self._places
        veil = pygame.Surface(frame.get_size(), pygame.SRCALPHA)
        veil.fill((6, 6, 14, 236))
        frame.blit(veil, (0, 0))
        cols = max(x for x, _ in places.values()) + 1
        rows = max(y for _, y in places.values()) + 1
        cw, ch = self.u(34), self.u(20)
        ox, oy = (frame.get_width() - cols * cw) // 2, self.u(40)
        self.text.centred(frame, title or "MONASTERY MAP", self.u(12), HUD_LINE, self.px(1))
        cleared = sum(1 for k in game.rooms if game.seals[k] and not game.seals_left(k))
        total = sum(1 for k in game.rooms if game.seals[k])
        summary = (f"ROOMS FOUND {len(s.visited)}/{len(game.rooms)}   CLEARED {cleared}/{total}   "
                   f"PAGES {s.pages_read}/{len(self.pages())}")
        self.text.centred(frame, summary, self.u(26), DIM, self.px(0.5))
        seen = {t for k in s.visited for t in game.rooms[k].exits.values()} | s.visited
        cells = {k: pygame.Rect(ox + x * cw, oy + y * ch, cw, ch) for k, (x, y) in places.items() if k in seen}
        for key, cell in cells.items():
            for side, target in game.rooms[key].exits.items():
                if side not in ("right", "down") or target not in cells or not ({key, target} & s.visited):
                    continue
                colour = RED if self._link_shut(game, key, side) else shade(HUD_LINE, 0.85)
                if side == "right":
                    frame.fill(colour, (cell.right - self.u(3), cell.centery - d, self.u(6), 2 * d))
                else:
                    frame.fill(colour, (cell.centerx - d, cell.bottom - self.u(3), 2 * d, self.u(6)))
        pulse = 0.5 + 0.5 * math.sin(s.time * 6)
        for key, cell in cells.items():
            inner = cell.inflate(-self.u(5), -self.u(5))
            if key not in s.visited:
                pygame.draw.rect(frame, (30, 30, 44), inner, border_radius=self.u(2))
                pygame.draw.rect(frame, (70, 70, 92), inner, max(1, d // 2), border_radius=self.u(2))
                self.text.draw(frame, "?", inner.centerx - self.text.width("?", self.px(0.75)) // 2,
                               inner.centery - self.u(2.5), (110, 110, 134), self.px(0.75))
                continue
            p = PALETTES[game.rooms[key].theme]
            fill = shade(mix(p.top, p.bottom, 0.45), 0.75)
            pygame.draw.rect(frame, fill, inner, border_radius=self.u(2))
            pygame.draw.rect(frame, shade(fill, 1.6), inner, max(1, d // 2), border_radius=self.u(2))
            if game.seals[key]:
                left = game.seals_left(key)
                if left:
                    for i in range(left):
                        pygame.draw.circle(frame, JADE, (inner.x + self.u(4 + i * 4), inner.bottom - self.u(4)),
                                           self.u(1.4))
                else:
                    pygame.draw.lines(frame, JADE, False, [(inner.x + self.u(3), inner.bottom - self.u(5)),
                                      (inner.x + self.u(5), inner.bottom - self.u(3)),
                                      (inner.x + self.u(9), inner.bottom - self.u(8))], max(2, d // 2 + 1))
            if key == s.room:
                glow = mix(HUD_LINE, (255, 255, 255), pulse * 0.5)
                pygame.draw.rect(frame, glow, inner.inflate(self.u(2), self.u(2)), max(2, d // 2 + 1),
                                 border_radius=self.u(3))
                self.icons.blit(frame, "mei", Pose("stand"), inner.centerx + self.u(6), inner.bottom - self.u(2))
        y = oy + rows * ch + self.u(6)
        self.text.centred(frame, game.room.name.upper(), y, HUD_LINE, self.px(0.75))
        legend = "RED: A GATE STILL SHUT    DOTS: SEALS LEFT    ?: NOT YET VISITED"
        self.text.centred(frame, legend, y + self.u(10), DIM, self.px(0.5))

    @staticmethod
    def _link_shut(game: Game, key: str, side: str) -> bool:
        """Whether the way from room ``key`` out through ``side`` passes a gate that is still shut,
        on either side of the edge."""
        room = game.rooms[key]
        other = game.rooms[room.exits[side]]
        shut = game.state.open_groups

        def closed_in(r: Room, columns: set[int] | None, column: int | None) -> bool:
            for (c, _row), group in game.gates[r.key].items():
                if group not in shut and ((columns is not None and c in columns) or c == column):
                    return True
            return False

        if side == "down":
            columns = {c for c, ch in enumerate(room.rows[-1]) if ch in "H" or ch.isupper()}
            return closed_in(room, columns, None) or closed_in(other, columns, None)
        last = len(room.rows[0]) - 1
        return closed_in(room, None, last) or closed_in(other, None, 0)


    def _charm_icon(self) -> pygame.Surface:
        if self._charm_small is None:
            art = self.props.treasure(Loot.CHARM)
            self._charm_small = pygame.transform.smoothscale(art, (self.u(3.4), self.u(5.4)))
        return self._charm_small

    # --------------------------------------------------------------- scenes
    def _backdrop(self, theme: str, seed: int) -> Scene:
        """A whole-screen backdrop for the title and the ending (calm: no volcano behind their peaks)."""
        key = f"{theme}{seed}"
        if key not in self._backdrops:
            calm = dataclasses.replace(self.life, volcano_chance=0.0)
            self._backdrops[key] = backdrop_scene(theme, self.size, seed, self.d, calm)
        return self._backdrops[key]

    def _scene(self, target: pygame.Surface, scene: Scene, time: float) -> None:
        """A scene as it is at ``time``, or still when the backdrops do not move."""
        if self.life.animate:
            scene.draw(target, time)
        else:
            target.blit(scene.still(), (0, 0))

    def draw_title(self, frame: pygame.Surface, time: float, high_score: int) -> None:
        """The title, the backstory unrolling on a hanging scroll, and Mei Lee facing her foes."""
        d = self.d
        self._scene(frame, self._backdrop("night", 7), time)
        w, h = frame.get_size()
        peak = [(0, h), (self.u(70), self.u(128)), (self.u(160), self.u(70)), (self.u(250), self.u(126)), (w, h)]
        pygame.draw.polygon(frame, (22, 20, 44), peak)
        pygame.draw.lines(frame, (70, 74, 120), False, peak[1:-1], max(1, d // 2))
        self.text.centred(frame, "THE ADVENTURES OF", self.u(4), HUD_LINE, self.px(1.25))
        self.text.centred(frame, "MEI LEE", self.u(16), JADE, self.px(3))
        if self._scroll is None:
            self._scroll = Scroll(d)
        self._scroll.draw(frame, self.u(160), self.u(46), time)
        beat = time % 4
        breath = int(time / 0.32) % 4
        mei = Pose("kick", 0 if beat < 3.08 else 1) if 3 <= beat < 3.6 else Pose("stand", breath)
        if 2.6 <= beat < 3.1:
            crow = Pose("windup", 0, -1)
        elif 3.1 <= beat < 3.6:
            crow = Pose("stagger", 0, -1)
        else:
            crow = Pose("stand", (breath + 1) % 4, -1)
        ground = self.u(152)
        frame.fill((52, 50, 80), (0, ground, w, self.u(0.75)))
        for x, width in ((36, 18), (272, 18), (302, 22)):
            self._shadow(frame, self.u(x), ground, width)
        self.figures.blit(frame, "mei", mei, self.u(36), ground)
        self.figures.blit(frame, "crow", crow, self.u(272), ground, crow.name == "stagger" and beat < 3.17)
        self.figures.blit(frame, "golem", Pose("stand", (breath + 2) % 4, -1), self.u(302), ground)
        self.text.centred(frame, "ARROWS OR WASD: RUN, JUMP, CLIMB, DUCK    M: MAP", self.u(160), DIM,
                          self.px(0.5))
        self.text.centred(frame, "FIRE: PUNCH  -  FIRE WHILE MOVING: FLYING KICK", self.u(168), DIM, self.px(0.5))
        if int(time * 2) % 2 == 0:
            self.text.centred(frame, "PRESS FIRE TO START", self.u(180), HUD_LINE, self.px(1))
        if high_score:
            self.text.draw(frame, f"HIGH {high_score:06d}", self.u(4), self.u(4), TEXT, self.px(0.75))

    @property
    def ending(self) -> Ending:
        """The ending's pictures, painted the first time they are needed."""
        if self._ending is None:
            self._ending = Ending(self.d, self._ending_cfg, self.life, self.figures)
        return self._ending

    def draw_victory(self, frame: pygame.Surface, game: Game, time: float) -> None:
        """The ending at ``time``, with its captions and, on the festival night, the final score."""
        self.ending.draw(frame, time)
        cues = self.ending.cues
        self._captions(frame, cues, time)
        if time < cues.night:
            return
        self.text.centred(frame, "THE VALLEY IS FREE", self.u(12), JADE, self.px(2))
        self.text.centred(frame, f"FINAL SCORE {game.state.score:06d}", self.u(33), HUD_LINE, self.px(1.25))
        if int(time * 2) % 2 == 0:
            self.text.centred(frame, "PRESS FIRE", self.u(188), TEXT, self.px(1))

    def _captions(self, frame: pygame.Surface, cues: Cues, time: float) -> None:
        """What is happening, in a line at the top of the picture."""
        lines = ((0.8, cues.whole - 0.6, "ONE BY ONE THE SHARDS OF JADE COME HOME"),
                 (cues.whole + 0.8, cues.village - 0.9, "THE GREAT SEAL IS WHOLE AGAIN"),
                 (cues.village + 0.6, cues.sweep + 0.5, "AND DOWN BY THE RIVER..."),
                 (cues.alive + 0.5, cues.alive + 6, "THE BELL RINGS ACROSS THE WATER"),
                 (cues.alive + 7, cues.evening, "MEI LEE IS HOME"))
        for start, end, line in lines:
            if start <= time < end:
                self.text.centred(frame, line, self.u(14), TEXT, self.px(1))
