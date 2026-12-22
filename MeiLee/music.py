"""Music for play, composed and synthesised by code.

Each room theme has a :class:`Style` (mode, tempo, lead instrument, beat).
:func:`compose` writes a :class:`Score` from it with a seeded generator:
two motifs on a pentatonic mode, set as a 16-bar tune in four phrases
(A, A', B, A'' coming home to the root) over a drone bass, zither
arpeggios and percussion. :func:`render` plays the score with small
additive instruments into a loop whose end wraps into its start, so it
repeats without a seam. Everything is pure numpy and tested headless.

Two styles belong to the ending (:mod:`MeiLee.ending`): ``homecoming`` while
the shards of the great seal gather, and ``victory``, which opens on a rising
call of its own (``Style.opening``) and is ``grand``: a second horn under the
first, strings, bells, and a drum roll into every phrase.
"""

from __future__ import annotations

import zlib
from dataclasses import dataclass, field

import numpy as np

#: The five Chinese pentatonic modes, as semitones above the mode's own root.
MODES = {
    "gong": (0, 2, 4, 7, 9),        # bright, major-like
    "shang": (0, 2, 5, 7, 10),
    "jue": (0, 3, 5, 8, 10),
    "zhi": (0, 2, 5, 7, 9),
    "yu": (0, 3, 5, 7, 10),         # dark, minor-like
}
BEATS_PER_BAR = 4
BARS = 16
PHRASE_BARS = 4


@dataclass(frozen=True, slots=True)
class Style:
    """How a theme sounds."""

    mode: str
    root: float                     # Hz of the mode's root in the melody's octave
    tempo: float                    # beats per minute
    lead: str                       # "flute", "zither" or "horn"
    drums: str                      # a 16-step pattern: "B" drum, "w" woodblock, "." rest
    busy: float                     # 0..1, how many short notes the melody uses
    gong: bool = False              # a gong at the start of every phrase
    bells: bool = False             # small bells ringing high above the tune
    grand: bool = False             # the whole band: second horn, strings, drum rolls
    opening: tuple[tuple[float, int], ...] = ()      # the first motif (beats, degree) instead of a random one


STYLES: dict[str, Style] = {
    "outdoor": Style("gong", 392.0, 92, "flute", "B...w...B.w.w...", 0.45),
    "dusk": Style("zhi", 349.2, 80, "flute", "B.......w...w...", 0.35),
    "snow": Style("shang", 440.0, 72, "zither", "B...........w...", 0.3),
    "cave": Style("yu", 293.7, 76, "zither", "B.....w.B.......", 0.35, gong=True),
    "ice": Style("jue", 466.2, 84, "zither", "B...w.....w.....", 0.4),
    "temple": Style("gong", 329.6, 68, "flute", "B.......B...w.w.", 0.3, gong=True),
    "night": Style("yu", 370.0, 74, "flute", "B.....w.....w...", 0.35),
    "mist": Style("yu", 293.7, 58, "flute", "B...............", 0.18),
    "battle": Style("yu", 329.6, 132, "zither", "B.wBB.w.B.wBB.ww", 0.7, gong=True),
    "homecoming": Style("gong", 293.7, 84, "zither", "B.......B.......", 0.4, bells=True),
    "victory": Style("gong", 293.7, 120, "horn", "B..wB.w.B.BwB.ww", 0.5, gong=True, bells=True, grand=True,
                     opening=((1.0, 5), (0.5, 7), (0.5, 8), (1.5, 9), (0.5, 8))),
}


@dataclass(frozen=True, slots=True)
class Note:
    """One note of one voice."""

    start: float                    # in beats
    length: float                   # in beats
    pitch: float                    # Hz
    voice: str                      # instrument
    velocity: float = 1.0


@dataclass(slots=True)
class Score:
    """A composed piece, ready to be played."""

    style: Style
    beats: int
    notes: list[Note] = field(default_factory=list)


def _seed(name: str) -> int:
    return zlib.crc32(name.encode("utf-8"))


def degree_pitch(style: Style, degree: int) -> float:
    """Frequency of a scale degree (0 = root; 5 = the root an octave up)."""
    scale = MODES[style.mode]
    octave, step = divmod(degree, len(scale))
    return style.root * 2 ** (octave + scale[step] / 12)


