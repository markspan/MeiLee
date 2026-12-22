"""Stage the README's pictures from the real game and save them to docs/images.

    python tools/readme_shots.py

Each scene starts a game in a room, places Mei Lee and her foes, plays a few
moments and saves the frame. The cast banner and the portraits draw the
figures large, on the game's own backdrops and tiles. Runs without a window.
"""

from __future__ import annotations

import os
import random
import shutil
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import pygame  # noqa: E402

from MeiLee.config import load_config  # noqa: E402
from MeiLee.figures import CHARACTERS, WARDEN_MATERIALS, fireball, together  # noqa: E402
from MeiLee.level import load_rooms, rooms_file  # noqa: E402
from MeiLee.raster import Canvas  # noqa: E402
from MeiLee.render import Renderer  # noqa: E402
from MeiLee.scenery import TileArt, backdrop, draw_cap  # noqa: E402
from MeiLee.script import Script  # noqa: E402
from MeiLee.world import Controls, Game, Kind, Mode  # noqa: E402

OUT = ROOT / "docs" / "images"
STEP = 1 / 50
QUICK_FOES = ("enemies.crow_entry=0", "enemies.golem_statues=false", "enemies.archer_entry=0")
ART = 10                     # pixels per world unit in the banner and portraits (the game draws at 4)


def game(room: str, col: int, row: int, *overrides: str) -> Game:
    return Game(load_config(overrides=list(overrides)), ROOMS, start=(room, col, row))


def run(g: Game, controls: Controls, ticks: int) -> None:
    for _ in range(ticks):
        g.update(controls, STEP)


def hold_off(g: Game) -> None:
    """Foes wait (wound up or standing) instead of striking while the scene is set."""
    for enemy in g.state.enemies:
        enemy.cooldown = 99.0


def save(name: str, frame: pygame.Surface) -> None:
    pygame.image.save(frame, str(OUT / f"{name}.png"))
    print("saved", name)


def shot(name: str, g: Game, show_map: bool = False) -> None:
    frame = pygame.Surface(RENDERER.size)
    RENDERER.draw_game(frame, g, show_map=show_map)
    save(name, frame)


def title() -> None:
    frame = pygame.Surface(RENDERER.size)
    RENDERER.draw_title(frame, 9.5, 0)
    save("title", frame)


def mountain_gate() -> None:
    """A flying kick at a Crow winding up its staff."""
    g = game("gate", 3, 20, *QUICK_FOES)
    run(g, Controls(), 1)
    crow = g.state.enemies[0]
    crow.body.x, crow.body.facing = 140.0, -1
    crow.mode, crow.timer, crow.cooldown = Mode.WINDUP, 9.0, 99.0
    g.state.player.body.x = 88.0
    run(g, Controls(right=True), 5)
    run(g, Controls(right=True, fire=True), 1)
    run(g, Controls(right=True), 6)
    shot("mountain_gate", g)


def terraces() -> None:
    """Leaping up the rice terraces while a Golem stomps below."""
    g = game("terraces", 11, 18, *QUICK_FOES)
    run(g, Controls(), 2)
    hold_off(g)
    run(g, Controls(right=True), 4)
    run(g, Controls(right=True, up=True), 1)
    run(g, Controls(right=True), 9)
    shot("terraces", g)


def forge() -> None:
    """Fire vents in the Mountain Forge, a Golem on the ledge, a Crow closing in."""
    g = game("forge", 3, 15, "enemies.crow_entry=0.1", "enemies.golem_statues=false")
    for _ in range(400):
        run(g, Controls(), 1)
        hold_off(g)
        if g.state.room_time > 1 and any(g.hazards.vent_burning(vent) for vent in g.vents["forge"]):
            break
    run(g, Controls(fire=True), 4)
    shot("forge", g)


def archive() -> None:
    """Climbing between the shelves of the Sealed Archive."""
    g = game("archive", 22, 14, "enemies.crow_entry=0")
    run(g, Controls(up=True), 1)
    for _ in range(28):
        hold_off(g)
        run(g, Controls(up=True), 1)
    shot("archive", g)


def steps() -> None:
    """Snow on the Thousand Steps, high above the monastery."""
    g = game("steps", 15, 7, *QUICK_FOES)
    run(g, Controls(), 2)
    hold_off(g)
    run(g, Controls(right=True, up=True), 1)
    run(g, Controls(right=True), 11)
    shot("steps", g)


def summit() -> None:
    """The Dragon Warden's fire flies high; Mei Lee ducks under it."""
    g = game("summit", 15, 15, "enemies.warden_rest=0.6")
    for _ in range(600):
        run(g, Controls(down=True), 1)
        warden = next((e for e in g.state.enemies if e.kind is Kind.WARDEN), None)
        disc = next((d for d in g.state.discs if d.high), None)
        if warden and disc and disc.x - g.state.player.body.x < 40:
            break
    shot("summit", g)


