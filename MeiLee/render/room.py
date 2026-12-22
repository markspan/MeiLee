"""Painting the room and the things in it."""

from __future__ import annotations

import math
from collections import OrderedDict

import pygame

from ..ambience import Scene, room_scene
from ..blockart import BlockArt, draw_lantern
from ..level import PROPS, TILE, Marker, Room, Tile
from ..scenery import BladeArt, TileArt, draw_flame, draw_seal
from ..world import Game
from .kit import Kit, Painter

STATIC_ROOMS_KEPT = 6


class RoomPainter(Painter):
    """The room: its backdrop and tiles, gates, seals, flames, blades, blocks that move, and things to find."""

    def __init__(self, kit: Kit) -> None:
        super().__init__(kit)
        self.blade = BladeArt(kit.d)
        self._static: OrderedDict[str, Scene] = OrderedDict()
        self._tiles: dict[str, TileArt] = {}
        self._blocks: dict[str, BlockArt] = {}
        self._prop_cells: dict[str, list[tuple[int, int, Tile]]] = {}

    def forget(self) -> None:
        """Drop the kept room pictures (after the rooms were edited)."""
        self._static.clear()
        self._prop_cells.clear()

    def static(self, room: Room) -> Scene:
        """A room's picture in layers with its moving parts (kept for the last few rooms)."""
        if room.key in self._static:
            self._static.move_to_end(room.key)
        else:
            self._static[room.key] = room_scene(room, self.d, self.kit.life)
            while len(self._static) > STATIC_ROOMS_KEPT:
                self._static.popitem(last=False)
        return self._static[room.key]

    def tiles(self, theme: str) -> TileArt:
        if theme not in self._tiles:
            self._tiles[theme] = TileArt(theme, self.d)
        return self._tiles[theme]

    def blocks(self, theme: str) -> BlockArt:
        if theme not in self._blocks:
            self._blocks[theme] = BlockArt(theme, self.d)
        return self._blocks[theme]

    def draw(self, field: pygame.Surface, game: Game, t: float) -> None:
        """Everything in the room that figures walk in front of."""
        self.kit.scene(field, self.static(game.room), t)
        self._gates_and_seals(field, game, t)
        self._flames(field, game, t)
        self._ledges(field, game, t)
        self._icicles(field, game, t)
        art = self.blocks(game.room.theme)
        for col, row in game.room.positions(Marker.LANTERN):
            draw_lantern(field, art, (col + 0.5) * TILE, row * TILE, t)
        for blade in game.state.blades:
            self.blade.blit(field, blade.x * self.d, blade.y * self.d, t)

    def _gates_and_seals(self, field: pygame.Surface, game: Game, t: float) -> None:
        room, d = game.room, self.d
        art, tile = self.tiles(room.theme), TILE * d
        for col, row in game.gates[room.key]:
            kind = game.view.kind(col, row)
            if kind is Tile.GATE:
                field.blit(art.gate(), (col * tile, row * tile))
            elif kind is Tile.LADDER:
                field.blit(art.ladder(), (col * tile, row * tile))
        for col, row in game.seals[room.key] - game.state.collected[room.key]:
            draw_seal(field, (col + 0.5) * tile, (row + 0.5) * tile, t, d)

    def _flames(self, field: pygame.Surface, game: Game, t: float) -> None:
        """Flame vents that burn, or are about to."""
        d, tile, hz = self.d, TILE * self.d, game.cfg.hazards
        for col, row in game.vents[game.room.key]:
            since = game.hazards.vent_since((col, row))
            if game.hazards.vent_burning((col, row)):
                draw_flame(field, col * tile + d, row * tile, hz.vent_height * tile, tile - 2 * d, t, d)
            elif since is not None and since < hz.vent_delay:          # catching: a flicker that grows
                lick = (0.25 + 0.5 * since / hz.vent_delay) * tile
                draw_flame(field, col * tile + 2 * d, row * tile, lick, tile - 4 * d, t, d)

    def _ledges(self, field: pygame.Surface, game: Game, t: float) -> None:
        """Crumbling ledges: whole, shaking, falling, or on their way back."""
        d, art, trodden = self.d, self.blocks(game.room.theme), game.state.blocks.trodden
        hold, gone = game.cfg.blocks.crumble_hold, game.cfg.blocks.crumble_back
        for col, row in game.ledges[game.room.key]:
            since = trodden.get((col, row))
            x, y, picture = col * TILE * d, row * TILE * d, art.ledge((col * 7 + row) % 4)
            if since is None:
                field.blit(picture, (x, y))
            elif since < hold:                                             # it shakes harder and harder
                push = (0.3 + since / hold) * d
                field.blit(picture, (x + math.sin(t * 61 + col) * push, y + abs(math.sin(t * 47 + col)) * push * 0.6))
            elif since - hold < 0.6:                                       # and falls, turning
                age = since - hold
                turned = pygame.transform.rotate(picture, (-1) ** col * age * 70)
                turned.set_alpha(round(255 * (1 - age / 0.6)))
                field.blit(turned, (x, y + 320 * age * age * d))
            elif hold + gone - since < 0.7:                                # new planks fade in
                fresh = picture.copy()
                fresh.set_alpha(round(200 * (1 - (hold + gone - since) / 0.7)))
                field.blit(fresh, (x, y))

    def _icicles(self, field: pygame.Surface, game: Game, t: float) -> None:
        d, art = self.d, self.blocks(game.room.theme)
        for ice in game.state.blocks.icicles:
            picture = art.icicle(ice.column % 4)
            if ice.growing > 0:
                size = 1 - min(1.0, ice.growing / 1.5)                     # the last moments it can be seen growing
                if size > 0:
                    small = pygame.transform.smoothscale(picture, (picture.get_width(),
                                                                   max(1, round(picture.get_height() * size))))
                    field.blit(small, (ice.column * TILE * d, ice.row * TILE * d))
                continue
            shake = math.sin(t * 70) * 0.7 * d if ice.shaking is not None and not ice.falling else 0.0
            field.blit(picture, (round(ice.column * TILE * d + shake), round((ice.row * TILE + ice.drop) * d)))

    def _props_of(self, room: Room) -> list[tuple[int, int, Tile]]:
        if room.key not in self._prop_cells:
            self._prop_cells[room.key] = [(c, r, room.tile(c, r)) for r in range(len(room.rows))
                                          for c in range(len(room.rows[0])) if room.tile(c, r) in PROPS]
        return self._prop_cells[room.key]

    def props_standing(self, field: pygame.Surface, game: Game) -> None:
        """Crates and barrels that nobody has smashed or kicked yet."""
        room, tile, cleared = game.room, TILE * self.d, game.state.cleared[game.room.key]
        for col, row, kind in self._props_of(room):
            if (col, row) not in cleared:
                art = self.props.crate(room.theme, col + row) if kind is Tile.CRATE else self.props.barrel(room.theme)
                # centred on its tile, standing on the tile's floor (big barrels overhang it)
                field.blit(art, (col * tile + (tile - art.get_width()) // 2, (row + 1) * tile - art.get_height()))

    def things(self, field: pygame.Surface, game: Game, t: float) -> None:
        """Books on their lecterns, treasures and rolling barrels."""
        self._books(field, game, t)
        self._treasures(field, game, t)
        for barrel in game.state.barrels:
            art = self.props.rolling(barrel.spin)
            b = barrel.body
            field.blit(art, (round(b.x * self.d - art.get_width() / 2), round(b.y * self.d - art.get_height())))

    def _books(self, field: pygame.Surface, game: Game, t: float) -> None:
        tile, key = TILE * self.d, game.room.key
        for col, row in game.books[key]:
            read = (col, row) in game.state.read[key]
            lectern = self.props.lectern(read)
            x, foot = col * tile + tile // 2, (row + 1) * tile
            if not read:
                level = 0.6 + 0.4 * math.sin(t * 2.4 + col)
                glow = self.props.glow(self.u(22), (round(90 * level), round(70 * level), round(30 * level)))
                field.blit(glow, (x - glow.get_width() // 2, foot - self.u(8) - glow.get_height() // 2),
                           special_flags=pygame.BLEND_RGB_ADD)
            field.blit(lectern, (x - lectern.get_width() // 2, foot - lectern.get_height()))

    def _treasures(self, field: pygame.Surface, game: Game, t: float) -> None:
        d = self.d
        for treasure in game.state.treasures[game.room.key]:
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
