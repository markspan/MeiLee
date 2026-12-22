"""The level editor: the map model without a window, and the window driven with mouse and key events."""

from __future__ import annotations

import shutil
from pathlib import Path

import pygame
import pytest

from MeiLee.config import load_config
from MeiLee.editor import Document, Editor
from MeiLee.editor.catalogue import BLOCKS, BY_CHAR, Only, Place
from MeiLee.editor.panel import PER_ROW
from MeiLee.editor.view import HAND, TOP_BAR, Tab
from MeiLee.editor.window import LOOK_KEYS
from MeiLee.level import (
    COLUMNS,
    GATE_GROUPS,
    HALL_BACKDROPS,
    MARKER_CHARS,
    ROWS,
    STYLE_KEYS,
    Tile,
    backdrops_for,
    layout,
    load_rooms,
    rooms_file,
    validate,
)


@pytest.fixture
def path(tmp_path: Path) -> Path:
    copy = tmp_path / "rooms.txt"
    shutil.copy(rooms_file(), copy)
    return copy


@pytest.fixture
def doc(path: Path) -> Document:
    return Document(path, "gate")


@pytest.fixture
def editor(path: Path) -> Editor:
    window = Editor(load_config(), path, start="gate", detail=2)
    pygame.key.set_mods(0)
    return window


def everywhere(doc: Document, char: str) -> list[tuple[str, int, int]]:
    return [(key, c, r) for key, draft in doc.drafts.items() for c, r in draft.cells(char)]


def mouse(editor: Editor, kind: int, cell: tuple[int, int], button: int = 1) -> None:
    pos = (round((cell[0] + 0.5) * editor.tile), TOP_BAR + round((cell[1] + 0.5) * editor.tile))
    extra = {"rel": (0, 0), "buttons": (1, 0, 0)} if kind == pygame.MOUSEMOTION else {"button": button}
    editor.handle(pygame.event.Event(kind, pos=pos, **extra))


def drag(editor: Editor, *cells: tuple[int, int], button: int = 1) -> None:
    mouse(editor, pygame.MOUSEBUTTONDOWN, cells[0], button)
    for cell in cells[1:]:
        mouse(editor, pygame.MOUSEMOTION, cell)
    mouse(editor, pygame.MOUSEBUTTONUP, cells[-1], button)


def press(editor: Editor, key: int, char: str = "", mods: int = 0) -> None:
    pygame.key.set_mods(mods)
    editor.handle(pygame.event.Event(pygame.KEYDOWN, key=key, unicode=char))
    pygame.key.set_mods(0)


def click_on(editor: Editor, tip: str) -> None:
    """Click the button whose tip begins with these words."""
    editor.draw()
    rect = next(rect for rect, _, words in reversed(editor.ui.zones) if words.startswith(tip))
    editor.handle(pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=rect.center, button=1))
    editor.handle(pygame.event.Event(pygame.MOUSEBUTTONUP, pos=rect.center, button=1))


# ------------------------------------------------------------------ the catalogue
def test_the_palette_offers_everything_a_map_can_hold() -> None:
    chars = [b.char for b in BLOCKS]
    assert len(chars) == len(set(chars))
    assert set(chars) == {t.value for t in Tile if t is not Tile.GATE} | MARKER_CHARS | {*GATE_GROUPS} | {"%", "~"}
    assert all(b.name and b.about for b in BLOCKS)


def test_everything_in_the_games_own_map_stands_where_the_editor_would_put_it(doc: Document) -> None:
    for key, draft in doc.drafts.items():
        doc.key = key
        for block in BLOCKS:
            if block.place is not Place.CELL:
                for cell in draft.cells(block.char):
                    assert doc.landing(block, *cell) == cell, (key, block.name, cell)


# --------------------------------------------------------------------- the model
def test_painting_and_undo(doc: Document) -> None:
    doc.remember()
    doc.paint(5, 10, "#")
    assert doc.draft.rows[10][5] == "#" and doc.dirty
    doc.undo()
    assert doc.draft.rows[10][5] == "."
    doc.redo()
    assert doc.draft.rows[10][5] == "#"


