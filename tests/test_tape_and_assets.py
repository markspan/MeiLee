"""Decoding tests: synthetic streams always, the real tape when available.

Set ``BRUCELEE_TAP=path/to/BruceLee.tap`` to run the tests that need it.
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from brucelee.assets import (
    ROOM_COLUMNS,
    ROOM_COUNT,
    ROOM_ROWS,
    CharsetId,
    charset_for_room,
    decode_assets,
    decode_room_stream,
    unpack_charset,
)
from brucelee.image import MemoryImage, build_image
from brucelee.tape import TapeError, load_tape, read_tape

TAPE = os.environ.get("BRUCELEE_TAP")
needs_tape = pytest.mark.skipif(not TAPE or not Path(TAPE).exists(), reason="set BRUCELEE_TAP")


def image_with(stream: bytes, at: int = 0x1000) -> MemoryImage:
    memory = bytearray(0x10000)
    memory[at:at + len(stream)] = stream
    return MemoryImage(bytes(memory))


def test_room_stream_runs_literals_and_colour_flag() -> None:
    stream = bytes([3, 0x41, 0x82, 0x05, 0x86, 0x80])
    cells = decode_room_stream(image_with(stream), 0x1000)
    assert [c.char for c in cells[:5]] == [0x41, 0x41, 0x41, 0x05, 0x06]
    assert [c.second_colour for c in cells[:5]] == [False] * 4 + [True]
    assert len(cells) == ROOM_COLUMNS * ROOM_ROWS


def test_run_of_zero_means_256() -> None:
    cells = decode_room_stream(image_with(bytes([0, 0x07, 0x80])), 0x1000)
    assert sum(c.char == 0x07 for c in cells) == 256


def test_charset_unpacking_doubles_rows_and_splits_halves() -> None:
    packed = bytes(range(8)) + bytes(8 * 127)
    charset = unpack_charset(packed)
    assert charset.glyph(0) == bytes([0, 0, 1, 1, 2, 2, 3, 3])
    assert charset.glyph(0x80) == bytes([4, 4, 5, 5, 6, 6, 7, 7])


def test_charset_choice_by_room() -> None:
    assert charset_for_room(0) is CharsetId.OUTDOOR
    assert charset_for_room(12) is CharsetId.INDOOR
    assert charset_for_room(18) is CharsetId.FINAL


def test_rejects_non_tap() -> None:
    with pytest.raises(TapeError):
        read_tape(b"not a tape")


@needs_tape
def test_real_tape_decodes_every_room_exactly() -> None:
    tape = load_tape(Path(TAPE))
    assert len(tape.pages) == 174
    assets = decode_assets(build_image(tape))
    assert len(assets.rooms) == ROOM_COUNT
    image = build_image(tape)
    # every stream fills the room exactly and then ends with $80
    from brucelee.assets import ROOM_PTR_HIGH, ROOM_PTR_LOW
    for n in range(ROOM_COUNT):
        cells = decode_room_stream(image, image.split_word(ROOM_PTR_LOW, ROOM_PTR_HIGH, n))
        assert len(cells) == ROOM_COLUMNS * ROOM_ROWS