def storehouse() -> None:
    """A flying kick sends two barrels rolling through the Rice Storehouse."""
    g = game("storehouse", 13, 15, *QUICK_FOES, "items.coin_chance=1")
    run(g, Controls(), 2)
    hold_off(g)
    run(g, Controls(left=True), 6)
    run(g, Controls(left=True, fire=True), 1)
    run(g, Controls(left=True), 9)
    shot("storehouse", g)


def golem() -> None:
    """A Golem heaves a barrel overhead to roll at Mei Lee in the Monks' Dormitory."""
    g = game("dormitory", 14, 15, "enemies.golem_statues=false", "enemies.crow_entry=99")
    for _ in range(600):
        run(g, Controls(), 1)
        big = next((e for e in g.state.enemies if e.kind is Kind.GOLEM), None)
        if big is not None and big.mode is Mode.WINDUP and big.action == "barrel" and big.anim > 0.4:
            break
    shot("golem", g)


def page() -> None:
    """Reading the ferryman's page in his bothy."""
    g = game("bothy", 36, 17)
    run(g, Controls(left=True), 25)
    shot("page", g)


def pole(g: Game, x: float) -> None:
    """Take Mei Lee to her punt and pole until it is at ``x``."""
    s = g.state
    s.player.body.x, s.player.body.y = s.punt.x, 18.0 * 8
    for _ in range(1000):
        run(g, Controls(left=s.player.mode is Mode.PUNT), 1)
        if s.punt.x <= x:
            break


def bothy() -> None:
    """The punt leaves the grey village."""
    g = game("bothy", 34, 17)
    pole(g, 120)
    shot("bothy", g)


def jade() -> None:
    """A find by the heron steps, held up in triumph."""
    g = game("heron", *next(iter(sorted(game("heron", 20, 5).gems["heron"], reverse=True))))
    run(g, Controls(), 5)
    run(g, Controls(fire=True), 75)
    shot("jade", g)


def meadows() -> None:
    """Poling through the meadows."""
    g = game("kingcups", 34, 16)
    pole(g, 150)
    shot("meadows", g)


def drum() -> None:
    """High over the drum in the Bell Tower."""
    g = game("belltower", 11, 13, *QUICK_FOES)
    run(g, Controls(), 24)
    shot("drum", g)


def world_map() -> None:
    """The map partway up the mountain."""
    g = game("courtyard", 4, 15)
    river = [key for key in ROOMS if g.gems[key] or key == "bothy"]
    for key in river:
        g.state.searched[key] |= g.gems[key]
    g.state.visited |= set(river)
    found = ("gate", "grove", "terraces", "ferry", "falls", "bridge", "quarry", "hermit", "caves", "courtyard",
             "kitchen", "grotto", "spring", "tunnels", "storehouse", "shrine", "garden", "belltower", "library")
    g.state.visited |= set(found)
    for key in found[:12]:
        g.state.collected[key] |= set(g.seals[key])
    g.state.open_groups |= set("OABCGIDE")
    run(g, Controls(), 1)
    shot("map", g, show_map=True)


def stage(theme: str, width: int, height: int, seed: int) -> tuple[pygame.Surface, int]:
    """A backdrop with a strip of capped floor tiles; returns it and the floor's top row."""
    surface = backdrop(theme, width, height, seed, ART)
    art = TileArt(theme, ART)
    floor = height - round(1.5 * art.t)
    rng = random.Random(seed)
    for x in range(0, width, art.t):
        for y in range(floor, height, art.t):
            surface.blit(art.stone(rng.randrange(TileArt.VARIANTS)), (x, y))
        draw_cap(surface, art.p, x, floor, art.t, ART, rng)
    return surface, floor


def place(surface: pygame.Surface, style: str, move: str, frame: int, x: float, ground: int,
          facing: int = 1, lift: float = 0.0, centre: bool = False) -> None:
    """Draw a figure large with its feet at (x, ground), raised ``lift`` units, and a soft shadow below.

    With ``centre`` the figure's whole outline, not its feet, is centred on ``x``.
    """
    sprite, (ax, ay) = CHARACTERS[style].render(move, frame, ART)
    if style == "warden":                                      # his long body dances behind him
        sprite, (ax, ay) = together(CHARACTERS["warden_body"].render("stand", BODY_FRAME, ART), (sprite, (ax, ay)))
    if facing < 0:
        sprite, ax = pygame.transform.flip(sprite, True, False), sprite.get_width() - ax
    left = x - sprite.get_width() / 2 if centre else x - ax
    feet = left + ax
    spread = sprite.get_width() * 0.55 / (1 + lift / 12)
    shadow = pygame.Surface((round(spread), 3 * ART), pygame.SRCALPHA)
    for k in range(4):
        pygame.draw.ellipse(shadow, (0, 0, 0, 30), shadow.get_rect().inflate(-k * spread / 5, -k * ART * 0.6))
    surface.blit(shadow, (round(feet - spread / 2), ground - 2 * ART))
    surface.blit(sprite, (round(left), round(ground - lift * ART - ay)))


