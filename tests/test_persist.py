"""Rooms that keep their foes (``persist``): the summit's foes stay put and follow Mei Lee across."""

from __future__ import annotations

from helpers import FLOOR, STEP, game, room, run

from MeiLee.config import load_config
from MeiLee.level import FIELD_W, load_rooms, realm
from MeiLee.world import Controls, Enemy, Game, Kind, Mode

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


def summit(start: str) -> Game:
    """Mei Lee on the real summit, with the Warden out and nobody able to hurt her."""
    rooms = load_rooms()
    g = Game(load_config(overrides=[f'game.start_room="{start}"', "enemies.archer_entry=999"]), rooms)
    g.state.player.invulnerable = 999.0
    run(g, Controls(), 1.2)
    return g


def warden(g: Game) -> Enemy:
    return next(e for e in g.state.enemies if e.kind is Kind.WARDEN)


def chariots(g: Game) -> int:
    return sum(e.kind is Kind.CHARIOT for e in g.state.enemies)


def test_the_chariot_comes_to_a_weak_warden_though_mei_lee_never_went_to_its_court() -> None:
    g = summit("summit")
    boss = warden(g)
    g._damage_enemy(boss, boss.hp - boss_quarter(g), 1)          # a quarter left is not yet weak enough
    run(g, Controls(), 2.0)
    assert chariots(g) == 0
    g._damage_enemy(boss, 1, 1)
    run(g, Controls(), g.cfg.enemies.follow_delay + 0.1)
    assert chariots(g) == 1 and g.state.room == "summit" and "summit-east" not in g.state.visited
    chariot = next(e for e in g.state.enemies if e.kind is Kind.CHARIOT)
    assert chariot.body.x > FIELD_W / 2                          # in through the right edge, from its court
    g._damage_enemy(boss, 1, 1)                                  # the next blow calls no second one
    run(g, Controls(), 2.0)
    assert chariots(g) == 1
    cross(g, "right")                                            # and its court has no other
    run(g, Controls(), g.cfg.enemies.chariot_entry + 5.0)
    assert g.state.room == "summit-east" and chariots(g) == 1
    assert any(k is Kind.ARCHER for k, *_ in g.state.pending)    # the court's archer is still to come


def boss_quarter(g: Game) -> int:
    return g.cfg.enemies.warden_hp // 4


def test_the_chariot_crosses_two_rooms_when_the_fight_has_moved_west() -> None:
    g = summit("summit")
    cross(g, "left")
    run(g, Controls(), 12.0)
    g._damage_enemy(warden(g), warden(g).hp - 1, 1)
    run(g, Controls(), 1.0)
    assert g.state.room == "summit-west" and chariots(g) == 1


def test_a_chariot_mei_lee_fled_from_before_it_came_out_is_called_too() -> None:
    g = summit("summit")
    cross(g, "right")
    run(g, Controls(), 0.2)                                      # gone again before it charges in
    cross(g, "left")
    run(g, Controls(), 8.0)
    assert chariots(g) == 0
    g._damage_enemy(warden(g), warden(g).hp - 1, 1)
    run(g, Controls(), 1.0)
    assert chariots(g) == 1


def test_dying_on_the_summit_leaves_the_foes_there() -> None:
    g = two_rooms(True, ".P.........................c")
    run(g, Controls(), 0.1)
    crow = g.state.enemies[0]
    cross(g, "right")
    g.state.player.body.x, g.state.player.invulnerable = FIELD_W / 2, 99.0
    run(g, Controls(), 6.0)
    assert g.state.room == "b" and g.state.enemies == [crow]
    g.state.blows, g.state.player.mode, g.state.player.timer = g.cfg.game.blows_per_life, Mode.DOWN, 0.0
    run(g, Controls(), STEP)
    assert g.state.room == "a" and g.state.enemies == [] and g.state.arriving == []
    assert g.state.kept["b"].enemies == [crow]
