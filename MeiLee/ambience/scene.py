"""A picture with its moving parts, and which parts a room has."""

from __future__ import annotations

from dataclasses import dataclass, field

import pygame

from ..config import BackdropConfig
from ..interiors import Interior
from ..level import COLUMNS, ROWS, TILE, Room
from ..palette import PALETTES, Palette, mix, shade
from ..scenery import Layers, backdrop_layers, paint_tiles, room_seed
from ..vistas import Vista
from .part import Part, boxes, scaled
from .sky import Birds, Clouds, ShootingStars, Smoke, Twinkles
from .small import Butterflies, Glimmer, Motes
from .water import Cascade, Ripples, Sparks, Steam
from .weather import FogBanks, Rain, Snowfall


def _inside(scene: Scene, inside: Interior, p: Palette, d: int, cfg: BackdropConfig, seed: int) -> None:
    """Set an interior's lights, vapour, sparks and water moving."""
    for spots, colour, flicker in ((inside.glows, scaled(inside.glow, 0.26), False),
                                   (inside.lamps, (104, 62, 24), True)):
        if spots:
            rects = [pygame.Rect(round((x - r) * d), round((y - r) * d), max(2, round(2 * r * d)),
                                 max(2, round(2 * r * d)))
                     for x, y, r in spots]
            scene.behind.append(Glimmer(rects, colour, flicker, seed))
    if inside.water:
        scene.behind.append(Ripples(boxes(inside.water, d), d, scaled(p.light, 0.4), seed, cfg.glints * 2.5))
    if inside.falls:
        scene.behind.append(Cascade(boxes(inside.falls, d), d, mix(p.light, (255, 255, 255), 0.6),
                                    cfg.waterfall_speed * d, seed))
    if inside.molten:
        scene.behind.append(Cascade(boxes(inside.molten, d), d, (255, 244, 190), cfg.waterfall_speed * 0.8 * d, seed))
    if inside.sparks and cfg.sparks > 0:
        scene.before.append(Sparks(inside.sparks, d, cfg.sparks, seed))
    if inside.steam:
        scene.before.append(Steam(inside.steam, d, mix(p.light, (226, 226, 230), 0.8), cfg.steam_rise, seed))


def _alive(scene: Scene, vista: Vista, p: Palette, size: tuple[int, int], d: int, cfg: BackdropConfig,
           seed: int) -> None:
    """Set a vista's smoke, lamps, people and butterflies moving."""
    if vista.smoke:
        scene.before.append(Steam(vista.smoke, d, mix(p.bottom, p.top, 0.3), cfg.steam_rise, seed))
    if vista.lamps:
        rects = [pygame.Rect(round((x - r) * d), round((y - r) * d), round(2 * r * d), round(2 * r * d))
                 for x, y, r in vista.lamps]
        scene.before.append(Glimmer(rects, (112, 66, 26), True, seed))
    scene.before.extend(vista.folk)
    if vista.butterflies:
        scene.before.append(Butterflies(size, d, vista.butterflies, seed))


@dataclass
class Scene:
    """A backdrop's layers, the tiles in front, and what moves between them."""

    layers: Layers
    tiles: pygame.Surface | None = None
    behind: list[Part] = field(default_factory=list)          # between the sky and the land
    before: list[Part] = field(default_factory=list)          # between the land and the tiles
    _still: pygame.Surface | None = None

    def draw(self, target: pygame.Surface, t: float) -> None:
        """The scene as it is ``t`` seconds in."""
        target.blit(self.layers.sky, (0, 0))
        for part in self.behind:
            part.draw(target, t)
        if self.layers.land is not None:
            target.blit(self.layers.land, (0, 0))
        for part in self.before:
            part.draw(target, t)
        if self.tiles is not None:
            target.blit(self.tiles, (0, 0))

    def still(self) -> pygame.Surface:
        """The scene without anything moving (kept once made)."""
        if self._still is None:
            self._still = self.layers.still()
            if self.tiles is not None:
                self._still.blit(self.tiles, (0, 0))
        return self._still


def backdrop_scene(theme: str, size: tuple[int, int], seed: int, d: int, cfg: BackdropConfig,
                   backdrop: str = "mountains") -> Scene:
    """A backdrop for a theme with its moving parts (no tiles)."""
    layers = backdrop_layers(theme, *size, seed, d, cfg.volcano_chance, backdrop)
    scene = Scene(layers)
    p = PALETTES[theme]
    wind = 1.0 if seed % 2 else -1.0
    if layers.clouds:
        scene.behind.append(Clouds(layers.clouds, size[0], cfg.cloud_speed * d * wind))
    if layers.crater is not None:
        scene.behind.append(Smoke(layers.crater, d, cfg, wind, p, seed))
    if p.stars:
        scene.behind.append(Twinkles(size, d, p, seed))
        scene.behind.append(ShootingStars(size, d, p, seed, cfg.shooting_star_every))
    if layers.vista is not None:
        if layers.vista.falls:
            scene.before.append(Cascade(layers.vista.falls, d, mix(p.light, (255, 255, 255), 0.6),
                                        cfg.waterfall_speed * d, seed))
        if layers.vista.water:
            scene.before.append(Ripples(layers.vista.water, d, scaled(p.light, 0.3), seed, cfg.glints))
        _alive(scene, layers.vista, p, size, d, cfg, seed)
    if p.kind == "sky" and not p.rain:
        silhouette = mix(p.near, (0, 0, 0), 0.75 if p.stars else 0.5)
        scene.before.append(Birds(size, d, cfg, silhouette, seed, bats=p.stars))
    if p.snowfall:
        scene.before.append(Snowfall(size, d, cfg, wind, seed))
    if p.rain:
        scene.before.append(FogBanks(size, d, mix(p.bottom, p.light, 0.5), cfg.fog_speed, seed))
        scene.before.append(Rain(size, d, cfg.raindrops, mix(p.bottom, p.light, 0.4), cfg.rain_speed, wind, seed))
    if layers.interior is not None:
        _inside(scene, layers.interior, p, d, cfg, seed)
    if p.kind == "cave":
        lights = [pygame.Rect(round(x - 9 * d), round(y - 9 * d), 18 * d, 18 * d) for x, y in layers.crystals]
        scene.behind.append(Glimmer(lights, scaled(p.light, 0.3), False, seed))
        scene.before.append(Motes(size, d, cfg.motes, scaled(p.light, 0.6), 3.0, seed))
    elif p.kind == "hall":
        lights = [r.inflate(8 * d, 8 * d) for r in layers.windows]
        scene.behind.append(Glimmer(lights, scaled(p.light, 0.16), True, seed))
        scene.before.append(Motes(size, d, cfg.motes, scaled(shade(p.light, 0.9), 0.5), 0.4, seed))
    return scene


def room_scene(room: Room, d: int, cfg: BackdropConfig) -> Scene:
    """A room's backdrop, its moving parts and its tiles."""
    t = TILE * d
    scene = backdrop_scene(room.theme, (COLUMNS * t, ROWS * t), room_seed(room), d, cfg,
                           backdrop=room.look("backdrop"))
    scene.tiles = paint_tiles(room, d)
    return scene
