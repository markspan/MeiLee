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


def _swell(samples: np.ndarray) -> np.ndarray:
    """Rising from silence to full and quickly gone again."""
    share = np.linspace(0, 1, len(samples), dtype=np.float32)
    return samples * share * np.minimum(1, (1 - share) * 8)


def _mix(*parts: np.ndarray) -> np.ndarray:
    length = max(len(p) for p in parts)
    out = np.zeros(length, dtype=np.float32)
    for p in parts:
        out[:len(p)] += p
    return out


def _trophy(rate: int) -> np.ndarray:
    """A find held high: a quick run up to a ringing chord, with jade chimes falling over it."""
    run = [tone(_note(step), 0.075, rate, "triangle", decay=9, volume=0.38) for step in (5, 7, 8, 10)]
    chord = _mix(*(tone(_note(step), 1.3, rate, "triangle", decay=2.6, volume=0.2) for step in (10, 12, 13, 15)),
                 *(np.concatenate([np.zeros(int((0.09 * k + 0.05) * rate), np.float32),
                                   tone(_note(step) * 2, 0.5, rate, "sine", decay=9, volume=0.13)])
                   for k, step in enumerate((15, 18, 17, 15, 13, 15, 20))))
    return np.concatenate([*run, chord])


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
        "death": phrase((7, 5, 3, 0), 0.16, rate, "square") * 0.7,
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
        "deny": _mix(tone(520, 0.1, rate, "square", slide=0.7, decay=30, volume=0.22),     # a blow glancing off scales
                     tone(1240, 0.16, rate, "triangle", slide=0.95, decay=20, volume=0.22),
                     noise(0.05, rate, 60, 0.3, seed=16)),
        "inhale": _mix(_swell(noise(0.45, rate, 0, 0.3, seed=60)),                 # a great breath drawn in
                       tone(70, 0.4, rate, "sine", slide=1.9, decay=3, volume=0.2)),
        "dazed": _mix(tone(430, 0.5, rate, "sine", slide=0.55, decay=5, volume=0.28),     # winded: a falling groan
                      tone(108, 0.5, rate, "square", slide=0.6, decay=6, volume=0.14)),
        "roar": _mix(noise(1.1, rate, 2.4, 0.5, seed=61),
                     tone(74, 1.1, rate, "square", slide=0.6, decay=2.2, volume=0.24),
                     tone(111, 1.0, rate, "square", slide=0.5, decay=2.6, volume=0.14)),
        "enemy": tone(110, 0.2, rate, "triangle", slide=1.3, decay=8, volume=0.3),
        "flame": _mix(noise(0.5, rate, 5, 0.3, seed=15),                          # a vent catching: a soft roar
                      tone(65, 0.45, rate, "sine", slide=1.4, decay=6, volume=0.25)),
        "pole": _mix(noise(0.35, rate, 9, 0.12, seed=40),
                     tone(210, 0.16, rate, "sine", slide=0.6, decay=18, volume=0.14)),
        "aboard": _mix(tone(120, 0.16, rate, "sine", slide=0.7, decay=20, volume=0.4),       # feet on hollow planks
                       noise(0.3, rate, 12, 0.14, seed=41)),
        "splash": _mix(noise(0.6, rate, 7, 0.45, seed=42),
                       tone(260, 0.25, rate, "sine", slide=0.4, decay=12, volume=0.2)),
        "search": np.concatenate([noise(0.12, rate, 22, 0.16, seed=43 + k) for k in range(4)]),       # rustling
        "empty": _mix(tone(196, 0.1, rate, "triangle", decay=22, volume=0.25), noise(0.08, rate, 40, 0.1, seed=48)),
        "gem": _trophy(rate),
        "drum": _mix(tone(82, 0.55, rate, "sine", slide=0.72, decay=7, volume=0.75),                  # a temple drum
                     tone(164, 0.2, rate, "sine", slide=0.8, decay=16, volume=0.25),
                     noise(0.05, rate, 60, 0.35, seed=50)),
        "creak": _mix(tone(140, 0.4, rate, "square", slide=1.5, decay=6, volume=0.07),
                      noise(0.3, rate, 12, 0.1, seed=51)),
        "crumble": _mix(noise(0.4, rate, 9, 0.35, seed=52),
                        tone(105, 0.3, rate, "sine", slide=0.5, decay=10, volume=0.3)),
        "crack": _mix(noise(0.05, rate, 70, 0.35, seed=53), tone(1900, 0.12, rate, "triangle", slide=0.8, decay=30,
                                                                 volume=0.16)),
        "shatter": _mix(noise(0.3, rate, 16, 0.3, seed=54),
                        *(tone(_note(step) * 3, 0.35, rate, "sine", decay=14, volume=0.09)
                          for step in (9, 11, 14, 17))),
        **{f"shard {k}": _mix(tone(_note(step), 0.5, rate, "sine", decay=9, volume=0.3),     # jade on jade
                              tone(_note(step) * 2.76, 0.2, rate, "sine", decay=24, volume=0.14),
                              noise(0.02, rate, 80, 0.12, seed=20 + k))
           for k, step in enumerate((5, 7, 8, 9, 10, 12, 13, 14))},
        "whole": _mix(*(tone(110 * ratio, 2.8, rate, "sine", decay=decay, volume=volume)     # the great bell
                        for ratio, decay, volume in ((0.5, 1.3, 0.4), (1.0, 1.5, 0.45), (1.19, 1.9, 0.2),
                                                     (2.0, 2.2, 0.25), (2.76, 3.2, 0.16), (4.07, 4.5, 0.1))),
                      noise(0.08, rate, 40, 0.3, seed=30)),
        "firework": _mix(noise(0.7, rate, 6, 0.16, seed=31), tone(75, 0.25, rate, "sine", slide=0.6, decay=12,
                                                                  volume=0.28)),
        "victory": phrase((5, 7, 9, 10, 12, 10, 12, 14, 15), 0.14, rate),
        "game over": phrase((9, 7, 5, 4, 2, 0), 0.2, rate),
        "title": phrase((5, 7, 9, 7, 10, 9, 7, 5, 4, 5), 0.16, rate),
    }