@pytest.mark.parametrize("block", [b for b in BLOCKS if b.only is Only.ONE_IN_WORLD], ids=lambda b: b.name)
def test_there_is_only_ever_one_start_and_one_warden(doc: Document, block) -> None:
    for cell in ((10, 20), (15, 20), (20, 5)):
        doc.paint(*cell, block.char)
    doc.fill((4, 4), (8, 6), block.char)
    assert len(everywhere(doc, block.char)) == 1
    assert any("moved here from" in words for words, _ in doc.notes)


def test_one_punt_in_every_room(doc: Document) -> None:
    before = everywhere(doc, "m")
    doc.goto("reeds")
    doc.put(BY_CHAR["m"], 20, 5)
    after = everywhere(doc, "m")
    assert len(after) == len(before) and sum(key == "reeds" for key, *_ in after) == 1
    assert validate(doc.rooms()) == []


def test_things_come_to_rest_where_they_fit(doc: Document) -> None:
    doc.goto("belltower")
    assert doc.landing(BY_CHAR["c"], 15, 12) == (15, 15)          # down to the floor
    assert doc.landing(BY_CHAR["c"], 15, 17) == (15, 15)          # pointed into the floor: up out of it
    assert doc.landing(BY_CHAR["l"], 20, 14) == (20, 11)          # up to the balcony
    assert doc.landing(BY_CHAR["g"], 15, 9) == (15, 9)
    assert doc.landing(BY_CHAR["m"], 15, 9) is None               # no water here
    doc.paint(15, 6, "#")
    assert doc.landing(BY_CHAR["g"], 15, 9) is None               # a Golem needs six free rows
    assert doc.put(BY_CHAR["g"], 15, 9) is None and "six" not in doc.notes[-1][0] and "6" in doc.notes[-1][0]


def test_a_thing_is_found_by_its_body(doc: Document) -> None:
    doc.put(BY_CHAR["g"], 20, 18)
    col, row = doc.draft.cells("g")[-1] if (20, 20) not in doc.draft.cells("g") else (20, 20)
    assert doc.thing_at(col, row - 4) == (col, row) and doc.thing_at(col + 1, row - 2) == (col, row)
    assert doc.thing_at(col, row - 8) is None


def test_edges_of_linked_rooms_stay_in_step(doc: Document) -> None:
    doc.paint(COLUMNS - 1, 18, "#")                    # the Mountain Gate's right edge, into the falls
    assert doc.drafts["falls"].rows[18][0] == "#"
    doc.paint(30, 0, ".")                              # the ladder up to the courtyard
    assert doc.drafts["courtyard"].rows[ROWS - 1][30] != "H"
    doc.goto("reeds")
    doc.paint(0, 18, ".")                              # a hole in the river goes on next door
    assert doc.drafts["willows"].rows[18][-1] == "."


def test_filling_a_rectangle_and_an_area(doc: Document) -> None:
    doc.fill((2, 2), (4, 3), "=")
    assert all(doc.draft.rows[r][c] == "=" for r in (2, 3) for c in (2, 3, 4))
    doc.flood(3, 3, "#")
    assert len([1 for r in (1, 2, 3, 4) for c in range(1, 6) if doc.draft.rows[r][c] == "#"]) == 6


def test_making_a_new_room_keeps_the_world_consistent(doc: Document) -> None:
    doc.goto("hermit")
    doc.extend("right")
    new = doc.draft
    assert new.key != "hermit" and new.exits == {"left": "hermit"}
    assert doc.drafts["hermit"].exits["right"] == new.key
    rooms = doc.rooms()
    places = layout(rooms)
    assert places[new.key][0] == places["hermit"][0] + 1
    assert not [p for p in validate(rooms) if "line up" in p or "fit the map" in p]


def test_a_new_room_can_be_taken_away_again(doc: Document) -> None:
    doc.goto("hermit")
    before = doc.rooms()
    doc.extend("right")
    doc.remove()
    assert doc.key == "hermit" and doc.rooms() == before
    doc.goto("bothy")
    doc.remove()
    assert "bothy" in doc.drafts and "start" in doc.notes[-1][0]


