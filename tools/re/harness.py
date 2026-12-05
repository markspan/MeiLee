"""A minimal C64 on py65 for running the original as ground truth.

Development tool only; the game itself emulates nothing. Modelled: 64 KB RAM,
the I/O window at ``$D000-$DFFF`` (when ``$01`` selects it), a raster counter
derived from CPU cycles, chained raster interrupts, the keyboard matrix in
both scan directions, joysticks, and the SID noise register. There are no
ROMs: the game banks them out, and the character ROM it copies at start-up
reads as zeros (only the text font is affected).
"""

from __future__ import annotations

import random
from collections.abc import Callable

from py65.devices.mpu6502 import MPU

CYCLES_PER_LINE = 63
LINES_PER_FRAME = 312
CYCLES_PER_FRAME = CYCLES_PER_LINE * LINES_PER_FRAME     # PAL
IRQ_WINDOW_LINES = 8


class IO:
    """VIC-II, CIA and SID registers, reduced to what the game needs."""

    def __init__(self) -> None:
        self.regs = bytearray(0x1000)
        self.regs[0xC02] = 0xFF              # KERNAL leaves CIA 1 port A as output
        self.cpu: MPU | None = None          # supplies the cycle counter
        self.joy1 = 0xFF                     # $DC01 lines, active low
        self.joy2 = 0xFF                     # $DC00 lines, active low
        self.keys: set[tuple[int, int]] = set()   # pressed (column, row)
        self.rng = random.Random(1984)

    @property
    def raster(self) -> int:
        assert self.cpu is not None
        return (self.cpu.processorCycles // CYCLES_PER_LINE) % LINES_PER_FRAME

    def read(self, address: int) -> int:
        r = address & 0xFFF
        match r:
            case 0x012:
                return self.raster & 0xFF
            case 0x011:
                return (self.regs[r] & 0x7F) | (0x80 if self.raster > 0xFF else 0)
            case 0x019:
                return 0x81
            case 0x41B:
                return self.rng.randrange(256)
            case 0xC00 | 0xC01:
                return self._cia1_port(r)
            case 0xC0D | 0xD0D:
                return 0
        return self.regs[r]

    def write(self, address: int, value: int) -> None:
        self.regs[address & 0xFFF] = value

    def _cia1_port(self, r: int) -> int:
        """Keyboard matrix through CIA 1, in both scan directions."""
        regs = self.regs
        col_low = ~(regs[0xC00] | ~regs[0xC02]) & 0xFF
        row_low = ~(regs[0xC01] | ~regs[0xC03]) & 0xFF
        if r == 0xC00:
            value = (regs[0xC00] | ~regs[0xC02]) & 0xFF & self.joy2
            for col, row in self.keys:
                if row_low & (1 << row):
                    value &= ~(1 << col) & 0xFF
            return value
        value = (regs[0xC01] | ~regs[0xC03]) & 0xFF & self.joy1
        for col, row in self.keys:
            if col_low & (1 << col):
                value &= ~(1 << row) & 0xFF
        return value


class Memory(list):
    """RAM with the I/O window; py65 indexes memory directly."""

    def __init__(self, ram: bytes, io: IO):
        super().__init__(ram)
        self.io = io

    def _io_visible(self, address: int) -> bool:
        port = list.__getitem__(self, 1)
        return 0xD000 <= address < 0xE000 and bool(port & 3) and bool(port & 4)

    def __getitem__(self, address):  # type: ignore[override]
        if isinstance(address, int) and self._io_visible(address):
            return self.io.read(address)
        return list.__getitem__(self, address)

    def __setitem__(self, address, value):  # type: ignore[override]
        if isinstance(address, int) and self._io_visible(address):
            self.io.write(address, value)
        else:
            list.__setitem__(self, address, value)


class C64:
    def __init__(self, image: bytes):
        self.io = IO()
        self.mpu = MPU()
        self.mpu.memory = Memory(bytes(image), self.io)
        self.mem = self.mpu.memory
        self.io.cpu = self.mpu

    def irq(self) -> None:
        m = self.mpu
        m.stPushWord(m.pc)
        m.stPush(m.p & ~m.BREAK | m.UNUSED)
        m.p |= m.INTERRUPT
        m.pc = self.mem[0xFFFE] | self.mem[0xFFFF] << 8

    def run(self, frames: int = 1, irq: bool = True,
            stop: Callable[[MPU], bool] | None = None) -> bool:
        """Run whole frames; returns False if ``stop`` ended the run early.

        The game chains raster interrupts (each handler reprograms ``$D012``),
        so several may fire per frame; each line fires at most once a frame.
        """
        m = self.mpu
        for _ in range(frames):
            start, fired = m.processorCycles, set()
            while m.processorCycles - start < CYCLES_PER_FRAME:
                if stop and stop(m):
                    return False
                m.step()
                if irq and self.io.regs[0x01A] & 1 and not m.p & m.INTERRUPT:
                    line = self.io.regs[0x012] | (self.io.regs[0x011] & 0x80) << 1
                    now = self.io.raster
                    if line not in fired and 0 <= now - line < IRQ_WINDOW_LINES:
                        fired.add(line)
                        self.irq()
        return True

    def ram(self) -> bytes:
        return bytes(list.__getitem__(self.mem, slice(0, 0x10000)))
