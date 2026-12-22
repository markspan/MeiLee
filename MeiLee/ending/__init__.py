"""The ending: the shards of the great jade seal come home, and the valley comes back to life.

Like the backdrops, everything here is a pure function of the time, so any
moment can be drawn on its own. :class:`Cues` says when things happen:

* **the summit** - shards fly in out of the night and lock together over
  Mei Lee; with the last one the great seal is whole, the Warden dissolves
  into petals of light and the day breaks;
* **the village** - grey and silent by the river, until the seal's light
  sweeps over it; smoke rises, the mill turns, people come out and cheer, and
  Mei Lee comes home on the ferry;
* **the festival** - evening falls, the lanterns burn, fireworks go up.

:meth:`Cues.sounds` names the sounds due between two moments, for the app.
"""

from .cues import Cues
from .ending import Ending
from .seal import break_seal, paint_seal

__all__ = [
    "Cues",
    "Ending",
    "break_seal",
    "paint_seal",
]