def test_a_room_up_needs_a_ladder(doc: Document) -> None:
    doc.goto("hermit")
    doc.extend("up")
    assert doc.key == "hermit" and "ladder" in doc.notes[-1][0]


def test_saving_keeps_the_file_exactly_and_writes_changes(doc: Document, path: Path) -> None:
    before = path.read_text(encoding="utf-8")
    doc.save()
    assert path.read_text(encoding="utf-8") == before
    doc.rename("Mountain Gate (edited)")
    doc.save()
    again = load_rooms(path)
    assert again["gate"].name == "Mountain Gate (edited)" and validate(again) == []
    assert list(path.parent.iterdir()) == [path]                  # nothing left lying about


def test_the_looks_go_round_and_the_file_keeps_them(doc: Document, path: Path) -> None:
    for look in STYLE_KEYS:
        choices = doc.looks(look)
        start = choices.index(doc.draft.look(look))
        seen = []
        for _ in choices:
            doc.next_look(look)
            seen.append(doc.draft.look(look))
        assert seen == [*choices[start + 1:], *choices[:start + 1]]
    doc.set_look("backdrop", "great-temple")
    doc.save()
    assert load_rooms(path)["gate"].look("backdrop") == "great-temple"


def test_a_backdrop_that_does_not_suit_the_theme_is_dropped(doc: Document) -> None:
    doc.set_look("backdrop", "river")
    doc.set_theme("temple")
    assert doc.draft.look("backdrop") == backdrops_for("temple")[0] and "backdrop" not in doc.draft.style
    doc.next_look("backdrop")
    assert doc.draft.style["backdrop"] == HALL_BACKDROPS[0]


def test_the_full_check(doc: Document) -> None:
    assert doc.full_check() and "can be finished" in doc.notes[-1][0]
    doc.goto("ruins")
    doc.fill((17, 13), (18, 20), "#")
    doc.fill((22, 13), (23, 20), "#")                             # the archer walled in, as it once was
    assert not doc.full_check() and any("walled in" in p for p in doc.problems)


# -------------------------------------------------------------------- the window
def test_every_block_is_on_screen_and_can_be_clicked(editor: Editor) -> None:
    editor.draw()
    screen, seen = editor.screen.get_rect(), []
    for block in BLOCKS:
        tip = f"{block.name}: {block.about}"
        rects = [rect for rect, _, words in editor.ui.zones if words == tip]
        assert len(rects) == 1 and screen.contains(rects[0]), block.name
        assert rects[0].collidelist(seen) == -1
        seen += rects
        click_on(editor, tip)
        assert editor.selected == block.char
    assert PER_ROW * rects[0].w < editor.screen.get_width()


def test_dragging_paints_a_line_and_right_erases_it(editor: Editor) -> None:
    editor.selected = "="
    drag(editor, (10, 5), (14, 5))
    assert "".join(editor.doc.draft.rows[5][10:15]) == "====="
    drag(editor, (10, 5), (12, 5), button=3)
    assert "".join(editor.doc.draft.rows[5][10:15]) == "...=="
    editor.doc.undo()
    editor.doc.undo()
    assert "".join(editor.doc.draft.rows[5][10:15]) == "....."


def test_a_figure_follows_the_mouse_instead_of_leaving_a_row(editor: Editor) -> None:
    editor.doc.goto("belltower")
    crows = len(editor.doc.draft.cells("c"))
    editor.selected = "c"
    drag(editor, (10, 9), (12, 9), (15, 9), (18, 8))
    assert len(editor.doc.draft.cells("c")) == crows + 1 and (18, 9) in editor.doc.draft.cells("c")
    editor.doc.undo()
    assert len(editor.doc.draft.cells("c")) == crows


def test_the_hand_moves_things_and_leaves_what_they_passed_over(editor: Editor) -> None:
    editor.doc.goto("belltower")
    before = [list(line) for line in editor.doc.draft.rows]
    col, row = editor.doc.draft.cells("c")[0]
    press(editor, pygame.K_TAB)
    assert editor.selected == HAND
    drag(editor, (col, row - 2), (28, 9), (20, 9))
    before[row][col], before[9][20] = ".", "c"
    assert editor.doc.draft.rows == before


