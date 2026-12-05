"""Check the port's decoders against the original game running in the harness.

Development tool, not part of the game. Needs ``pip install py65`` and your
tape. It boots the original exactly as loaded (the code at ``$C000`` does the
relocation itself), presses F7 to start, and then makes the original draw
every room, comparing screen memory with :func:`brucelee.assets.decode_room`
and the charsets with :func:`brucelee.assets.unpack_charset`::

    python tools/re/verify.py path/to/BruceLee.tap [--shots DIR]

Takes a few minutes (py65 is slow). Screenshots of the original's rooms are
written only when ``--shots`` is given; keep them out of the repository.
"""

from __future__ import annotations

import argparse
import copy
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from harness import C64  # noqa: E402

from brucelee.assets import CHARSET_SOURCES, ROOM_COLUMNS, ROOM_COUNT, decode_assets  # noqa: E402
from brucelee.image import build_image  # noqa: E402
from brucelee.tape import E000_LOAD_ADDRESS, PAGE_SIZE, load_tape  # noqa: E402

START_STUB = 0xC000
SCREEN, ROOM_SCREEN = 0x8C00, 0x8C78
ROOM_NUMBER = 0x29
DRAW_ROOM, DRAW_DONE = 0x0A8D, 0x0B22
KEY_F7 = (0, 3)
CHARSET_TARGETS = (0xA000, 0xA800, 0xB000, 0xB800)
MAX_ANIMATED_CHARS = 8


def loaded_memory(tape_path: Path) -> bytearray:
    """Memory exactly as the loaders leave it (before relocation)."""
    tape = load_tape(tape_path)
    memory = bytearray(0x10000)
    for page in tape.pages:
        memory[page.page * PAGE_SIZE:(page.page + 1) * PAGE_SIZE] = page.data
    memory[E000_LOAD_ADDRESS:E000_LOAD_ADDRESS + len(tape.e000)] = tape.e000
    return memory


def boot_to_game(tape_path: Path) -> C64:
    c64 = C64(loaded_memory(tape_path))
    c64.mem[1] = 0x37
    c64.mpu.pc, c64.mpu.sp = START_STUB, 0xFF
    c64.run(frames=150)
    c64.io.keys = {KEY_F7}
    c64.run(frames=8)
    c64.io.keys = set()
    c64.run(frames=250)
    return c64


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("tape", type=Path)
    parser.add_argument("--shots", type=Path)
    args = parser.parse_args()

    assets = decode_assets(build_image(load_tape(args.tape)))
    base = boot_to_game(args.tape)
    memory = base.ram()
    ok = True
    for i, target in enumerate(CHARSET_TARGETS):
        live = memory[target:target + 0x800]
        changed = sorted({k // 8 for k in range(0x800) if assets.charsets[i].data[k] != live[k]})
        # A few characters are rewritten while the game runs (animation); see the docs.
        verdict = "ok" if not changed else f"{len(changed)} characters changed at run time: {changed}"
        print(f"charset {i} (from ${CHARSET_SOURCES[i]:04X}): {verdict}")
        ok &= len(changed) <= MAX_ANIMATED_CHARS

    # Sprites: the player's two layers in buffer pointers 6 and 7 show the
    # standing pose (images 2 and 3) right after the start.
    for pointer, number in ((6, 2), (7, 3)):
        live = memory[0x8000 + pointer * 64:0x8000 + pointer * 64 + 63]
        rows = tuple(live[3 * k] for k in range(len(assets.images[number].rows)))
        same = rows == assets.images[number].rows
        print(f"sprite image {number}: {'ok' if same else 'DIFFERENT'}")
        ok &= same

    for n in range(ROOM_COUNT):
        c64 = copy.deepcopy(base)
        c64.mem[ROOM_NUMBER] = n
        c64.mpu.pc = DRAW_ROOM
        c64.mpu.p |= c64.mpu.INTERRUPT
        c64.run(frames=60, irq=False, stop=lambda m: m.pc == DRAW_DONE)
        screen = c64.ram()
        room = assets.rooms[n]
        bad = 0
        for row, cells in enumerate(room.cells):
            for col, cell in enumerate(cells):
                for half, code in ((0, cell.char), (1, cell.char | 0x80)):
                    bad += screen[ROOM_SCREEN + (2 * row + half) * ROOM_COLUMNS + col] != code
        print(f"room {n:2d}: {'ok' if not bad else f'{bad} cells differ'}")
        ok &= not bad
        if args.shots:
            from vicshot import render
            args.shots.mkdir(parents=True, exist_ok=True)
            c64.io.regs[0x18] = screen[0xF2]
            render(screen, c64.io.regs, str(args.shots / f"room{n:02d}.png"))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())

