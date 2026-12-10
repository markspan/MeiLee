"""Rooms that keep their foes (``persist``): the summit's foes stay put and follow Mei Lee across."""

from __future__ import annotations

from helpers import FLOOR, STEP, game, room, run

from MeiLee.level import FIELD_W, load_rooms, realm
from MeiLee.world import Controls, Game, Kind, Mode

KEEP = ("enemies.crow_entry=0", "enemies.archer_entry=0")


def cross(g: Game, side: str) -> None:
    """Put Mei Lee over the left or right edge and let the rules take her through."""
    g.state.player.body.x = FIELD_W + 0.5 if side == "right" else -0.5
    g.update(Controls(), STEP)


def two_rooms(persist: bool, left_row: str) -> Game:
    extra = {"persist": "pair"} if persist else {}
    return game(room("a", [left_row, FLOOR], right="b", **extra),
                room("b", ["", FLOOR], left="a", **extra), overrides=KEEP)


def test_an_awake_foe_follows_mei_lee_into_the_next_room_with_its_damage() -> None:
    g = two_rooms(True, ".P.........................c")
    run(g, Controls(), 0.1)
    crow = g.state.enemies[0]
    crow.hp -= 1
    cross(g, "right")
    assert g.state.room == "b" and g.state.enemies == [] and [f.enemy for f in g.state.arriving] == [crow]
    g.state.player.body.x = FIELD_W - 20                         # she runs on across the room
    while g.state.arriving:
        g.update(Controls(), STEP)
    assert g.state.room == "b" and g.state.enemies == [crow] and crow.hp == g._max_hp(Kind.CROW) - 1
    assert crow.body.x < 40 and crow.body.facing == 1            # it came in through the left edge


def test_statues_stay_and_nobody_is_born_twice() -> None:
    g = two_rooms(True, ".P.......................g")
    run(g, Controls(), 0.1)
    statue = g.state.enemies[0]
    cross(g, "right")
    assert g.state.arriving == []                                # stone does not follow
    run(g, Controls(), 1.0)
    cross(g, "left")
    run(g, Controls(), 0.5)
    assert g.state.enemies == [statue] and statue.mode is Mode.STATUE


def test_a_foe_left_behind_keeps_its_place_when_mei_lee_comes_back() -> None:
    g = game(room("a", [".P..........c", FLOOR], right="b", up="c", persist="pair"),
             room("b", ["", FLOOR], left="a", persist="pair"),
             room("c", ["", FLOOR], down="a"), overrides=KEEP)
    run(g, Controls(), 0.1)
    crow = g.state.enemies[0]
    crow.body.x = 200.0
    g._leave_room("up", "c")                                     # not sideways into the group: nobody follows
    g.state.room = "c"
    g._enter_room()
    assert g.state.arriving == []
    g._leave_room("down", "a")
    g.state.room = "a"
    g._enter_room()
    assert g.state.enemies == [crow] and crow.body.x == 200.0


def test_ordinary_rooms_forget_their_foes() -> None:
    g = two_rooms(False, ".P.........................c")
    run(g, Controls(), 0.1)
    first = g.state.enemies[0].ident
    cross(g, "right")
    assert g.state.arriving == []
    run(g, Controls(), 1.0)
    cross(g, "left")
    run(g, Controls(), 0.2)
    assert [e.ident for e in g.state.enemies] != [first]


def test_the_summit_is_three_rooms_that_keep_their_foes_with_the_warden_in_the_middle() -> None:
    rooms = load_rooms()
    assert realm(rooms, "summit") == {"summit-west", "summit", "summit-east"}
    assert rooms["summit-west"].exits["right"] == "summit" == rooms["summit-east"].exits["left"]
    assert any(m.value == "W" for m, _, _ in rooms["summit"].markers)
    assert realm(rooms, "steps") == {"steps"}