def test_shift_fills_a_rectangle_and_ctrl_an_area(editor: Editor) -> None:
    editor.selected = "="
    pygame.key.set_mods(pygame.KMOD_SHIFT)
    drag(editor, (10, 5), (12, 7))
    assert all(editor.doc.draft.rows[r][c] == "=" for r in (5, 6, 7) for c in (10, 11, 12))
    pygame.key.set_mods(pygame.KMOD_CTRL)
    editor.selected = "#"
    drag(editor, (11, 6))
    pygame.key.set_mods(0)
    assert all(editor.doc.draft.rows[r][c] == "#" for r in (5, 6, 7) for c in (10, 11, 12))


def test_picking_and_keys_choose_blocks(editor: Editor) -> None:
    drag(editor, (5, ROWS - 1), button=2)
    assert editor.selected == editor.doc.draft.rows[ROWS - 1][5]
    for char in "tdj=O":
        press(editor, 0, char)
        assert editor.selected == char


def test_choosing_a_backdrop_from_the_pictures(editor: Editor) -> None:
    plain = editor.stills.room(editor.doc.draft.room(), 0)[0].copy()
    click_on(editor, "Choose the light" if editor.tab is Tab.ROOM else "The look of this room")
    assert editor.choosing_look and editor.tab is Tab.ROOM
    editor.draw()
    while editor.stills.work():
        pass
    editor.draw()
    size = editor.ui.zones                                        # every picture that suits the theme can be clicked
    assert len(size) > len(backdrops_for("outdoor"))
    editor.doc.set_look("backdrop", "waterfall")
    changed = editor.stills.room(editor.doc.draft.room(), editor.doc.versions["gate"])[0]
    assert pygame.image.tobytes(plain, "RGB") != pygame.image.tobytes(changed, "RGB")
    press(editor, pygame.K_ESCAPE)
    assert not editor.choosing_look and editor.running
    for key, look in LOOK_KEYS.items():
        before = editor.doc.draft.look(look)
        press(editor, key)
        assert editor.doc.draft.look(look) != before


def test_the_room_and_world_tabs(editor: Editor) -> None:
    editor.show(Tab.ROOM)
    had = "A" in editor.doc.draft.unlocks
    click_on(editor, "Whether this room must be cleared for gate A")
    assert ("A" in editor.doc.draft.unlocks) != had
    editor.show(Tab.WORLD)
    click_on(editor, "Go to Great Hall")
    assert editor.doc.key == "hall"
    editor.doc.paint(20, 5, "c")                                  # hangs in the air: listed, and drawn
    assert editor.doc.problems
    editor.draw()


def test_typing_a_name(editor: Editor) -> None:
    press(editor, pygame.K_F2)
    editor.typing = ""
    for char in "Old Gate":
        press(editor, 0, char)
    editor.draw()
    press(editor, pygame.K_RETURN, "\r")
    assert editor.doc.draft.name == "Old Gate" and editor.typing is None


@pytest.mark.parametrize("key", ["gate", "bothy", "icecave", "summit", "hall"])
def test_every_kind_of_room_draws(editor: Editor, key: str) -> None:
    editor.doc.goto(key)
    editor.help = True
    editor.draw()
    editor.help = False
    for block in BLOCKS:                                          # and every ghost under the mouse
        editor.selected = block.char
        mouse(editor, pygame.MOUSEMOTION, (12, 12))
        editor.draw()


def test_a_river_half_drawn_does_not_stop_the_editor(editor: Editor) -> None:
    editor.selected = "w"
    for cells in (((5, 0),), ((5, 9), (9, 9)), ((3, 21), (30, 21))):
        drag(editor, *cells)
        editor.draw()


def test_closing_asks_to_save_only_with_changes(editor: Editor) -> None:
    editor.handle(pygame.event.Event(pygame.QUIT))
    assert not editor.running and not editor.leaving
    editor.running = True
    editor.doc.paint(5, 10, "#")
    editor.handle(pygame.event.Event(pygame.QUIT))
    assert editor.running and editor.leaving
    editor.draw()
    press(editor, pygame.K_y, "y")
    assert not editor.running and load_rooms(editor.doc.path)["gate"].char(5, 10) == "#"
