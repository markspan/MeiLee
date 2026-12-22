"""The rules: Mei Lee, her foes, hazards, seals, gates, rooms and the things to find.

Pure Python with no pygame, so every rule can be tested headless. Call :meth:`Game.update` once per logic tick with
that tick's :class:`Controls`. A :class:`Game` owns the :class:`GameState` and a handful of systems, one per concern
(``hero``, ``foes``, ``footwork``, ``hazards``, ``contraptions``, ``goods``, ``voyage``, ``locks``, ``passage``), each
in the module of that name; what sets the kinds of foes apart is in ``traits`` and in one tactics class per kind.
"""

from .game import Game
from .golem import SHAKE_TIME
from .state import Blade, Controls, Enemy, GameState, Kind, Mode, Phase, Player
from .traits import SIZES
from .view import RoomView, jump_rows
from .warden import act_top

__all__ = [
    "Blade",
    "Controls",
    "Enemy",
    "Game",
    "GameState",
    "Kind",
    "Mode",
    "Phase",
    "Player",
    "RoomView",
    "SHAKE_TIME",
    "SIZES",
    "act_top",
    "jump_rows",
]
