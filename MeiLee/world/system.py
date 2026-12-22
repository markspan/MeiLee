"""The base of every part of the rules."""

from __future__ import annotations

from typing import TYPE_CHECKING

from ..config import Config
from ..level import Room
from .state import GameState
from .view import RoomView

if TYPE_CHECKING:
    from .game import Game


class System:
    """One concern of the rules, working on the state of the game it belongs to."""

    def __init__(self, game: Game) -> None:
        self.game = game

    @property
    def cfg(self) -> Config:
        return self.game.cfg

    @property
    def state(self) -> GameState:
        return self.game.state

    @property
    def room(self) -> Room:
        return self.game.room

    @property
    def view(self) -> RoomView:
        """The room as Mei Lee meets it."""
        return self.game.view

    @property
    def enemy_view(self) -> RoomView:
        """The room as the foes meet it: they never leave."""
        return self.game.enemy_view
