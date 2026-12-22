"""The room file: parsing, the checks, and that the game can be finished."""

from __future__ import annotations

import pytest
from helpers import FLOOR, room, rooms

from MeiLee.level import COLUMNS, ROWS, LevelError, Marker, Tile, load_rooms, parse_rooms, validate
from MeiLee.levelcheck import check


def test_the_game_rooms_are_valid() -> None:
    game_rooms = load_rooms()
    assert len(game_rooms) == 50                     # eight on the river, 42 in the monastery
    assert validate(game_rooms) == []
    for r in game_rooms.values():
        assert len(r.rows) == ROWS and all(len(line) == COLUMNS for line in r.rows)


def test_the_game_can_be_finished() -> None:
    report = check(load_rooms())
    assert report.finishable, report.seals_missed
    assert set(report.opened) == set("ABCDEFGIJKLMNO")
    assert report.opened[0] == "O"                   # first the river gate
    assert report.opened[-1] == "N"                  # the summit opens last


def test_one_warden_and_one_start() -> None:
    game_rooms = load_rooms().values()
    assert sum(len(r.positions(Marker.WARDEN)) for r in game_rooms) == 1
    assert sum(len(r.positions(Marker.START)) for r in game_rooms) == 1


def test_markers_become_air() -> None:
    r = rooms(room("a", [".....P..c..g..b", FLOOR]))["a"]
    assert all(r.tile(c, 20) is Tile.AIR for c in range(COLUMNS))
    assert r.positions(Marker.CROW) == [(8, 20)]


@pytest.mark.parametrize("text, message", [
    ("|....|", "before the first room"),
    ("[a]\n|" + "." * 39 + "|", "40 tiles"),
    ("[a]\n|" + "?" * 40 + "|", "unknown tile"),
    ("[a]\n|" + "." * 40 + "|", "1 rows"),
    ("[a]\nnonsense", "key = value"),
])
def test_parse_errors_name_the_problem(text: str, message: str) -> None:
    with pytest.raises(LevelError, match=message):
        parse_rooms(text)


def test_validator_finds_broken_links_and_gates() -> None:
    a = room("a", [".....P", FLOOR], right="b")
    b = room("b", ["#", "#" + "." * 10 + "B", FLOOR])
    problems = validate(rooms(a, b))
    assert any("not back" in p for p in problems)
    assert any("never opens" in p for p in problems)
    a = room("a", [".....P", FLOOR], right="b")
    b = room("b", ["#", FLOOR], left="a")
    assert any("line up" in p for p in validate(rooms(a, b)))
    hole = room("a", [".....P", "#" * 20 + "." + "#" * 19])
    assert any("no room below" in p for p in validate(rooms(hole)))


def test_check_knows_mei_is_wider_than_a_tile() -> None:
    pit = room("a", [".....P....#.#", FLOOR])
    assert ("a", 11, 21) not in check(rooms(pit)).reachable


def test_check_notices_a_seal_nobody_can_reach() -> None:
    walled = room("a", ["..........###", ".....P....#o#", FLOOR], unlocks="A")
    report = check(rooms(walled))
    assert not report.finishable
    assert report.seals_missed["a"] == {(11, 20)}


def test_every_room_has_its_own_place_on_the_map() -> None:
    from MeiLee.level import STEP, layout
    game_rooms = load_rooms()
    places = layout(game_rooms)
    assert set(places) == set(game_rooms)
    assert len(set(places.values())) == len(places)
    for key, (x, y) in places.items():
        for side, target in game_rooms[key].exits.items():
            assert places[target] == (x + STEP[side][0], y + STEP[side][1])


def test_validator_finds_a_crowded_spawn_point() -> None:
    cramped = room("a", [".....P..#c", FLOOR])
    assert any("no room to stand" in p for p in validate(rooms(cramped)))


def test_room_file_round_trip() -> None:
    from MeiLee.level import file_header, format_rooms, rooms_file
    text = rooms_file().read_text(encoding="utf-8")
    game_rooms = load_rooms()
    again = parse_rooms(format_rooms(game_rooms, file_header(text)))
    assert again == game_rooms
    assert format_rooms(again, file_header(text)) == format_rooms(game_rooms, file_header(text))
