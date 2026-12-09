"""Sound effects and jingles, synthesised with numpy.

:func:`synthesize` is pure (it returns sample arrays), so it is tested
headless; :class:`Audio` hands the samples to pygame's mixer when there is
one and stays silent otherwise. The jingles are short pentatonic phrases.
"""

from __future__ import annotations

import numpy as np

PENTATONIC = (0, 2, 4, 7, 9)       # semitones of the major pentatonic scale
BASE_NOTE = 220.0                  # Hz, the scale's root


def _note(step: int) -> float:
    octave, degree = divmod(step, len(PENTATONIC))
    return BASE_NOTE * 2 ** (octave + PENTATONIC[degree] / 12)


def _envelope(n: int, attack: float, rate: int, decay: float) -> np.ndarray:
    t = np.arange(n) / rate
    env = np.minimum(1.0, t / max(attack, 1e-4)) * np.exp(-t * decay)
    return env.astype(np.float32)


def tone(freq: float, seconds: float, rate: int, wave: str = "square", slide: float = 0.0,
         decay: float = 6.0, volume: float = 0.5) -> np.ndarray:
    """One note; ``slide`` multiplies the pitch over the note (2.0 = an octave up)."""
    n = max(1, int(seconds * rate))
    t = np.arange(n) / rate
    freqs = freq * (1 + (slide - 1) * t / seconds) if slide else np.full(n, freq)
    phase = np.cumsum(freqs) / rate
    if wave == "square":
        signal = np.sign(np.sin(2 * np.pi * phase))
    elif wave == "triangle":
        signal = 2 * np.abs(2 * (phase % 1) - 1) - 1
    else:
        signal = np.sin(2 * np.pi * phase)
    return (signal * _envelope(n, 0.004, rate, decay) * volume).astype(np.float32)


def noise(seconds: float, rate: int, decay: float = 20.0, volume: float = 0.5, seed: int = 1) -> np.ndarray:
    n = max(1, int(seconds * rate))
    rng = np.random.default_rng(seed)
    return (rng.uniform(-1, 1, n) * _envelope(n, 0.001, rate, decay) * volume).astype(np.float32)


def phrase(steps: tuple[int, ...], beat: float, rate: int, wave: str = "triangle") -> np.ndarray:
    return np.concatenate([tone(_note(s), beat, rate, wave, decay=4.0, volume=0.45) for s in steps])


def _mix(*parts: np.ndarray) -> np.ndarray:
    length = max(len(p) for p in parts)
    out = np.zeros(length, dtype=np.float32)
    for p in parts:
        out[:len(p)] += p
    return out


