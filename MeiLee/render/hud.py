"""Painting the status bar, pages to read and words over the picture."""

from __future__ import annotations

import pygame

from ..animation import Pose
from ..items import Loot
from ..palette import DIM, HUD_BG, HUD_LINE, JADE, RED, TEXT, mix, shade
from ..scenery import draw_seal
from ..waterside import draw_jade
from ..world import Enemy, Game, Kind, Mode, Phase, act_top
from .kit import Kit, Painter

WARDEN_RED = (232, 96, 40)
WARDEN_OPEN = (255, 214, 96)           # his bar while he is out of breath


class HudPainter(Painter):
    """The bar over the room (score, room, jade, lives, strength), and words across the picture."""

    def __init__(self, kit: Kit, height: int) -> None:
        super().__init__(kit)
        self.top = height
        self._charm_small: pygame.Surface | None = None

    def draw(self, frame: pygame.Surface, game: Game) -> None:
        s, w = game.state, frame.get_width()
        frame.fill(HUD_BG, (0, 0, w, self.top))
        frame.fill(shade(HUD_LINE, 0.55), (0, self.top - self.u(1.5), w, self.u(0.5)))
        frame.fill(HUD_LINE, (0, self.top - self.u(1), w, max(1, self.d // 2)))
        self.text.draw(frame, "SCORE", self.u(4), self.u(3), DIM, self.px(0.5))
        self.text.draw(frame, f"{s.score:06d}", self.u(4), self.u(9), TEXT, self.px(0.75))
        self._jade(frame, game)
        self._room(frame, game)
        self._lives(frame, game)

    def _jade(self, frame: pygame.Surface, game: Game) -> None:
        """The jade in this room: hidden pieces found so far, or seals still to take."""
        big, x, y = self.px(0.75), self.u(80), self.u(8.5)
        if game.gems[game.room.key]:
            left, (found, total) = game.gems_left(), game.gem_count()
            draw_jade(frame, self.u(74), self.u(11), self.u(2.8), game.state.time if left else 0.0)
            self.text.draw(frame, f"{found}/{total}", x, y, JADE if left else DIM, big)
        if game.seals[game.room.key]:
            left = game.seals_left()
            draw_seal(frame, self.u(74), self.u(11), 0.0, max(1, self.d * 2 // 3))
            self.text.draw(frame, f"X {left}", x, y, JADE if left else DIM, big)

    def _room(self, frame: pygame.Surface, game: Game) -> None:
        """The room's name, and under it a hint or the Warden's strength."""
        s, w, big, small = game.state, frame.get_width(), self.px(0.75), self.px(0.5)
        name = game.room.name.upper()
        self.text.draw(frame, name, (w - self.text.width(name, big)) // 2, self.u(4), HUD_LINE, big, shadow=True)
        warden = next((e for e in s.enemies if e.kind is Kind.WARDEN and e.mode is not Mode.DEFEATED), None)
        if warden is not None:
            self._warden_bar(frame, game, warden)
        else:
            hint = self._river_hint(game) or f"ROOM {len(s.visited)} OF {len(game.rooms)} FOUND  -  M: MAP"
            self.text.draw(frame, hint, (w - self.text.width(hint, small)) // 2, self.u(13), DIM, small)

    def _lives(self, frame: pygame.Surface, game: Game) -> None:
        s, w, big = game.state, frame.get_width(), self.px(0.75)
        lives = f"X {s.lives}"
        left = w - self.u(4) - self.text.width(lives, big)
        self.text.draw(frame, lives, left, self.u(3.5), TEXT, big)
        self.icons.blit(frame, "mei", Pose("stand"), left - self.u(6), self.u(11))
        self._blows(frame, game, w - self.u(4), self.u(14))
        charm = self._charm_icon()
        for i in range(s.charms):
            frame.blit(charm, (left - self.u(12) - (i + 1) * (charm.get_width() + self.u(1.5)), self.u(3.5)))

    @staticmethod
    def _river_hint(game: Game) -> str:
        """What there is to do on the river, in a few words; nothing elsewhere."""
        s = game.state
        if not game.peaceful():
            return ""
        found, total = game.gem_count()
        if found == total:
            return "THE RIVER GATE IS OPEN"
        if game.gems_left():
            return "JADE IS HIDDEN HERE  -  FIRE: SEARCH"
        if game.gems[s.room]:
            return "NOTHING MORE IS HIDDEN HERE"
        return "HOLD LEFT TO POLE" if s.player.mode is Mode.PUNT else "JUMP INTO THE PUNT"

    def _warden_bar(self, frame: pygame.Surface, game: Game, warden: Enemy) -> None:
        """The Dragon Warden's strength under the room's name: fire red, dimmer where it is lost, notched where an
        act ends (what is lost beyond a notch never comes back), and gold while he is out of breath."""
        small, top, hp = self.px(0.5), game.cfg.enemies.warden_hp, warden.hp
        out_of_breath = warden.mode is Mode.DAZED
        colour = WARDEN_OPEN if out_of_breath else WARDEN_RED
        label = "DRAGON WARDEN"
        width, height, gap = self.u(80), self.u(3.5), self.u(3)
        x = (frame.get_width() - self.text.width(label, small) - gap - width) // 2
        self.text.draw(frame, "STRIKE NOW!" if out_of_breath else label, x, self.u(13), colour, small)
        x += self.text.width(label, small) + gap
        y = self.u(13.5)
        frame.fill(shade(DIM, 0.3), (x - 1, y - 1, width + 2, height + 2))
        frame.fill(shade(WARDEN_RED, 0.35), (x, y, width, height))
        frame.fill(colour, (x, y, round(width * max(0, hp) / top), height))
        frame.fill(mix(colour, TEXT, 0.5), (x, y, round(width * max(0, hp) / top), max(1, height // 4)))
        acts = len(game.cfg.enemies.warden_acts)
        for act in range(2, acts + 1):
            mark = act_top(game.cfg.enemies, act)
            frame.fill(TEXT, (x + round(width * mark / top) - self.d // 4, y - self.u(0.5), max(1, self.d // 2),
                              height + self.u(1)))

    def _blows(self, frame: pygame.Surface, game: Game, right: int, y: int) -> None:
        """Mei Lee's strength in this life: a bar that loses a notch with every blow, red when it runs low."""
        total, left = game.cfg.game.blows_per_life, game.hero.blows_left()
        width, height, gap = self.u(50), self.u(4), max(1, self.u(0.5))
        colour = JADE if left * 3 > total else RED
        for i in range(total):
            x0, x1 = right - width + width * i // total, right - width + width * (i + 1) // total
            frame.fill(colour if i < left else shade(DIM, 0.4), (x0, y, max(1, x1 - x0 - gap), height))

    def _charm_icon(self) -> pygame.Surface:
        if self._charm_small is None:
            art = self.props.treasure(Loot.CHARM)
            self._charm_small = pygame.transform.smoothscale(art, (self.u(3.4), self.u(5.4)))
        return self._charm_small

    def page(self, field: pygame.Surface, index: int) -> None:
        """The page being read, on its card over the dimmed room, and how to go on."""
        veil = pygame.Surface(field.get_size(), pygame.SRCALPHA)
        veil.fill((8, 8, 16, 120))
        field.blit(veil, (0, 0))
        pages = self.kit.pages()
        card = pages.card(index)
        w, h = field.get_size()
        y = max(self.u(6), (h - card.get_height()) // 2 - self.u(8))
        field.blit(card, ((w - card.get_width()) // 2, y))
        hint = f"PAGE {min(index + 1, len(pages))} OF {len(pages)}    FIRE: READ ON"
        self.text.centred(field, hint, y + card.get_height() + self.u(5), HUD_LINE, self.px(0.5))

    def question(self, frame: pygame.Surface, question: str, warning: str) -> None:
        """A yes or no question on a plate over the dimmed picture, with what a yes would cost."""
        veil = pygame.Surface(frame.get_size(), pygame.SRCALPHA)
        veil.fill((8, 8, 16, 150))
        frame.blit(veil, (0, 0))
        plate = pygame.Rect(0, 0, self.u(196), self.u(62))
        plate.center = frame.get_rect().center
        pygame.draw.rect(frame, HUD_BG, plate, border_radius=self.u(3))
        pygame.draw.rect(frame, HUD_LINE, plate, max(1, self.u(0.75)), border_radius=self.u(3))
        self.text.centred(frame, question, plate.y + self.u(10), HUD_LINE, self.px(1.5))
        self.text.centred(frame, warning, plate.y + self.u(27), TEXT, self.px(0.75))
        self.text.centred(frame, "Y: YES      N: NO", plate.bottom - self.u(18), JADE, self.px(1))

    def fallen(self, frame: pygame.Surface, game: Game) -> None:
        """What a last blow has cost."""
        lives = game.state.lives
        if game.state.phase is Phase.GAME_OVER:
            self.text.centred(frame, "GAME OVER", self.u(92), RED, self.px(3))
        elif game.hero.dying() and lives:
            left = "1 LIFE LEFT" if lives == 1 else f"{lives} LIVES LEFT"
            self.text.centred(frame, "MEI LEE HAS FALLEN", self.u(84), RED, self.px(2))
            self.text.centred(frame, f"{left}  -  BACK TO WHERE SHE BEGAN", self.u(104), TEXT, self.px(0.75))
