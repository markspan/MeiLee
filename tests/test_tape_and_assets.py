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


def test_sprite_images_narrow_and_wide() -> None:
    from brucelee.sprites import (
        IMAGE_COLOUR,
        IMAGE_PTR_HIGH,
        IMAGE_PTR_LOW,
        IMAGE_ROWS,
        IMAGE_WIDE,
        decode_image,
    )
    memory = bytearray(0x10000)
    for n, (address, rows, wide) in enumerate(((0x2000, 2, 0), (0x2100, 2, 1))):
        memory[IMAGE_PTR_LOW + n], memory[IMAGE_PTR_HIGH + n] = address & 0xFF, address >> 8
        memory[IMAGE_ROWS + n], memory[IMAGE_WIDE + n], memory[IMAGE_COLOUR + n] = rows, wide, 0xF7
    memory[0x2000:0x2003] = bytes([0x80, 0x01, 0xFF])
    memory[0x2100:0x2104] = bytes([0x80, 0x01, 0x00, 0xFF])
    image = MemoryImage(bytes(memory))
    narrow, wide = decode_image(image, 0), decode_image(image, 1)
    assert (narrow.rows, narrow.width, narrow.colour) == ((0x80, 0x01, 0xFF), 8, 7)
    assert (wide.rows, wide.width) == ((0x8001, 0x00FF), 16)
    assert (0, 0) in narrow.pixels() and (7, 1) in narrow.pixels()


@needs_tape
def test_real_tape_has_all_sprite_images() -> None:
    from brucelee.sprites import IMAGE_COUNT, ActorKind, Anim
    assets = decode_assets(build_image(load_tape(Path(TAPE))))
    assert len(assets.images) == IMAGE_COUNT
    for kind in ActorKind:
        for state in Anim:
            pose = kind.pose(state)
            if pose >= 0 and pose + kind.layers <= IMAGE_COUNT:
                assert any(assets.images[pose].rows)