def synthesize(rate: int) -> dict[str, np.ndarray]:
    """Every sound as float samples in -1..1, keyed by the event that plays it."""
    return {
        "jump": tone(300, 0.12, rate, "square", slide=1.8, decay=14, volume=0.25),
        "punch": _mix(noise(0.07, rate, 45, 0.5), tone(140, 0.07, rate, "sine", decay=30, volume=0.4)),
        "kick": _mix(noise(0.12, rate, 25, 0.45, seed=2), tone(200, 0.12, rate, "square", slide=0.5, volume=0.2)),
        "swing": noise(0.1, rate, 18, 0.25, seed=3),
        "hit": _mix(tone(90, 0.12, rate, "sine", slide=0.6, decay=18, volume=0.7), noise(0.05, rate, 60, 0.4)),
        "knockdown": _mix(tone(160, 0.3, rate, "square", slide=0.4, decay=8, volume=0.3), noise(0.15, rate, 20, 0.3)),
        "hurt": tone(520, 0.45, rate, "square", slide=0.3, decay=4, volume=0.3),
        "seal": np.concatenate([tone(_note(9), 0.07, rate, "triangle", decay=10, volume=0.4),
                                tone(_note(12), 0.16, rate, "triangle", decay=8, volume=0.4)]),
        "gate": phrase((12, 11, 10, 9, 7, 5), 0.07, rate, "square") * 0.6,
        "extra life": phrase((5, 7, 9, 10, 12, 14), 0.06, rate),
        "throw": _mix(noise(0.35, rate, 6, 0.45, seed=12),                      # dragon fire: a roaring whoosh
                      tone(110, 0.3, rate, "square", slide=0.6, decay=6, volume=0.2)),
        "shoot": _mix(tone(380, 0.09, rate, "triangle", slide=0.7, decay=22, volume=0.35),   # crossbow twang
                      noise(0.05, rate, 50, 0.2, seed=13)),
        "awaken": _mix(noise(0.6, rate, 5, 0.4, seed=14),                       # stone grinding awake
                       tone(55, 0.6, rate, "square", slide=1.3, decay=4, volume=0.25)),
        "smash": _mix(noise(0.16, rate, 28, 0.55, seed=4), tone(130, 0.14, rate, "sine", slide=0.5, decay=16,
                                                                    volume=0.5)),
        "roll": _mix(tone(70, 0.3, rate, "square", slide=0.85, decay=7, volume=0.18),
                     noise(0.3, rate, 9, 0.12, seed=5)),
        "burst": _mix(noise(0.28, rate, 14, 0.5, seed=6), tone(95, 0.2, rate, "sine", slide=0.6, decay=12, volume=0.5)),
        "treasure": np.concatenate([tone(_note(12), 0.05, rate, "triangle", decay=12, volume=0.35),
                                    tone(_note(14), 0.05, rate, "triangle", decay=12, volume=0.35),
                                    tone(_note(17), 0.14, rate, "triangle", decay=8, volume=0.35)]),
        "book": _mix(noise(0.12, rate, 30, 0.12, seed=7), phrase((7, 9, 12), 0.09, rate) * 0.7),
        "page": noise(0.09, rate, 40, 0.15, seed=8),
        "charm": _mix(phrase((17, 14, 12), 0.06, rate, "sine"), noise(0.2, rate, 15, 0.2, seed=9)),
        "leap": _mix(tone(60, 0.35, rate, "sine", slide=1.6, decay=6, volume=0.4), noise(0.3, rate, 10, 0.15, seed=10)),
        "quake": _mix(tone(42, 0.6, rate, "sine", slide=0.7, decay=5, volume=0.6),
                      noise(0.5, rate, 7, 0.35, seed=11),
                      tone(85, 0.3, rate, "square", slide=0.5, decay=9, volume=0.2)),
        "stumble": _mix(tone(150, 0.15, rate, "sine", slide=0.5, decay=20, volume=0.4), noise(0.1, rate, 40, 0.3)),
        "deflect": _mix(tone(880, 0.12, rate, "triangle", slide=0.8, decay=18, volume=0.3),
                        noise(0.08, rate, 50, 0.3, seed=12)),
        "enemy": tone(110, 0.2, rate, "triangle", slide=1.3, decay=8, volume=0.3),
        "victory": phrase((5, 7, 9, 10, 12, 10, 12, 14, 15), 0.14, rate),
        "game over": phrase((9, 7, 5, 4, 2, 0), 0.2, rate),
        "title": phrase((5, 7, 9, 7, 10, 9, 7, 5, 4, 5), 0.16, rate),
    }


class Audio:
    """Plays the synthesised sounds through pygame's mixer, if there is one."""

    def __init__(self, enabled: bool, volume: float, rate: int):
        self.sounds: dict[str, object] = {}
        if not enabled:
            return
        try:
            import pygame
            if not pygame.mixer.get_init():
                pygame.mixer.init(frequency=rate, size=-16, channels=1)
            freq, _size, channels = pygame.mixer.get_init()
            for name, samples in synthesize(freq).items():
                data = (np.clip(samples * volume, -1, 1) * 32767).astype(np.int16)
                if channels > 1:
                    data = np.repeat(data[:, None], channels, axis=1)
                self.sounds[name] = pygame.sndarray.make_sound(np.ascontiguousarray(data))
        except Exception:      # no audio device: play silently
            self.sounds = {}

    def play(self, name: str) -> None:
        sound = self.sounds.get(name)
        if sound is not None:
            sound.play()  # type: ignore[attr-defined]
