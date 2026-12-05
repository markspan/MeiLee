"""Sprite images and figure poses from the tape.

Format (frame builder at ``$2706``/``$268D``, verified against the live
sprite buffers): 210 images, each described by four tables indexed by image
number.

======================  ==============================================
``$59BD`` / ``$5A8F``   data pointer, low / high bytes
``$5B61``               row count ``n``
``$5C33``               colour (low nibble, a C64 colour)
``$5CBF``               width flag: 0 = 8 pixels, otherwise 16
======================  ==============================================

A narrow image is ``n + 1`` bytes, one per sprite row from the top. A wide
image is ``n`` rows of two bytes. Pixels are hi-res and the original shows
sprites stretched to double width.

A *figure* on screen is two images drawn on top of each other in different
colours: pose ``p`` uses images ``p`` and ``p + 1``. Which poses an action
uses was measured by playing the original in ``tools/re``: every figure
shares one set of animation states (:class:`Anim`) and the pose is the state
plus a base per actor (:class:`ActorKind`). The Ninja has one layer only.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum, IntEnum

from .image import MemoryImage

IMAGE_COUNT = 210
IMAGE_PTR_LOW, IMAGE_PTR_HIGH = 0x59BD, 0x5A8F
IMAGE_ROWS = 0x5B61
IMAGE_COLOUR = 0x5C33
IMAGE_WIDE = 0x5CBF
SPRITE_ROWS = 21
PIXEL_STRETCH = 2            # sprites are X-expanded


@dataclass(frozen=True, slots=True)
class SpriteImage:
    """One hi-res image: ``rows[y]`` is a bit mask, most significant pixel left."""

    rows: tuple[int, ...]
    width: int               # 8 or 16 source pixels
    colour: int

    def pixels(self) -> list[tuple[int, int]]:
        """(x, y) of every set source pixel."""
        return [(x, y) for y, bits in enumerate(self.rows)
                for x in range(self.width) if bits >> (self.width - 1 - x) & 1]


def decode_image(image: MemoryImage, number: int) -> SpriteImage:
    address = image.split_word(IMAGE_PTR_LOW, IMAGE_PTR_HIGH, number)
    count = image.byte(IMAGE_ROWS + number)
    colour = image.byte(IMAGE_COLOUR + number) & 0x0F
    if image.byte(IMAGE_WIDE + number):
        data = image.block(address, 2 * count)
        rows = tuple(data[2 * k] << 8 | data[2 * k + 1] for k in range(count))
        return SpriteImage(rows, 16, colour)
    rows = tuple(image.block(address, min(count + 1, SPRITE_ROWS)))
    return SpriteImage(rows, 8, colour)


def decode_images(image: MemoryImage) -> tuple[SpriteImage, ...]:
    return tuple(decode_image(image, n) for n in range(IMAGE_COUNT))


class Anim(IntEnum):
    """Animation states shared by every figure (the original's ``$4F58,X``).

    The pose shown is ``state + ActorKind.base``. Values measured in
    ``tools/re``; L/R pairs face left/right. Two-step cycles alternate a
    state with ``state + 2``.
    """

    STAND_LEFT = 1
    STAND_RIGHT = 3
    PUNCH_LEFT = 5
    PUNCH_RIGHT = 7
    JUMP = 9
    WALK_LEFT = 15
    WALK_RIGHT = 19
    JUMP_RISE = 31
    LEAP = 39
    WAIT = 43            # Yamo before entering
    STRIKE_LEFT = 49     # Ninja's attack
    DUCK = 67
    CLIMB = 69


class ActorKind(Enum):
    """Who is drawn: pose base and number of sprite layers."""

    PLAYER = (-1, 2)
    YAMO = (69, 2)
    NINJA = (139, 1)

    @property
    def base(self) -> int:
        return self.value[0]

    @property
    def layers(self) -> int:
        return self.value[1]

    def pose(self, state: int) -> int:
        return state + self.base


#: Two-step cycles (state, state + 2).
CYCLES = frozenset({Anim.WALK_LEFT, Anim.WALK_RIGHT, Anim.LEAP, Anim.STRIKE_LEFT, Anim.WAIT})
