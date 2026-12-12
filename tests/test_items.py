"""Crates, barrels, books and treasures: smashing, rolling, reading and picking up."""

from __future__ import annotations

from helpers import FLOOR, game, room, rooms, run, tap

from MeiLee.config import ItemConfig, ScoreConfig
from MeiLee.items import Loot, crate_holds
from MeiLee.level import TILE, Marker, Tile, load_rooms, validate
from MeiLee.levelcheck import check
from MeiLee.scroll import load_chronicle
from MeiLee.world import Controls, Mode

NO_LOOT = ("items.coin_chance=0", "items.charm_chance=0", "items.peach_chance=0")
CALM = ("enemies.crow_entry=999", "enemies.golem_wake_range=-1")


def test_a_crate_blocks_the_way_until_a_punch_smashes_it() -> None:
    g = game(room("a", [".....P.x", FLOOR]), overrides=NO_LOOT)
    b = g.state.player.body
    run(g, Controls(right=True), 1.0)
    assert b.right <= 7 * TILE                             # stopped by the crate
    score = g.state.score
    events = tap(g, Controls(fire=True)) + run(g, Controls(), 0.3)
    assert "smash" in events
    assert g.view.kind(7, 20) is Tile.AIR
    assert g.state.score == score + ScoreConfig().crate
    run(g, Controls(right=True), 0.5)
    assert b.x > 8 * TILE                                  # the way is open


def test_a_crate_carries_mei_lee() -> None:
    g = game(room("a", [".....P", ".....x", FLOOR]), overrides=NO_LOOT)
    b = g.state.player.body
    run(g, Controls(), 0.5)
    assert b.grounded and b.y == 20 * TILE                 # on top of the crate


def test_what_a_crate_holds_is_always_the_same() -> None:
    cfg = ItemConfig()
    assert crate_holds("gate", 4, 9, cfg) == crate_holds("gate", 4, 9, cfg)
    sure = ItemConfig(coin_chance=1.0, charm_chance=0.0, peach_chance=0.0)
    assert crate_holds("gate", 4, 9, sure) is Loot.COINS
    kinds = {crate_holds("r", c, 1, cfg) for c in range(200)}
    assert {Loot.COINS, Loot.CHARM, Loot.PEACH, None} <= kinds


def test_coins_spring_out_of_a_crate_and_can_be_picked_up() -> None:
    g = game(room("a", [".....P.x", FLOOR]), overrides=("items.coin_chance=1",))
    tap(g, Controls(fire=True))
    run(g, Controls(), 0.4)
    [coins] = g.state.treasures["a"]
    assert coins.kind is Loot.COINS
    run(g, Controls(), 1.0)
    assert coins.body.grounded                             # fell back to the floor
    score = g.state.score
    events = run(g, Controls(right=True), 0.5)
    assert "treasure" in events and not g.state.treasures["a"]
    assert g.state.score == score + ScoreConfig().coins


def test_a_kicked_barrel_rolls_and_bowls_over_a_golem() -> None:
    g = game(room("a", [".....P..k...............g.....", FLOOR]), overrides=("enemies.golem_statues=false",))
    run(g, Controls(), 0.1)
    golem = g.state.enemies[0]
    golem.cooldown = 99.0
    run(g, Controls(right=True), 0.15)
    events = tap(g, Controls(right=True, fire=True))
    assert "roll" in events and len(g.state.barrels) == 1
    events = run(g, Controls(), 1.5)
    assert golem.mode is Mode.DOWN
    assert "knockdown" in events


def test_a_barrel_bursts_against_a_wall_and_sets_off_the_next_barrel() -> None:
    g = game(room("a", ["#", "#....P.k..k.....#", FLOOR]), overrides=CALM)
    events = tap(g, Controls(fire=True)) + run(g, Controls(), 0.4)
    assert events.count("roll") == 2                       # the second barrel, set off by the first
    events += run(g, Controls(), 2.0)
    assert events.count("burst") == 2 and not g.state.barrels


def test_reading_a_book_waits_for_fire_and_turns_the_pages() -> None:
    g = game(room("a", [".....P...s...s", FLOOR]), overrides=CALM)
    events = run(g, Controls(right=True), 0.6)
    assert "book" in events and g.state.reading == 0
    time = g.state.time
    run(g, Controls(right=True), 1.0)
    assert g.state.time == time                            # the game waits
    events = tap(g, Controls(fire=True))
    assert "page" in events and g.state.reading is None
    events = run(g, Controls(right=True), 1.0)
    assert g.state.reading == 1 and g.state.pages_read == 2


def test_a_charm_takes_a_blow_for_mei_lee() -> None:
    g = game(room("a", [".....Pa....^^^^", FLOOR]), overrides=CALM)
    blows = g.state.blows
    run(g, Controls(right=True), 0.3)
    assert g.state.charms == 1
    events = run(g, Controls(right=True), 0.7)
    assert "charm" in events and "hurt" not in events
    assert g.state.blows == blows and g.state.charms == 0


def test_a_peach_gives_a_life() -> None:
    g = game(room("a", [".....P.f", FLOOR]), overrides=CALM)
    lives = g.state.lives
    run(g, Controls(right=True), 0.4)
    assert g.state.lives == lives + 1


def test_props_and_books_must_stand_on_a_floor_and_clear_of_ladders() -> None:
    problems = validate(rooms(room("a", ["....x", "", "P...s..H", "......kH", FLOOR])))
    assert any("crate at 4,17 is not on a floor" in p for p in problems)
    assert any("book at 4,19 is not on a floor" in p for p in problems)
    assert any("barrel at 6,20 crowds a ladder" in p for p in problems)


def test_the_level_check_counts_on_smashing_crates() -> None:
    report = check(rooms(room("a", ["P..xxx.o", FLOOR])))
    assert not any(report.seals_missed.values())          # the seal behind the crates is reached


def test_every_book_in_the_game_has_its_own_page() -> None:
    books = sum(len(r.positions(Marker.BOOK)) for r in load_rooms().values())
    pages = load_chronicle()
    assert books == len(pages) == 10
    assert all(heading and paragraphs for heading, paragraphs in pages)


def test_smashed_crates_stay_smashed_and_treasures_wait_when_mei_lee_comes_back() -> None:
    left = room("a", [".....P.x....", FLOOR], right="b")
    right = room("b", ["........", FLOOR], left="a")
    g = game(left, right, overrides=(*CALM, "items.coin_chance=1"))
    tap(g, Controls(fire=True))
    run(g, Controls(), 0.4)
    g.state.player.body.x = 318.0
    run(g, Controls(right=True), 0.3)
    assert g.state.room == "b"
    run(g, Controls(left=True), 0.3)
    assert g.state.room == "a"
    assert (7, 20) in g.state.cleared["a"] and len(g.state.treasures["a"]) == 1
