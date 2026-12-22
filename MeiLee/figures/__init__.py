"""The characters, rendered as lit pixel art from rigged skeletons.

* **Mei Lee**, the hero: slim and long-legged, in a fitted crimson jacket
  with gold trim and frog buttons, navy trousers, wrapped forearms, a gold
  sash, and a high bun with a jade pin, a ribbon and a long ponytail.
* **The Crow**: lean and quick, in a violet hooded cloak with a long beaked
  bone mask, feathered shoulders and a staff.
* **The Golem**: a hunched brute of mossy stone with boulder shoulders,
  huge fists and a glowing heart-stone.
* **The terracotta archers**: soldiers of baked clay with traces of red and
  green paint, lamellar armour, topknots and crossbows.
* **The Dragon Warden**: a festival lion-dragon come to life: a huge round
  red-and-gold head with lashed eyes, a mirror, a horn, fur brows and a
  bearded gaping mouth, a long scaled cloth body with a fur fringe, furry
  legs and a pom-pom tail. He breathes fire.

A :class:`Character` holds a figure's proportions, materials, its drawing
function (shapes placed on the rig's joints, back to front) and its moves:
named loops of :class:`~MeiLee.poses.Rig`. :class:`FigureDrawer`
renders sprites through :mod:`MeiLee.raster` and caches them; facing
left is a mirror image. Each character has a module of its own.
"""

from .cast import CHARACTERS, Character
from .dragon import DRAGON_SAMPLES, WARDEN_BODY_MOVES, WARDEN_TURN_MOVES, dragon_girth, dragon_spine, hind_legs
from .drawer import FigureDrawer, together
from .frame import FAR, fist_at, flap, frames, leg
from .warden import WARDEN_BUILD, WARDEN_MATERIALS, fireball

__all__ = [
    "CHARACTERS",
    "Character",
    "DRAGON_SAMPLES",
    "FAR",
    "FigureDrawer",
    "WARDEN_BODY_MOVES",
    "WARDEN_BUILD",
    "WARDEN_MATERIALS",
    "WARDEN_TURN_MOVES",
    "dragon_girth",
    "dragon_spine",
    "fireball",
    "fist_at",
    "flap",
    "frames",
    "hind_legs",
    "leg",
    "together",
]
