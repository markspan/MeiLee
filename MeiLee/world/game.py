"""The game: its state, the systems that change it, and one tick of play."""

from __future__ import annotations

from ..config import Config
from ..items import BURST_LIFE, Loot, Treasure, treasure_body
from ..level import COLUMNS, FLOOR, ROWS, SOLID, TILE, Cell, Marker, Room, Tile, realm, start_room
from ..physics import Body, MoveResult, ladder_x, move
from ..river import surface_row
from .contraptions import Contraptions
from .foes import Foes
from .footwork import Footwork
from .goods import Goods
from .hazards import Hazards
from .hero import Hero
from .locks import Locks
from .passage import Passage
from .state import Controls, GameState, Phase, Player
from .view import RoomView
from .voyage import Voyage


class Game:
    """Owns the state of one run and the systems that change it."""

    def __init__(self, cfg: Config, rooms: dict[str, Room], start: tuple[str, int, int] | None = None) -> None:
        """``start`` (room, column, row) overrides where Mei Lee begins (the level editor's play-test)."""
        self.cfg, self.rooms = cfg, rooms
        self.seals = {key: frozenset(room.positions(Tile.SEAL)) for key, room in rooms.items()}
        self.vents = {key: tuple(room.positions(Tile.VENT)) for key, room in rooms.items()}
        self.gates = {key: room.gates() for key, room in rooms.items()}
        self.books = {key: tuple(room.positions(Marker.BOOK)) for key, room in rooms.items()}
        self.gems = {key: frozenset(room.positions(Marker.GEM)) for key, room in rooms.items()}
        self.hides = {key: tuple(room.positions(Marker.GEM) + room.positions(Marker.HIDE))
                      for key, room in rooms.items()}
        self.ledges = {key: frozenset(room.positions(Tile.CRUMBLE)) for key, room in rooms.items()}
        self.rivers = {key: surface_row(room) for key, room in rooms.items()}
        self.boss_rooms = frozenset(key for key in rooms if any(            # the Warden's rooms: the summit
            m is Marker.WARDEN for k in realm(rooms, key) for m, _, _ in rooms[k].markers))
        if start is not None:
            key, col, row = start
        elif cfg.game.start_room:
            if cfg.game.start_room not in rooms:
                raise ValueError(f"unknown start room {cfg.game.start_room!r}")
            key, col, row = cfg.game.start_room, *self.entry_point(rooms[cfg.game.start_room])
        else:
            key, col, row = start_room(rooms)
        self.start = key, col, row                         # where she begins, and begins again after dying
        self.state = GameState(key, Player(self.start_body()), cfg.game.lives, cfg.game.extra_life_every,
                               collected={k: set() for k in rooms}, cleared={k: set() for k in rooms},
                               read={k: set() for k in rooms}, searched={k: set() for k in rooms},
                               treasures={k: self._placed_treasures(r) for k, r in rooms.items()})
        self.hero = Hero(self)
        self.foes = Foes(self)
        self.footwork = Footwork(self)
        self.hazards = Hazards(self)
        self.contraptions = Contraptions(self)
        self.goods = Goods(self)
        self.voyage = Voyage(self)
        self.locks = Locks(self)
        self.passage = Passage(self)
        self.passage.enter()

    def start_body(self) -> Body:
        _, col, row = self.start
        p, y = self.cfg.player, float((row + 1) * TILE)
        return Body(ladder_x(col), y, p.width / 2, float(p.height), grounded=True, apex=y)

    @staticmethod
    def _placed_treasures(room: Room) -> list[Treasure]:
        kinds = {Marker.PEACH: Loot.PEACH, Marker.CHARM: Loot.CHARM}
        return [Treasure(kinds[m], treasure_body(ladder_x(c), (r + 1) * TILE - 1.0)) for m, c, r in room.markers
                if m in kinds]

    @staticmethod
    def entry_point(room: Room) -> Cell:
        """A standing place for a test start: the first floor tile with room above."""
        for row in range(ROWS - 2, 3, -1):
            for col in range(2, COLUMNS - 2):
                body = [room.tile(c, r) for r in range(row - 3, row + 1) for c in (col - 1, col, col + 1)]
                if room.tile(col, row + 1) in FLOOR and not any(t in SOLID or t is Tile.WATER for t in body):
                    return col, row
        return COLUMNS // 2, ROWS - 2

    @property
    def room(self) -> Room:
        return self.rooms[self.state.room]

    def seals_left(self, key: str | None = None) -> int:
        key = key or self.state.room
        return len(self.seals[key] - self.state.collected[key])

    def gems_left(self, key: str | None = None) -> int:
        """Pieces of jade still in their hiding places in a room."""
        key = key or self.state.room
        return len(self.gems[key] - self.state.searched[key])

    def peaceful(self, key: str | None = None) -> bool:
        """The rooms on the river: no foes and no fighting, fire searches."""
        return self.rivers[key or self.state.room] is not None

    def gem_count(self) -> tuple[int, int]:
        """Pieces of jade found so far, and all there are."""
        total = sum(len(gems) for gems in self.gems.values())
        return total - sum(self.gems_left(key) for key in self.gems), total

    def update(self, controls: Controls, dt: float) -> None:
        s = self.state
        dt *= self.cfg.timing.game_speed
        s.events.clear()
        pressed = controls.fire and not s.player.fire_held
        jump = controls.up and not s.player.up_held
        s.player.fire_held, s.player.up_held = controls.fire, controls.up
        if s.phase is not Phase.PLAYING:
            s.phase_timer += dt
            return
        if s.reading is not None:
            if pressed:
                s.reading = None
                s.events.append("page")
            return
        s.time += dt
        s.room_time += dt
        s.shake = max(0.0, s.shake - dt)
        self.hero.update(controls, pressed, jump, dt)
        if s.phase is not Phase.PLAYING:
            return
        self.voyage.update(controls, dt)
        self.contraptions.update_ledges(dt)
        self.contraptions.update_icicles(dt)
        self.hazards.update_blades(dt)
        self.goods.update_barrels(dt)
        self.foes.spawn()
        self.passage.followers_arrive()
        self.foes.update(dt)
        self.foes.update_discs(dt)
        self.goods.update_treasures(dt)
        self.hazards.update_vents(dt)
        self.hazards.hurt_hero()
        self.locks.collect_seals()
        self.goods.collect_treasures()
        self.goods.read_books()
        self.passage.use_exits()
        s.bursts = [burst for burst in s.bursts if s.time - burst.born < BURST_LIFE]
        if s.warden_defeated:
            s.victory_timer += dt
            if s.victory_timer >= self.cfg.game.victory_delay:
                s.phase, s.phase_timer = Phase.VICTORY, 0.0
                s.events.append("victory")

    def build_views(self) -> None:
        """See the room again as it is now: a seal taken, a gate open, a crate gone, a ledge fallen."""
        s = self.state
        now = {"cleared": s.cleared[s.room], "fallen": s.blocks.fallen}
        self.view = RoomView(self.room, s.collected[s.room], s.open_groups, **now)
        self.enemy_view = RoomView(self.room, s.collected[s.room], s.open_groups, sealed=True, **now)
        self.footwork.forget()

    def physics(self, body: Body, dt: float, view: RoomView | None = None) -> MoveResult:
        p = self.cfg.player
        return move(body, view or self.view, dt, p.gravity, p.max_fall)

    def add_score(self, points: int) -> None:
        s = self.state
        s.score += points
        while s.score >= s.next_life:
            s.lives += 1
            s.next_life += self.cfg.game.extra_life_every
            s.events.append("extra life")