#: Rhythm cells of one beat (lengths in beats), plain first.
CELLS = ((1.0,), (0.5, 0.5), (0.75, 0.25), (0.25, 0.25, 0.5), (1.5,), (0.5, 0.25, 0.25))


def _motif(rng: np.random.Generator, busy: float, start_degree: int) -> list[tuple[float, int]]:
    """A one-bar motif: (length in beats, scale degree) pairs, moving mostly by step."""
    notes: list[tuple[float, int]] = []
    beat, degree = 0.0, start_degree
    while beat < BEATS_PER_BAR - 1e-6:
        plain = rng.random() > busy
        cell = CELLS[0] if plain else CELLS[int(rng.integers(1, len(CELLS)))]
        for length in cell:
            if beat + length > BEATS_PER_BAR + 1e-6:
                length = BEATS_PER_BAR - beat
            if length <= 1e-6:
                break
            notes.append((length, degree))
            beat += length
            degree = int(np.clip(degree + rng.choice((-2, -1, -1, 1, 1, 2, 0)), 1, 9))
    return notes


def _vary(motif: list[tuple[float, int]], rng: np.random.Generator, end: int | None = None) -> list[tuple[float, int]]:
    """The same rhythm with a few notes moved; optionally ending on ``end``."""
    out = [(length, int(np.clip(d + (rng.choice((-1, 1)) if rng.random() < 0.3 else 0), 1, 9))) for length, d in motif]
    if end is not None:
        out[-1] = (out[-1][0], end)
    return out


