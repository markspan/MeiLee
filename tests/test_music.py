"""The music composer and synthesiser, headless."""

from __future__ import annotations

import numpy as np
import pytest

from MeiLee.audio import Audio
from MeiLee.music import BARS, BEATS_PER_BAR, MODES, STYLES, compose, degree_pitch, render, track_for

RATE = 11025


def test_the_same_style_always_gives_the_same_tune() -> None:
    assert compose("outdoor").notes == compose("outdoor").notes
    assert compose("outdoor").notes != compose("cave").notes


@pytest.mark.parametrize("name", sorted(STYLES))
def test_every_melody_note_lies_in_the_style_mode(name: str) -> None:
    score = compose(name)
    style = score.style
    allowed = {round(degree_pitch(style, d), 3) for d in range(0, 15)}
    melody = [n for n in score.notes if n.voice == style.lead]
    assert melody
    assert all(round(n.pitch, 3) in allowed for n in melody)
    assert sum(n.length for n in melody) == pytest.approx(BARS * BEATS_PER_BAR * 0.95)


@pytest.mark.parametrize("name", sorted(STYLES))
def test_each_tune_comes_home_to_its_root(name: str) -> None:
    score = compose(name)
    last = max((n for n in score.notes if n.voice == score.style.lead), key=lambda n: n.start)
    assert last.pitch == pytest.approx(degree_pitch(score.style, 5))


def test_a_rendered_loop_has_the_exact_length_and_stays_in_range() -> None:
    score = compose("battle")
    samples = render(score, RATE)
    seconds = score.beats * 60.0 / score.style.tempo
    assert len(samples) == round(seconds * RATE)
    assert samples.dtype == np.float32 and float(np.max(np.abs(samples))) <= 1.0
    assert float(np.std(samples)) > 0.05                       # not silence


def test_the_summit_plays_the_battle_music() -> None:
    assert track_for("night", boss_room=True) == "battle"
    assert track_for("cave", boss_room=False) == "cave"
    assert track_for("unknown", boss_room=False) == "outdoor"
    assert set(MODES) >= {s.mode for s in STYLES.values()}


def test_disabled_audio_takes_music_calls_silently() -> None:
    audio = Audio(False, 0.5, RATE)
    audio.music("outdoor")
    audio.toggle_music()
    audio.music(None)


def test_the_victory_music_opens_with_its_call_and_the_whole_band() -> None:
    score = compose("victory")
    horn = [n for n in score.notes if n.voice == "horn"]
    call = [degree_pitch(score.style, degree) for _, degree in score.style.opening]
    assert [n.pitch for n in horn[:len(call)]] == pytest.approx(call)
    assert call[0] < call[1] < call[2] < call[3]                # it climbs
    assert {"second", "strings", "bell", "drum", "gong", "bass"} <= {n.voice for n in score.notes}
    assert all(n.start + 1e-6 < score.beats for n in score.notes)
    assert score.style.root == compose("homecoming").style.root      # the first leads into the second


def test_the_endings_music_is_kept_out_of_the_rooms() -> None:
    assert not {"homecoming", "victory"} & {track_for(theme, False) for theme in ("outdoor", "cave", "temple", "night")}
