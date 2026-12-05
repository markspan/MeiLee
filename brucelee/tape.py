"""Decoding the Bruce Lee cassette (``C64-TAPE-RAW`` ``.tap`` images).

The tape holds three things, in this order:

1. A standard KERNAL file ``BRUCE LEE``: a short BASIC stub. Its header block
   also carries the turbo loader's interrupt handler (in the cassette buffer).
2. The *main* turbo file: 174 pages of 256 bytes that make up the game.
3. A second turbo file, ``BRUCE-E000``: 19 pages loaded at ``$E000``
   (the music and sound driver).

Turbo bit encoding
------------------
Each pulse is one bit: a pulse longer than 500 CPU cycles is ``1``, a shorter
one ``0`` (the loader reads CIA timer A, reloaded at ``$03F4`` on every pulse).
Bits arrive least significant first. A sliding 8-bit register is filled until
it reads ``$80``; from then on the stream is byte aligned.

Main file format::

    $AA $55                      sync marker and checksum seed
    { page  data[256]  sum }     sum = (page + data) mod 256
    ...                          a page of $F0 announces the last blocks

``BRUCE-E000`` format::

    $AA  n  name[n]  header[6]  hsum   { data[256] sum } * header[5]

The KERNAL part uses the standard ROM-loader encoding (short/medium/long
pulse pairs); only its header is needed here, for the file name.

The functions return plain bytes; :mod:`brucelee.image` assembles them into
the game's memory.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

TAP_SIGNATURE = b"C64-TAPE-RAW"
TAP_HEADER_SIZE = 0x14

#: Timer reload value of the turbo loader and the bit threshold derived from
#: it: the handler tests bit 1 of (timer high byte XOR 2), which flips when
#: more than ``$01F4`` cycles have elapsed.
TURBO_THRESHOLD_CYCLES = 0x3F4 - 0x200
TURBO_SYNC = 0x80
TURBO_MARKER = 0xAA
TURBO_SEED = 0x55
PAGE_SIZE = 256

#: Load address of the ``BRUCE-E000`` file (its name says so; the six header
#: bytes do not contain it directly).
E000_LOAD_ADDRESS = 0xE000


class TapeError(Exception):
    """Raised when a tape image cannot be decoded."""


@dataclass(frozen=True)
class TurboPage:
    """One 256-byte block of the main turbo file."""

    page: int
    data: bytes


def _segments(image: bytes) -> list[list[int]]:
    """Split a TAP image into pulse segments separated by pauses.

    Returns:
        For each segment, its pulses as bits (1 = long pulse).
    """
    if not image.startswith(TAP_SIGNATURE):
        raise TapeError("not a C64-TAPE-RAW image")
    segments: list[list[int]] = [[]]
    i = TAP_HEADER_SIZE
    while i < len(image):
        value = image[i]
        if value == 0:                       # TAP v1 pause; 3 length bytes follow
            segments.append([])
            i += 4
            continue
        segments[-1].append(1 if value * 8 > TURBO_THRESHOLD_CYCLES else 0)
        i += 1
    return [s for s in segments if s]


class _BitReader:
    """Byte reader over a turbo bit stream, aligned on the ``$80`` sync."""

    def __init__(self, bits: list[int]):
        self.bits = bits
        self.pos = 0
        register = 0
        while self.pos < len(bits):
            register = (register >> 1) | (bits[self.pos] << 7)
            self.pos += 1
            if register == TURBO_SYNC:
                return
        raise TapeError("no turbo sync found")

    def byte(self) -> int:
        """Return the next byte (least significant bit first)."""
        if self.pos + 8 > len(self.bits):
            raise EOFError
        value = sum(self.bits[self.pos + k] << k for k in range(8))
        self.pos += 8
        return value

    def block(self, size: int) -> bytes:
        return bytes(self.byte() for _ in range(size))


def _read_main(bits: list[int]) -> list[TurboPage]:
    """Decode the main turbo file; stop at the first bad block."""
    reader = _BitReader(bits)
    if (reader.byte(), reader.byte()) != (TURBO_MARKER, TURBO_SEED):
        raise TapeError("main file: bad marker")
    pages: list[TurboPage] = []
    try:
        while True:
            page = reader.byte()
            data = reader.block(PAGE_SIZE)
            if (page + sum(data)) & 0xFF != reader.byte():
                break                        # end of file (or damage)
            pages.append(TurboPage(page, data))
    except EOFError:
        pass
    return pages


def _read_e000(bits: list[int]) -> tuple[str, bytes]:
    """Decode the ``BRUCE-E000`` file: returns (name, contents)."""
    reader = _BitReader(bits)
    if reader.byte() != TURBO_MARKER:
        raise TapeError("E000 file: bad marker")
    name = reader.block(reader.byte()).decode("latin-1")
    header = reader.block(6)
    reader.byte()                            # header checksum (not verified)
    data = bytearray()
    for _ in range(header[5]):
        for _ in range(PAGE_SIZE):
            try:
                data.append(reader.byte())
            except EOFError:
                return name, bytes(data)     # the tape ends inside the last block
        try:
            reader.byte()                    # block checksum (running sum)
        except EOFError:
            break
    return name, bytes(data)


@dataclass(frozen=True)
class Tape:
    """The decoded contents of the cassette.

    Attributes:
        pages: Pages of the main file, in tape order.
        e000: Contents of the ``BRUCE-E000`` file.
    """

    pages: tuple[TurboPage, ...]
    e000: bytes


def read_tape(image: bytes) -> Tape:
    """Decode a Bruce Lee ``.tap`` image.

    The two turbo files are recognised by their markers, so leading KERNAL
    blocks and trailing noise are ignored.

    Raises:
        TapeError: If either turbo file is missing.
    """
    pages: list[TurboPage] = []
    e000 = b""
    for bits in _segments(image):
        try:
            if not pages:
                found = _read_main(bits)
                if len(found) > 1:
                    pages = found
                    continue
            if pages and not e000:
                name, data = _read_e000(bits)
                if name == "BRUCE-E000":
                    e000 = data
        except (TapeError, EOFError):
            continue
    if not pages:
        raise TapeError("main turbo file not found")
    if not e000:
        raise TapeError("BRUCE-E000 file not found")
    return Tape(tuple(pages), e000)


def load_tape(path: Path) -> Tape:
    """Read and decode a ``.tap`` file."""
    return read_tape(Path(path).read_bytes())