class Audio:
    """Plays the synthesised sounds through pygame's mixer, if there is one."""

    def __init__(self, enabled: bool, volume: float, rate: int, music: bool = True, music_volume: float = 0.3,
                 fade: float = 1.2) -> None:
        self.sounds: dict[str, object] = {}
        self.music_on, self.music_volume, self.fade_ms = music, music_volume, int(fade * 1000)
        self._tracks: dict[str, object] = {}
        self._playing: str | None = None
        self._wanted: str | None = None
        self._channel: object | None = None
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
            pygame.mixer.set_reserved(1)
            self._channel = pygame.mixer.Channel(0)                   # music gets a channel of its own
        except Exception:      # no audio device: play silently
            self.sounds, self._channel = {}, None

    def prepare(self, *tracks: str) -> None:
        """Compose music ahead of time, so it starts the moment it is asked for."""
        if self._channel is not None:
            for name in tracks:
                self._track(name)

    def music(self, track: str | None, at_once: bool = False) -> None:
        """Play a music style on a loop (crossfading from the last unless ``at_once``), or ``None`` to fade out."""
        self._wanted = track
        if self._channel is None:
            return
        want = track if self.music_on else None
        if want == self._playing:
            return
        channel = self._channel
        if want is None:
            channel.fadeout(self.fade_ms)  # type: ignore[attr-defined]
        else:
            channel.fadeout(self.fade_ms // 2)  # type: ignore[attr-defined]
            # type: ignore[attr-defined]
            channel.play(self._track(want), loops=-1, fade_ms=0 if at_once else self.fade_ms)
        self._playing = want

    def toggle_music(self) -> None:
        self.music_on = not self.music_on
        self.music(self._wanted)

    def _track(self, name: str) -> object:
        """A style's loop as a pygame Sound, composed the first time it is needed."""
        if name not in self._tracks:
            import pygame

            from .music import compose, render
            freq, _size, channels = pygame.mixer.get_init()
            data = (np.clip(render(compose(name), freq) * self.music_volume, -1, 1) * 32767).astype(np.int16)
            if channels > 1:
                data = np.repeat(data[:, None], channels, axis=1)
            self._tracks[name] = pygame.sndarray.make_sound(np.ascontiguousarray(data))
        return self._tracks[name]

    def play(self, name: str) -> None:
        sound = self.sounds.get(name)
        if sound is not None:
            sound.play()  # type: ignore[attr-defined]
