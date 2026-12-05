"""Small synthetic rooms for rule tests."""

from __future__ import annotations

from jade_ascent.config import load_config
from jade_ascent.level import COLUMNS, ROWS, Room, parse_rooms
from jade_ascent.world import Controls, Game

STEP = 1 / 50
FLOOR = "#" * COLUMNS
AIR = "." * COLUMNS


def room(key: str, rows: list[str], **settings: str) -> str:
    """Room text: ``rows`` are the bottom of the map (padded with air above and on the right)."""
    body = [AIR] * (ROWS - len(rows)) + [r.ljust(COLUMNS, ".")[:COLUMNS] for r in rows]
    head = [f"[{key}]"] + [f"{k} = {v}" for k, v in settings.items()]
    return "\n".join(head + [f"|{r}|" for r in body])


def rooms(*texts: str) -> dict[str, Room]:
    return parse_rooms("\n\n".join(texts))


def game(*texts: str, overrides: tuple[str, ...] = ()) -> Game:
    return Game(load_config(overrides=list(overrides)), rooms(*texts))


def run(g: Game, controls: Controls, seconds: float) -> list[str]:
    """Run for a while; returns every event that happened."""
    events = []
    for _ in range(round(seconds / STEP)):
        g.update(controls, STEP)
        events += g.state.events
    return events


def tap(g: Game, controls: Controls) -> list[str]:
    """One tick with these controls, then one with nothing held (fire is edge-triggered)."""
    g.update(controls, STEP)
    events = list(g.state.events)
    g.update(Controls(), STEP)
    return events + g.state.events
