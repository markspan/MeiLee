"""The level editor, driven without a window."""

from __future__ import annotations

import shutil
from pathlib import Path

import pygame
import pytest

from MeiLee.config import load_config
from MeiLee.editor import Editor
from MeiLee.level import COLUMNS, ROWS, layout, load_rooms, rooms_file, validate


@pytest.fixture
def editor(tmp_path: Path) -> Editor:
    path = tmp_path / "rooms.txt"
    shutil.copy(rooms_file(), path)
    return Editor(load_config(), path, start="gate", detail=1)


def test_painting_and_undo(editor: Editor) -> None:
    editor.remember()
    editor.paint(5, 10, "#")
    assert editor.draft.rows[10][5] == "#" and editor.dirty
    editor.undo()
    assert editor.draft.rows[10][5] == "."
    editor.redo()
    assert editor.draft.rows[10][5] == "#"


def test_only_one_start(editor: Editor) -> None:
    editor.remember()
    editor.paint(10, 20, "P")
    starts = [(k, c, r) for k, d in editor.drafts.items() for r, line in enumerate(d.rows)
              for c, ch in enumerate(line) if ch == "P"]
    assert starts == [("gate", 10, 20)]


def test_edges_of_linked_rooms_stay_in_step(editor: Editor) -> None:
    editor.remember()
    editor.paint(COLUMNS - 1, 18, "#")                 # the Mountain Gate's right edge, into the falls
    assert editor.drafts["falls"].rows[18][0] == "#"
    editor.paint(30, 0, ".")                           # the ladder up to the courtyard
    assert editor.drafts["courtyard"].rows[ROWS - 1][30] != "H"


def test_rectangle_fill(editor: Editor) -> None:
    editor.remember()
    editor.fill((2, 2), (4, 3), "=")
    assert all(editor.draft.rows[r][c] == "=" for r in (2, 3) for c in (2, 3, 4))


def test_making_a_new_room_keeps_the_world_consistent(editor: Editor) -> None:
    editor.goto("hermit")
    editor.extend("right")
    new = editor.draft
    assert new.key != "hermit" and new.exits == {"left": "hermit"}
    assert editor.drafts["hermit"].exits["right"] == new.key
    rooms = editor.rooms()
    places = layout(rooms)
    assert places[new.key][0] == places["hermit"][0] + 1
    assert not [p for p in validate(rooms) if "line up" in p or "fit the map" in p]


def test_a_room_up_needs_a_ladder(editor: Editor) -> None:
    editor.goto("hermit")
    editor.extend("up")
    assert editor.key == "hermit" and "LADDER" in editor.messages[-1][0]


def test_save_writes_a_valid_file(editor: Editor) -> None:
    editor.goto("gate")
    editor.rename("Mountain Gate (edited)")
    editor.save()
    again = load_rooms(editor.path)
    assert again["gate"].name == "Mountain Gate (edited)"
    assert validate(again) == []


def test_the_editor_draws(editor: Editor) -> None:
    editor.help = True
    editor.draw()
    editor.prompt = ("name", "ROOM NAME", "NEW")
    editor.draw()
    assert editor.screen.get_size()[0] > COLUMNS * 8
    pygame.display.quit()


def test_closing_asks_to_save_only_with_changes(editor: Editor) -> None:
    editor.handle(pygame.event.Event(pygame.QUIT))
    assert not editor.running and not editor.leaving
    editor.running = True
    editor.remember()
    editor.paint(5, 10, "#")
    editor.handle(pygame.event.Event(pygame.QUIT))
    assert editor.running and editor.leaving


def test_f6_to_f8_cycle_a_rooms_looks_and_the_file_keeps_them(editor: Editor) -> None:
    import pygame

    from MeiLee.editor import LOOK_KEYS
    from MeiLee.level import STYLE_KEYS, backdrops_for, load_rooms
    ed = editor
    for key, look in LOOK_KEYS.items():
        choices = backdrops_for(ed.draft.theme) if look == "backdrop" else STYLE_KEYS[look]
        start = choices.index(ed.draft.style.get(look, choices[0]))
        seen = []
        for _ in range(len(choices)):
            ed.next_look(look)
            seen.append(ed.draft.style.get(look, choices[0]))
        assert seen == [choices[(start + k + 1) % len(choices)] for k in range(len(choices))]   # round and back
        ed.draft.style.pop(look, None)
        assert key in (pygame.K_F6, pygame.K_F7, pygame.K_F8)
    ed.next_look("backdrop")
    ed.next_look("backdrop")
    ed.save()
    assert load_rooms(ed.path)["gate"].look("backdrop") == "great-temple"


def test_f8_offers_an_inside_room_the_scenes_that_suit_it(editor: Editor) -> None:
    from MeiLee.level import HALL_BACKDROPS
    editor.draft.theme = "temple"
    editor.draft.style["backdrop"] = "river"                     # left over from when it was an open-air room
    editor.next_look("backdrop")
    assert "backdrop" not in editor.draft.style                  # back to the plain hall
    editor.next_look("backdrop")
    assert editor.draft.style["backdrop"] == HALL_BACKDROPS[0]


def test_the_editor_shows_a_rooms_backdrop(editor: Editor) -> None:
    """The still the editor paints follows the room's backdrop setting (the summit's temple)."""
    ed = editor
    ed.draft.style.pop("backdrop", None)
    ed.changed(ed.key)
    plain = pygame.image.tobytes(ed.static(ed.draft), "RGB")
    ed.draft.style["backdrop"] = "great-temple"
    ed.changed(ed.key)
    assert pygame.image.tobytes(ed.static(ed.draft), "RGB") != plain