def compose(name: str) -> Score:
    """A 16-bar tune for the style ``name`` (deterministic: the same name gives the same tune)."""
    style = STYLES[name]
    rng = np.random.default_rng(_seed(name))
    a, b = _motif(rng, style.busy, 5), _motif(rng, style.busy, 7)
    if style.opening:
        a = list(style.opening)
    home = 5                                                   # the root, an octave up
    phrases = [
        [a, _vary(a, rng), a, _vary(a, rng, end=home + 2)],             # A: statement, ends on the fifth
        [_vary(a, rng), _vary(b, rng), a, _vary(a, rng, end=home - 1)],  # A': answer
        [b, _vary(b, rng), b, _vary(b, rng, end=home + 3)],             # B: contrast, higher
        [a, _vary(a, rng), _vary(b, rng), _vary(a, rng, end=home)],     # A'': home to the root
    ]
    score = Score(style, BARS * BEATS_PER_BAR)
    beat = 0.0
    for phrase in phrases:
        for bar in phrase:
            for length, degree in bar:
                score.notes.append(Note(beat, length * 0.95, degree_pitch(style, degree), style.lead, 0.8))
                if style.grand:                                # the second horn, mostly a third or a fourth below
                    score.notes.append(Note(beat, length * 0.95, degree_pitch(style, degree - 2), "second", 0.45))
                beat += length
    # drone bass: root and fifth, two octaves down, on every half bar
    for bar in range(BARS):
        for half, degree in enumerate((0, 3)):
            score.notes.append(Note(bar * 4 + half * 2, 2.0, degree_pitch(style, degree) / 4, "bass", 0.7))
    # zither arpeggio: root, fifth, octave, fifth, in eighths
    if style.lead != "zither" or style.busy < 0.6:
        for bar in range(BARS):
            chord = (0, 3, 5, 3) if (bar // PHRASE_BARS) != 2 else (1, 4, 6, 4)
            for k in range(8):
                score.notes.append(Note(bar * 4 + k * 0.5, 0.5, degree_pitch(style, chord[k % 4]) / 2, "pluck", 0.35))
    if style.bells:
        for bar in range(BARS):
            for k, degree in enumerate((10, 13, 12, 13) if style.grand else (13, 10)):
                step = BEATS_PER_BAR / (4 if style.grand else 2)
                score.notes.append(Note(bar * 4 + (k + 0.5) * step, 0.5, degree_pitch(style, degree), "bell", 0.22))
    if style.grand:
        for bar in range(BARS):
            for degree in (0, 2, 3) if (bar // PHRASE_BARS) != 2 else (1, 3, 4):
                score.notes.append(Note(bar * 4, 4.0, degree_pitch(style, degree), "strings", 0.2))
            if bar % PHRASE_BARS == PHRASE_BARS - 1:           # a drum roll swelling into the next phrase
                for k in range(8):
                    score.notes.append(Note(bar * 4 + 2 + k * 0.25, 0.25, 0.0, "drum", 0.25 + 0.06 * k))
    # percussion
    for bar in range(BARS):
        for step, hit in enumerate(style.drums):
            if hit != ".":
                score.notes.append(Note(bar * 4 + step * 0.25, 0.25, 0.0, "drum" if hit == "B" else "block", 0.6))
        if style.gong and bar % PHRASE_BARS == 0:
            score.notes.append(Note(bar * 4, 4.0, 0.0, "gong", 0.5))
    return score


# ------------------------------------------------------------------ instruments
def _env(n: int, rate: int, attack: float, decay: float) -> np.ndarray:
    t = np.arange(n, dtype=np.float32) / rate
    return np.minimum(1.0, t / max(attack, 1e-4)) * np.exp(-t * decay)


def _flute(freq: float, n: int, rate: int, rng: np.random.Generator) -> np.ndarray:
    t = np.arange(n, dtype=np.float32) / rate
    vibrato = 1 + 0.006 * np.sin(2 * np.pi * 5.5 * t) * np.minimum(1.0, t / 0.25)
    phase = 2 * np.pi * np.cumsum(freq * vibrato) / rate
    tone = np.sin(phase) + 0.25 * np.sin(2 * phase) + 0.08 * np.sin(3 * phase)
    breath = rng.normal(0, 0.06, n).astype(np.float32) * _env(n, rate, 0.02, 9.0)
    release = np.minimum(1.0, (n - np.arange(n)) / (0.04 * rate))
    return (tone * np.minimum(1.0, t / 0.05) * release + breath).astype(np.float32) * 0.55


def _pluck(freq: float, n: int, rate: int, brightness: float = 1.0) -> np.ndarray:
    """A plucked string: harmonics that die away faster the higher they are."""
    t = np.arange(n, dtype=np.float32) / rate
    out = np.zeros(n, dtype=np.float32)
    for h in range(1, 7):
        if freq * h > rate / 2:
            break
        out += np.sin(2 * np.pi * freq * h * t) * np.exp(-t * (2.5 + 1.6 * h / brightness)) / h
    return out * _env(n, rate, 0.002, 0.0) * 0.7


def _horn(freq: float, n: int, rate: int) -> np.ndarray:
    """A reedy festival horn: many harmonics that open up as the note is blown."""
    t = np.arange(n, dtype=np.float32) / rate
    vibrato = 1 + 0.005 * np.sin(2 * np.pi * 5.8 * t) * np.minimum(1.0, t / 0.3)
    phase = 2 * np.pi * np.cumsum(freq * vibrato) / rate
    blown = np.minimum(1.0, t / 0.07)
    out = np.zeros(n, dtype=np.float32)
    for h in range(1, 9):
        if freq * h > rate / 2.2:
            break
        out += np.sin(h * phase) * blown ** (0.6 + 0.35 * h) / h ** 1.15
    release = np.minimum(1.0, (n - np.arange(n)) / (0.05 * rate))
    return (out * release * (0.8 + 0.2 * np.exp(-t * 6))).astype(np.float32) * 0.5


def _strings(freq: float, n: int, rate: int) -> np.ndarray:
    """A soft pad: three slightly detuned voices swelling in and out."""
    t = np.arange(n, dtype=np.float32) / rate
    out = np.zeros(n, dtype=np.float32)
    for detune in (0.996, 1.0, 1.004):
        for h in range(1, 5):
            out += np.sin(2 * np.pi * freq * detune * h * t) / h ** 1.6
    swell = np.minimum(1.0, t / 0.25) * np.minimum(1.0, (n - np.arange(n)) / (0.4 * rate))
    return (out * swell).astype(np.float32) * 0.3


def _bell(freq: float, n: int, rate: int) -> np.ndarray:
    """A small bronze bell."""
    t = np.arange(n, dtype=np.float32) / rate
    out = np.zeros(n, dtype=np.float32)
    for ratio, amp, decay in ((1.0, 1.0, 2.5), (2.76, 0.45, 5.0), (5.4, 0.2, 9.0)):
        if freq * ratio < rate / 2:
            out += amp * np.sin(2 * np.pi * freq * ratio * t) * np.exp(-t * decay)
    return out * _env(n, rate, 0.002, 0.0) * 0.6


def _bass(freq: float, n: int, rate: int) -> np.ndarray:
    t = np.arange(n, dtype=np.float32) / rate
    return (np.sin(2 * np.pi * freq * t) + 0.3 * np.sin(4 * np.pi * freq * t)) * _env(n, rate, 0.03, 1.6) * 0.6


def _drum(n: int, rate: int, rng: np.random.Generator) -> np.ndarray:
    t = np.arange(n, dtype=np.float32) / rate
    body = np.sin(2 * np.pi * np.cumsum(90 * np.exp(-t * 18) + 48) / rate) * np.exp(-t * 9)
    skin = rng.normal(0, 0.2, n).astype(np.float32) * np.exp(-t * 40)
    return (body + skin).astype(np.float32) * 0.9


def _block(n: int, rate: int) -> np.ndarray:
    t = np.arange(n, dtype=np.float32) / rate
    return (np.sin(2 * np.pi * 1250 * t) * np.exp(-t * 70)).astype(np.float32) * 0.45


def _gong(n: int, rate: int) -> np.ndarray:
    """Inharmonic partials with a slow shimmer."""
    t = np.arange(n, dtype=np.float32) / rate
    out = np.zeros(n, dtype=np.float32)
    for ratio, amp, decay in ((1.0, 1.0, 0.7), (1.52, 0.6, 0.9), (2.27, 0.4, 1.2), (3.1, 0.25, 1.6)):
        out += amp * np.sin(2 * np.pi * 98 * ratio * t * (1 + 0.002 * np.sin(2 * np.pi * 0.7 * t))) * np.exp(-t * decay)
    return out * _env(n, rate, 0.01, 0.0) * 0.35


def render(score: Score, rate: int) -> np.ndarray:
    """The score as float samples in -1..1, one seamless loop (notes past the end wrap to the start)."""
    beat = 60.0 / score.style.tempo
    total = int(round(score.beats * beat * rate))
    out = np.zeros(total, dtype=np.float32)
    rng = np.random.default_rng(_seed(score.style.mode) + 1)
    for note in score.notes:
        start = int(round(note.start * beat * rate))
        ring = {"pluck": 1.2, "zither": 2.5, "bass": 1.0, "drum": 0.5, "block": 0.15, "gong": 5.0,
                "bell": 1.5, "strings": 0.4}.get(note.voice, 0.0)
        n = max(1, int((note.length * beat + ring) * rate))
        if note.voice == "flute":
            n = max(1, int(note.length * beat * rate))
            sound = _flute(note.pitch, n, rate, rng)
        elif note.voice in ("zither", "pluck"):
            sound = _pluck(note.pitch, n, rate, 1.6 if note.voice == "zither" else 0.8)
        elif note.voice in ("horn", "second"):
            n = max(1, int(note.length * beat * rate))
            sound = _horn(note.pitch, n, rate)
        elif note.voice == "strings":
            sound = _strings(note.pitch, n, rate)
        elif note.voice == "bell":
            sound = _bell(note.pitch, n, rate)
        elif note.voice == "bass":
            sound = _bass(note.pitch, n, rate)
        elif note.voice == "drum":
            sound = _drum(n, rate, rng)
        elif note.voice == "block":
            sound = _block(n, rate)
        else:
            sound = _gong(n, rate)
        sound = sound * note.velocity
        idx = (start + np.arange(n)) % total                      # wrap the tail into the loop's start
        np.add.at(out, idx, sound)
    peak = float(np.max(np.abs(out))) or 1.0
    return (out / peak * 0.8).astype(np.float32)


def track_for(theme: str, boss_room: bool) -> str:
    """Which style plays in a room."""
    return "battle" if boss_room else theme if theme in STYLES else "outdoor"
