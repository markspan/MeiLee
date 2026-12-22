"""When things happen in the ending, and what is heard then."""

from __future__ import annotations

import math
from dataclasses import dataclass

from ..config import EndingConfig

SHARD_NOTES = 8                          # chimes in rising order (``audio``: "shard 0" to "shard 7")
FLIGHT = 2.6                             # how long a shard flies (s)


@dataclass(frozen=True, slots=True)
class Cues:
    """When things happen (s)."""

    whole: float                 # the last shard is in place
    village: float               # the picture changes to the village
    sweep: float                 # the light sets out over the village
    alive: float                 # ... and has reached its far end
    evening: float               # the sun begins to set
    night: float                 # the festival
    landings: tuple[float, ...]  # every shard, in the order they arrive
    firework_every: float

    @classmethod
    def of(cls, cfg: EndingConfig) -> Cues:
        n = max(2, cfg.shards)
        first = min(FLIGHT + 0.6, cfg.gather_time * 0.5)
        breath = min(1.2, (cfg.gather_time - first) * 0.2)            # held before the last one
        gathered = cfg.gather_time - breath
        landings = [first + (gathered - first) * (k / max(1, n - 2)) ** 0.8 for k in range(n - 1)]
        village = cfg.gather_time + cfg.dawn_time
        sweep = village + cfg.grey_time
        alive = sweep + cfg.sweep_time
        evening = alive + cfg.morning_time
        return cls(cfg.gather_time, village, sweep, alive, evening, evening + cfg.dusk_time,
                   (*landings, cfg.gather_time), cfg.firework_every)

    def next_stop(self, time: float) -> float | None:
        """Where a press of fire takes the story: the whole seal, the village, the festival; then None (done)."""
        return next((stop for stop in (self.whole, self.village, self.night) if time < stop), None)

    def sounds(self, before: float, now: float) -> list[str]:
        """The sounds due after ``before`` and up to ``now``."""
        out = [f"shard {k * SHARD_NOTES // (len(self.landings) - 1)}" for k, at in enumerate(self.landings[:-1])
               if before < at <= now]
        if before < self.whole <= now:
            out.append("whole")
        if self.firework_every > 0 and now >= self.night:
            k = math.floor((now - self.night) / self.firework_every)
            if before < self.night + k * self.firework_every <= now:
                out.append("firework")
        return out