BODY_FRAME = 15                # of the dragon's dance: the tail sweeps low and wide


def dragon_fire(surface: pygame.Surface, x: float, y: float) -> None:
    """A ball of the Dragon Warden's fire flying left, centred on (x, y), with sparks behind it."""
    for k, alpha in enumerate((80, 50, 30)):
        streak = pygame.Surface((12 * ART, max(1, ART // 2)), pygame.SRCALPHA)
        streak.fill((255, 170, 70, alpha))
        surface.blit(streak, (round(x + 2 * ART + k * 3 * ART), round(y + (k - 1) * 2.0 * ART)))
    canvas = Canvas(16, 12, (9, 6), WARDEN_MATERIALS, ART)
    fireball(canvas, (0.0, 0.0), 0.6, 0)
    surface.blit(pygame.transform.flip(canvas.to_surface(), True, False), (round(x - 7 * ART), round(y - 6 * ART)))


def title_lettering(surface: pygame.Surface, text: str, y: int, fill: float = 0.86) -> None:
    """A line in the title scroll's hand, as wide as ``fill`` of the picture, in pale ink with a shadow."""
    size = 10 * ART * fill * surface.get_width() / Script(10 * ART, (0, 0, 0)).width(text)
    shadow = Script(size, (34, 18, 30), seed=5).render(text)
    ink = Script(size, (255, 236, 196), seed=5).render(text)
    x = (surface.get_width() - ink.get_width()) // 2
    surface.blit(shadow, (x + ART // 2, y + ART // 2))
    surface.blit(ink, (x, y))


def cast() -> None:
    """Mei Lee and her foes at dusk under the game's title."""
    surface, ground = stage("dusk", 2560, 860, seed=7)          # wide enough for the Warden's whole tail
    title_lettering(surface, "The Adventures of Mei Lee", 3 * ART)
    place(surface, "mei", "kick", 1, 260, ground, lift=7)
    place(surface, "crow", "windup", 0, 560, ground, facing=-1)
    place(surface, "archer", "shoot", 0, 820, ground, facing=-1)
    place(surface, "golem", "windup", 0, 1130, ground, facing=-1)
    place(surface, "warden", "throw", 1, 1470, ground, facing=-1)
    dragon_fire(surface, 1230, ground - 38 * ART)
    save("cast", surface)


PORTRAIT = (540, 700)          # a portrait's size in pixels; a wide one is two and a half times as wide


def portrait(name: str, theme: str, seed: int, style: str, move: str, frame: int, facing: int = 1,
             wide: bool = False) -> None:
    """One figure, large and centred, on a backdrop of its own (``wide`` for the Warden's long body)."""
    width, height = PORTRAIT
    surface, ground = stage(theme, width * 5 // 2 if wide else width, height, seed)
    place(surface, style, move, frame, surface.get_width() / 2, ground, facing, centre=True)
    save(name, surface)


def portraits() -> None:
    portrait("portrait_mei", "outdoor", 3, "mei", "stand", 0)
    portrait("portrait_crow", "dusk", 11, "crow", "windup", 0, -1)
    portrait("portrait_golem", "cave", 8, "golem", "windup", 0, -1)
    portrait("portrait_archer", "dusk", 5, "archer", "shoot", 0, -1)
    portrait("portrait_chariot", "outdoor", 9, "chariot", "run", 2, -1)
    portrait("portrait_warden", "night", 2, "warden", "throw", 1, -1, wide=True)


def editor() -> None:
    from MeiLee.editor import Editor
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "rooms.txt"
        shutil.copy(rooms_file(), path)
        ed = Editor(load_config(), path, start="courtyard", detail=3)
        ed.choose("g")
        ed.ui.mouse = (520, 300)
        ed.draw()
        save("editor", ed.screen.copy())
        ed.ui.mouse = (-1, -1)
        ed.toggle_look()
        ed.draw()
        while ed.stills.work():
            pass
        ed.draw()
        save("editor_look", ed.screen.copy())


if __name__ == "__main__":
    pygame.init()
    pygame.display.set_mode((1, 1))
    OUT.mkdir(parents=True, exist_ok=True)
    ROOMS = load_rooms()
    RENDERER = Renderer(4)
    scenes = {f.__name__: f for f in (cast, portraits, title, mountain_gate, terraces, forge, archive, steps,
                                      summit, storehouse, golem, page, world_map, bothy, jade, meadows, drum, editor)}
    for name in sys.argv[1:] or scenes:
        scenes[name]()
