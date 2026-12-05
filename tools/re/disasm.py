"""6502 disassembly of a memory range (development tool; needs py65).

    python tools/re/disasm.py memory.bin 0A8D 0B22
"""

from __future__ import annotations

import sys
from pathlib import Path

from py65.devices.mpu6502 import MPU
from py65.disassembler import Disassembler


def disassemble(memory: bytes, start: int, end: int) -> str:
    """Return one line per instruction from ``start`` up to ``end``."""
    mpu = MPU()
    mpu.memory[:len(memory)] = list(memory)
    disassembler = Disassembler(mpu)
    lines, pc = [], start
    while pc < end:
        size, text = disassembler.instruction_at(pc)
        raw = " ".join(f"{b:02X}" for b in memory[pc:pc + size])
        lines.append(f"{pc:04X}  {raw:9s} {text}")
        pc += size
    return "\n".join(lines)


if __name__ == "__main__":
    data = Path(sys.argv[1]).read_bytes()
    print(disassemble(data, int(sys.argv[2], 16), int(sys.argv[3], 16)))
