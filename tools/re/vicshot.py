"""Picture of the VIC-II screen (multicolour text plus sprites) as a PNG.

Development tool for comparing the port with the original. Images of the
original are for your own checking; keep them out of the repository.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image

from brucelee.render import PALETTE


def render(ram: bytes, regs: bytes, path: str | Path, scale: int = 2) -> None:
    bank = (3 - (regs[0xD00] & 3)) * 0x4000
    screen = bank + (regs[0x18] >> 4) * 0x400
    chars = bank + ((regs[0x18] >> 1) & 7) * 0x800
    multicolour = bool(regs[0x16] & 0x10)
    bg = [regs[0x21] & 15, regs[0x22] & 15, regs[0x23] & 15]
    out = np.zeros((200, 320), dtype=np.uint8)
    for row in range(25):
        for col in range(40):
            code = ram[screen + row * 40 + col]
            colour = regs[0x800 + row * 40 + col] & 15
            for y in range(8):
                b = ram[chars + code * 8 + y]
                if multicolour and colour & 8:
                    for x in range(4):
                        v = (b >> (6 - 2 * x)) & 3
                        out[row * 8 + y, col * 8 + 2 * x:col * 8 + 2 * x + 2] = [*bg, colour & 7][v]
                else:
                    for x in range(8):
                        out[row * 8 + y, col * 8 + x] = colour if b & (0x80 >> x) else bg[0]
    for s in range(7, -1, -1):
        if not regs[0x15] & (1 << s):
            continue
        data = bank + ram[screen + 0x3F8 + s] * 64
        sx = regs[2 * s] | ((regs[0x10] >> s) & 1) << 8
        sy = regs[2 * s + 1]
        mc = bool(regs[0x1C] & (1 << s))
        ex = 2 if regs[0x1D] & (1 << s) else 1
        ey = 2 if regs[0x17] & (1 << s) else 1
        colours = [None, regs[0x25] & 15, regs[0x27 + s] & 15, regs[0x26] & 15]
        for y in range(21):
            for xb in range(3):
                b = ram[data + y * 3 + xb]
                for x in range(4 if mc else 8):
                    if mc:
                        c, w = colours[(b >> (6 - 2 * x)) & 3], 2
                    else:
                        c, w = (regs[0x27 + s] & 15) if (b >> (7 - x)) & 1 else None, 1
                    if c is None:
                        continue
                    x0 = sx - 24 + (xb * 8 + x * w) * ex
                    y0 = sy - 50 + y * ey
                    out[max(0, y0):max(0, y0 + ey), max(0, x0):max(0, x0 + w * ex)] = c
    rgb = np.array(PALETTE, dtype=np.uint8)[out]
    Image.fromarray(rgb).resize((320 * scale, 200 * scale), Image.NEAREST).save(path)
