"""The game's memory as it stands after the original start-up code.

Loading puts the main file at the page numbers recorded on tape and
``BRUCE-E000`` at ``$E000``. The first thing the game then does (from
``$C000``) is move ``$0900-$A4FF`` down to ``$0400-$9FFF``. All addresses used
elsewhere in this package are the *relocated* ones, i.e. the addresses the
running game uses; see ``docs/reverse-engineering.md``.
"""

from __future__ import annotations

from dataclasses import dataclass

from .tape import E000_LOAD_ADDRESS, PAGE_SIZE, Tape

MEMORY_SIZE = 0x10000

#: The start-up relocation done by the code at ``$C000``.
RELOCATE_FROM = 0x0900
RELOCATE_TO = 0x0400
RELOCATE_END = 0xA500          # first byte after the moved block (source side)


@dataclass(frozen=True)
class MemoryImage:
    """64 KB of game memory with small typed accessors."""

    data: bytes

    def byte(self, address: int) -> int:
        return self.data[address]

    def word(self, address: int) -> int:
        """Little-endian 16-bit value."""
        return self.data[address] | self.data[address + 1] << 8

    def split_word(self, low_table: int, high_table: int, index: int) -> int:
        """A 16-bit value stored as separate low-byte and high-byte tables."""
        return self.data[low_table + index] | self.data[high_table + index] << 8

    def block(self, address: int, length: int) -> bytes:
        return self.data[address:address + length]


def build_image(tape: Tape) -> MemoryImage:
    """Assemble memory from the tape and apply the start-up relocation."""
    memory = bytearray(MEMORY_SIZE)
    for page in tape.pages:
        start = page.page * PAGE_SIZE
        memory[start:start + PAGE_SIZE] = page.data
    memory[E000_LOAD_ADDRESS:E000_LOAD_ADDRESS + len(tape.e000)] = tape.e000
    moved = bytes(memory[RELOCATE_FROM:RELOCATE_END])
    memory[RELOCATE_TO:RELOCATE_TO + len(moved)] = moved
    return MemoryImage(bytes(memory))
