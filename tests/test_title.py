"""The title scroll: the backstory, the handwritten script and the scroll itself."""

from __future__ import annotations

import pygame

from MeiLee.script import GLYPHS, Script, wrap_to_width
from MeiLee.scroll import Scroll, layout_story, load_story

pygame.init()


def test_the_story_has_a_heading_paragraphs_and_red_lines() -> None:
    paragraphs = load_story()
    kinds = [kind for kind, _ in paragraphs]
    assert kinds[0] == "heading" and "Mei Lee" in paragraphs[0][1]
    assert kinds.count("text") >= 4 and kinds[-1] == "red"


def test_every_character_of_the_story_has_a_glyph() -> None:
    text = " ".join(t for _, t in load_story())
    missing = {c for c in text if c != " " and c not in GLYPHS}
    assert not missing


def test_script_draws_ink_and_measures_text() -> None:
    hand = Script(28, (40, 30, 20), seed=3)
    line = hand.render("Free the summit.")
    assert line.get_height() == hand.line_height
    assert line.get_bounding_rect().w > hand.width("Free") * 2
    assert hand.width("Free the summit") > hand.width("Free the")


def test_wrapped_lines_fit() -> None:
    hand = Script(28, (40, 30, 20))
    text = " ".join(t for k, t in load_story() if k == "text")
    for line in wrap_to_width(text, 400, hand):
        assert hand.width(line) <= 400 or " " not in line


def test_story_layout_keeps_headings_and_red_lines_alone() -> None:
    lines = layout_story([("heading", "Title"), ("text", "one two three four"), ("red", "Go.")],
                         lambda text: text.split(" ", 1))
    assert [(ln.kind, ln.text) for ln in lines] == [("heading", "Title"), ("gap", ""), ("text", "one"),
                                                   ("text", "two three four"), ("gap", ""), ("red", "Go.")]


def test_the_scroll_unrolls_then_shows_the_story() -> None:
    scroll = Scroll(2)
    frame = pygame.Surface((640, 400))
    frame.fill((0, 0, 0))
    scroll.draw(frame, 320, 60, 0.1)
    early = pygame.transform.average_color(frame)
    frame.fill((0, 0, 0))
    scroll.draw(frame, 320, 60, 12.0)
    late = pygame.transform.average_color(frame)
    assert sum(late[:3]) > sum(early[:3])          # more of the scroll shows once it has unrolled
