"""The game's icon: the drawing at every size, and the files for Windows and macOS."""

from __future__ import annotations

import io
import struct
from pathlib import Path

import pygame
import pytest

from MeiLee import icon
from MeiLee.icon import ICNS_TYPES, ICO_SIZES, MAC_MARGIN, icns_file, ico_file, paint_icon

pygame.init()


def size_of(data: bytes) -> tuple[int, int]:
    return pygame.image.load(io.BytesIO(data), "icon.png").get_size()


@pytest.mark.parametrize("size", [16, 24, 48, 64, 128, 256])
def test_the_icon_fills_its_square_but_for_the_rounded_corners(size: int) -> None:
    picture = paint_icon(size)
    assert picture.get_size() == (size, size)
    last = size - 1
    assert all(picture.get_at(corner).a < 128 for corner in ((0, 0), (last, 0), (0, last), (last, last)))
    assert picture.get_at((size // 2, size // 2)).a == picture.get_at((size // 2, 1)).a == 255


def test_mei_lee_is_in_the_picture_where_there_is_room_for_her() -> None:
    def reds(size: int) -> float:
        picture = paint_icon(size)
        inner = range(size // 4, 3 * size // 4)
        middle = [picture.get_at((x, y)) for x in inner for y in inner]
        return sum(c.r > 1.5 * max(c.g, c.b) for c in middle) / len(middle)

    assert reds(24) > 0.02 and reds(128) > 0.02 and reds(16) == 0      # her jacket


def test_a_mac_icon_keeps_its_distance_from_the_edge() -> None:
    picture = paint_icon(256, MAC_MARGIN)
    box = picture.get_bounding_rect()
    assert box.w == box.h == round(256 * (1 - 2 * MAC_MARGIN)) and box.x >= 24


def test_the_windows_file_holds_every_size() -> None:
    data = ico_file()
    reserved, kind, count = struct.unpack_from("<HHH", data)
    assert (reserved, kind, count) == (0, 1, len(ICO_SIZES))
    for k, size in enumerate(ICO_SIZES):
        width, height, *_, length, at = struct.unpack_from("<BBBBHHII", data, 6 + 16 * k)
        assert (width or 256, height or 256) == (size, size)
        assert size_of(data[at:at + length]) == (size, size)


def test_the_mac_file_holds_every_size(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(icon, "paint_icon", lambda size, _margin=0.0: pygame.Surface((size, size), pygame.SRCALPHA))
    data = icns_file()
    assert data[:4] == b"icns" and struct.unpack(">I", data[4:8])[0] == len(data)
    at, found = 8, []
    while at < len(data):
        kind, length = data[at:at + 4], struct.unpack(">I", data[at + 4:at + 8])[0]
        found.append((kind, size_of(data[at + 8:at + length])[0]))
        at += length
    assert tuple(found) == ICNS_TYPES


def test_windows_wear_the_icon_but_a_built_mac_app_keeps_its_own(monkeypatch: pytest.MonkeyPatch) -> None:
    worn: list[pygame.Surface] = []
    monkeypatch.setattr(pygame.display, "set_icon", worn.append)
    monkeypatch.setattr(icon.sys, "platform", "win32")
    icon.dress_window()
    monkeypatch.setattr(icon.sys, "platform", "darwin")
    icon.dress_window()
    assert [picture.get_width() for picture in worn] == [icon.WINDOW_SIZE, 256]
    monkeypatch.setattr(icon, "program_folder", lambda: Path("/Games"))
    icon.dress_window()
    assert len(worn) == 2
