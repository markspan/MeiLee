"""Every tunable value, typed and documented.

The configuration is a tree of frozen dataclasses (:class:`Config` is the
root). Each field is declared with :func:`param`, which records what the value
does and its unit. Values are layered: defaults, then a TOML file, then
``section.key=value`` overrides::

    cfg = load_config(Path("my.toml"), overrides=["player.run_speed=90"])
"""

from __future__ import annotations

import dataclasses
import tomllib
import typing
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


def param(default: Any, doc: str, unit: str = "") -> Any:
    """Declare a field with its documentation (see the module docstring)."""
    if isinstance(default, (list, dict)):
        raise TypeError("use tuples for sequence defaults")
    return field(default=default, metadata={"doc": doc, "unit": unit})


def section(cls: type) -> Any:
    return field(default_factory=cls, metadata={"doc": (cls.__doc__ or "").splitlines()[0]})


class ConfigError(ValueError):
    """Unknown key, wrong type or impossible value; the message names the setting."""


@dataclass(frozen=True, slots=True)
class TimingConfig:
    """Update rates."""

    logic_hz: int = param(50, "Game logic updates per second.", "Hz")
    game_speed: float = param(1.0, "Multiplies the speed of everything.", "x")
    max_frame_time: float = param(0.25, "Longer stalls are skipped, not caught up.", "s")


@dataclass(frozen=True, slots=True)
class ScreenConfig:
    """Picture and window."""

    detail: int = param(4, "Pixels per world unit: the picture is 320 x 200 units (4 gives 1280 x 800).", "px")
    scale: float = param(0.0, "Window size relative to the picture; 0 fits the window to the screen.", "x")
    border: int = param(4, "Border around the picture.", "units")
    window_title: str = param("The Adventures of Mei Lee", "Window title.")
    playfield_top: int = param(24, "Pixel row where the room starts, below the status line.", "px")


@dataclass(frozen=True, slots=True)
class BackdropConfig:
    """Life in the backdrops: clouds, birds, smoke, snow, stars and motes."""

    animate: bool = param(True, "Let clouds drift, birds fly, smoke rise and snow fall behind the rooms.")
    cloud_speed: float = param(2.5, "Drift of the nearest clouds; farther ones are slower.", "px/s")
    bird_every: float = param(12.0, "Time between flocks of birds (bats at night); 0 for none.", "s")
    bird_speed: float = param(24.0, "Flying speed of the birds.", "px/s")
    flap_rate: float = param(3.0, "Wing beats per second.", "Hz")
    volcano_chance: float = param(0.3, "Share of open-air rooms with a smoking volcano on the horizon.", "0-1")
    smoke_rise: float = param(5.0, "How fast volcano smoke rises.", "px/s")
    smoke_life: float = param(10.0, "How long a puff of smoke lasts.", "s")
    snow_speed: float = param(14.0, "Falling speed of snowflakes.", "px/s")
    rain_speed: float = param(150.0, "Falling speed of the drizzle on the misty river.", "px/s")
    raindrops: int = param(150, "Drops of drizzle in the air at once.", "drops")
    fog_speed: float = param(3.0, "Drifting speed of the banks of mist on the river.", "px/s")
    shooting_star_every: float = param(12.0, "Time between shooting stars on clear nights; 0 for none.", "s")
    motes: int = param(36, "Glowing specks drifting in each cave or temple hall.", "motes")
    steam_rise: float = param(9.0, "How fast steam and incense smoke rise in caves and halls.", "px/s")
    sparks: int = param(26, "Sparks in the air over each fire or stream of molten metal.", "sparks")
    waterfall_speed: float = param(60.0, "How fast streaks run down a waterfall backdrop.", "px/s")
    glints: float = param(0.003, "Glints on a backdrop's lakes, rivers and paddies, per square unit of water.",
                          "1/unit^2")


@dataclass(frozen=True, slots=True)
class GameConfig:
    """The run as a whole."""

    start_room: str = param("", "Room to start in (empty: the room holding the start marker).")
    lives: int = param(10, "Lives at the start; after the last one the game is over.", "lives")
    blows_per_life: int = param(30, "Blows that cost Mei Lee a life and send her back to where she started.", "blows")
    extra_life_every: int = param(5000, "Points between extra lives.", "points")
    game_over_time: float = param(3.0, "How long GAME OVER shows before the title returns.", "s")
    victory_delay: float = param(2.0, "Pause between the Dragon Warden's defeat and the ending.", "s")


@dataclass(frozen=True, slots=True)
class PlayerConfig:
    """Mei Lee's movement."""

    width: int = param(10, "Collision box width.", "px")
    climb_width: int = param(6, "Collision box width on a ladder (slim enough for one-tile shafts).", "px")
    height: int = param(30, "Collision box height when standing.", "px")
    duck_height: int = param(18, "Collision box height when ducking.", "px")
    run_speed: float = param(84.0, "Running speed.", "px/s")
    air_speed: float = param(84.0, "Horizontal speed when steering in the air.", "px/s")
    jump_speed: float = param(190.0, "Upward speed at take-off.", "px/s")
    gravity: float = param(720.0, "Downward acceleration.", "px/s^2")
    max_fall: float = param(300.0, "Terminal falling speed.", "px/s")
    climb_speed: float = param(48.0, "Climbing speed on ladders and vines.", "px/s")
    hurt_fall: float = param(96.0, "Falls longer than this count as a blow.", "px")
    step_off_snap: float = param(3.0, "How close to a floor level Mei Lee can step off a ladder.", "px")


@dataclass(frozen=True, slots=True)
class CombatConfig:
    """Punches, flying kicks and being hit."""

    punch_time: float = param(0.25, "Length of a punch (Mei Lee cannot move meanwhile).", "s")
    punch_reach: int = param(14, "Reach of a punch beyond the body.", "px")
    punch_damage: int = param(1, "Damage of a punch.", "hits")
    kick_speed: float = param(150.0, "Forward speed of a flying kick.", "px/s")
    kick_lift: float = param(110.0, "Upward speed at the start of a flying kick.", "px/s")
    kick_reach: int = param(16, "Reach of a kick beyond the body.", "px")
    kick_damage: int = param(2, "Damage of a kick.", "hits")
    kick_recover: float = param(0.15, "Pause after landing from a kick.", "s")
    down_time: float = param(1.2, "Time Mei Lee lies down after a hit.", "s")
    invulnerable_time: float = param(1.6, "Grace time after getting up.", "s")
    knockback: float = param(60.0, "Sideways speed of a knock-down.", "px/s")


@dataclass(frozen=True, slots=True)
class EnemyConfig:
    """Crows, Golems, terracotta archers and the Dragon Warden."""

    crow_speed: float = param(66.0, "Crow running speed.", "px/s")
    crow_climb: float = param(40.0, "Crow climbing speed.", "px/s")
    crow_hp: int = param(2, "Damage that knocks a Crow down.", "hits")
    crow_entry: float = param(3.0, "Time after entering a room before a Crow appears.", "s")
    crow_windup: float = param(0.3, "Crow's staff wind-up before the strike lands.", "s")
    crow_reach: int = param(18, "Reach of the Crow's staff beyond its body.", "px")
    crow_cooldown: float = param(1.1, "Time between a Crow's strikes.", "s")
    golem_speed: float = param(40.0, "Golem walking speed.", "px/s")
    golem_hp: int = param(6, "Damage that knocks a Golem down.", "hits")
    golem_statues: bool = param(True, "Golems wait as stone statues until Mei Lee passes (else awake at once).")
    golem_wake_range: int = param(40, "A Golem statue wakes when Mei Lee comes this close sideways.", "px")
    golem_wake_height: int = param(48, "...and no further above or below it than this.", "px")
    golem_wake_time: float = param(0.9, "Time a waking Golem takes to shake off the stone.", "s")
    golem_windup: float = param(0.45, "Golem's wind-up before its punch lands.", "s")
    golem_reach: int = param(22, "Reach of a Golem's punch beyond its body.", "px")
    golem_cooldown: float = param(1.5, "Time between a Golem's punches.", "s")
    golem_jump: float = param(270.0, "Upward speed of a Golem's leap.", "px/s")
    golem_leap_speed: float = param(90.0, "Fastest sideways speed of a Golem's leap.", "px/s")
    golem_leap_every: float = param(2.5, "Time between a Golem's leaps.", "s")
    golem_crouch: float = param(0.4, "Time a Golem crouches before it leaps.", "s")
    quake_reach: int = param(48, "A Golem landing near Mei Lee on the same floor throws her off her feet.", "px")
    quake_stun: float = param(0.6, "How long a Golem's landing keeps Mei Lee down (it is no blow).", "s")
    golem_barrel_every: float = param(4.0, "Time between barrels a Golem rolls at Mei Lee; 0 for none.", "s")
    golem_heave: float = param(0.6, "Time a Golem holds a barrel overhead before it rolls it.", "s")
    golem_barrel_speed: float = param(95.0, "Rolling speed of a Golem's barrel.", "px/s")
    down_time: float = param(3.0, "Time a knocked-down Crow or Golem stays down.", "s")
    boss_falls: int = param(4, "In the Warden's rooms (the summit) a foe knocked down this many times stays "
                               "down for good; 0 for never.", "falls")
    stagger_time: float = param(0.25, "Time an enemy reels after a hit that does not floor it.", "s")
    warden_hp: int = param(66, "Damage that defeats the Dragon Warden, shared out evenly over his acts.", "hits")
    warden_acts: tuple[str, ...] = param(
        ("hlh llh", "p hlhl p lhhl", "r pp hlhlh pp"),
        "The acts of the Dragon Warden's fight: the figures he dances in each, in turn. A figure is a word of "
        "h (fireball high), l (fireball low), p (pounce) and r (rain of fire); after it he is out of breath.")
    warden_mend: float = param(0.4, "Strength the Dragon Warden gets back with time (not while reeling or out of "
                                    "breath), up to what he had when the act began.", "hits/s")
    warden_rest: float = param(1.5, "Time the Dragon Warden stalks Mei Lee between two figures of his dance.", "s")
    warden_haste: float = param(0.88, "Every act of the Dragon Warden's goes this much quicker than the one before: "
                                      "his wind-ups and rests last this part as long.", "0-1")
    warden_open: float = param(1.7, "Time the Dragon Warden is out of breath after a figure, or dazed by his own "
                                    "fire: the time to strike.", "s")
    warden_open_damage: int = param(3, "Mei Lee's blows count this many times while the Dragon Warden is out of "
                                       "breath.", "times")
    warden_roar: float = param(1.3, "Time the Dragon Warden roars when an act is lost; blows glance off.", "s")
    warden_charms: bool = param(True, "A paper charm flutters down when the Dragon Warden has lost an act.")
    warden_turn: float = param(0.6, "Time the Dragon Warden takes to turn his long body round; he can do nothing "
                                    "else meanwhile.", "s")
    warden_might: int = param(3, "Blows that one hit by the Dragon Warden (claws, hind legs or fire) counts as.",
                              "blows")
    warden_speed: float = param(62.0, "Dragon Warden walking speed.", "px/s")
    warden_keep_away: int = param(48, "Distance the Dragon Warden likes to keep while breathing fire.", "px")
    warden_breath: float = param(0.55, "Time the Dragon Warden draws breath before he breathes fire.", "s")
    warden_beat: float = param(0.3, "Time between two fireballs of one figure, beyond the time a throw takes.", "s")
    warden_singe: int = param(3, "Damage a fireball does to a foe when Mei Lee punches it back.", "hits")
    warden_return: float = param(1.6, "A fireball punched back flies this many times as fast.", "times")
    warden_crouch: float = param(0.5, "Time the Dragon Warden crouches before he pounces.", "s")
    warden_pounce_jump: float = param(290.0, "Upward speed of the Dragon Warden's pounce.", "px/s")
    warden_pounce_speed: float = param(170.0, "Fastest sideways speed of the Dragon Warden's pounce.", "px/s")
    wave_speed: float = param(105.0, "Speed of the flames that run along the floor from where the Dragon Warden "
                                     "lands: jump them.", "px/s")
    warden_rain: int = param(5, "Fireballs in a rain of fire; the first falls where Mei Lee stands.", "fireballs")
    rain_speed: float = param(115.0, "Speed at which a rain of fire falls.", "px/s")
    warden_windup: float = param(0.35, "Dragon Warden's wind-up before a claw blow lands.", "s")
    warden_reach: int = param(22, "Reach of the Dragon Warden's claws beyond its body.", "px")
    warden_hind_reach: int = param(52, "How far behind him the Dragon Warden's hind legs kick when Mei Lee is there; "
                                       "0 for no kicking.", "px")
    warden_hind_windup: float = param(0.35, "Time the hind legs gather before they kick: get away or jump.", "s")
    warden_cooldown: float = param(0.75, "Time between the Dragon Warden's blows.", "s")
    warden_duck: float = param(0.5, "Time the Dragon Warden stays crouched when he sees a blow coming: Mei Lee's "
                                    "punches and kicks glance off meanwhile (barrels do not).", "s")
    warden_duck_every: float = param(2.0, "Least time from one crouch of the Dragon Warden to the next, so the "
                                          "blow after a denied one can land; 0 for no crouching.", "s")
    warden_duck_wary: int = param(18, "The Dragon Warden crouches when a flying kick is this close to landing.", "px")
    archer_hp: int = param(3, "Damage that knocks a terracotta archer down.", "hits")
    archer_speed: float = param(28.0, "Terracotta archer walking speed.", "px/s")
    archer_entry: float = param(1.5, "Time after entering a room before an archer marches in.", "s")
    archer_keep_away: int = param(72, "Distance an archer likes to keep while shooting.", "px")
    archer_shoot_every: float = param(2.4, "Time between an archer's crossbow bolts.", "s")
    archer_windup: float = param(0.45, "Archer's wind-up before a butt-stroke lands.", "s")
    archer_reach: int = param(14, "Reach of an archer's crossbow butt beyond its body.", "px")
    archer_cooldown: float = param(1.5, "Time between an archer's close blows.", "s")
    chariot_hp: int = param(8, "Damage that wrecks the war chariot.", "hits")
    chariot_speed: float = param(72.0, "War chariot speed: jump it or get off the floor.", "px/s")
    chariot_entry: float = param(3.0, "Time after reaching the summit before the chariot charges in.", "s")
    chariot_call: float = param(0.25, "The chariot comes to the Warden's aid, from whichever room it is in, when the "
                                      "Warden has less than this part of its strength left; 0 for never.", "0-1")
    chariot_shoot_every: float = param(3.2, "Time between the chariot archer's bolts.", "s")
    bolt_speed: float = param(170.0, "Speed of a crossbow bolt (it flies at chest height: duck).", "px/s")
    hop_jump: float = param(200.0, "Upward speed of a foe's hop over a crate, barrel, step or gap "
                                   "(Crows, archers, the Warden; Golems leap).", "px/s")
    hop_speed: float = param(70.0, "Sideways speed held through a foe's hop.", "px/s")
    hop_drop: int = param(4, "A Crow, an archer or the Warden hops or steps down from a crate or ledge onto "
                             "ground at most this far below (unplanned, only when Mei Lee is not above it).",
                          "tiles")
    hop_every: float = param(0.8, "Least time between a foe's hops (also after finding no safe hop).", "s")
    kick_every: float = param(3.0, "Least time between barrels a Crow, archer or the Warden kicks at Mei Lee; "
                                   "0 for none.", "s")
    route_every: float = param(0.5, "A foe that cannot walk straight to Mei Lee plans its way to her floor "
                                    "again this often (walking, climbing, hopping, dropping, kicking barrels "
                                    "aside).", "s")
    route_search: int = param(3000, "Most places a foe weighs when it plans its way to Mei Lee.", "places")
    route_work: int = param(4, "Places a kind of foe works out the ways on from in one tick when it plans; the "
                               "rest wait for the next ticks, so planning never stalls the game.", "places/tick")
    golem_leap_choices: int = param(3, "Sideways speeds a Golem weighs for a planned leap, evenly from its "
                                       "walking speed to golem_leap_speed.", "speeds")
    blade_wary: int = param(16, "A foe sees a sliding blade coming at it this close (a Golem adds the way the "
                                "blade slides while it crouches to leap): it hops or leaps over the blade, or "
                                "backs away; it does not follow one sliding away from it.", "px")
    follow_delay: float = param(0.8, "In rooms that keep their foes (the summit), the least time an awake "
                                     "foe takes to follow Mei Lee into the next room.", "s")
    disc_speed: float = param(120.0, "Speed of the Dragon Warden's fireballs.", "px/s")


@dataclass(frozen=True, slots=True)
class HazardConfig:
    """Spikes, flame vents and blades."""

    vent_delay: float = param(0.3, "A flame vent bursts into flame this long after a figure steps over it.", "s")
    vent_active: float = param(1.2, "How long a flame burns.", "s")
    vent_rest: float = param(0.5, "After burning, a vent waits this long before a figure can set it off again.", "s")
    vent_height: int = param(3, "Height of a flame.", "tiles")
    blade_speed: float = param(50.0, "Speed of the sliding blades.", "px/s")
    blade_clearance: int = param(3, "A blade turns back this far before a ceiling too low to jump under (a doorway), "
                                    "so there is always room to jump it.", "tiles")


@dataclass(frozen=True, slots=True)
class BlockConfig:
    """Drums, crumbling ledges, ice and icicles."""

    drum_jump: float = param(325.0, "Upward speed at which a drum throws Mei Lee up.", "px/s")
    crumble_hold: float = param(0.6, "A crumbling ledge drops away this long after a figure steps on it.", "s")
    crumble_back: float = param(3.5, "A fallen ledge is back after this long.", "s")
    ice_grip: float = param(110.0, "How fast Mei Lee gathers and loses speed on ice.", "px/s^2")
    icicle_reach: float = param(14.0, "An icicle lets go when Mei Lee comes this close to being under it.", "px")
    icicle_delay: float = param(0.35, "How long an icicle trembles before it falls.", "s")
    icicle_back: float = param(6.0, "A new icicle has grown after this long.", "s")
    icicle_damage: int = param(3, "Damage a falling icicle does to a foe.", "hits")


@dataclass(frozen=True, slots=True)
class ItemConfig:
    """Crates, barrels, books and the treasures they hold."""

    barrel_speed: float = param(140.0, "Rolling speed of a barrel Mei Lee has knocked over.", "px/s")
    barrel_time: float = param(5.0, "A rolling barrel bursts after this long if nothing stops it first.", "s")
    barrel_damage: int = param(3, "Damage a rolling barrel does to the Warden (Crows and Golems go down).", "hits")
    coin_chance: float = param(0.45, "Chance that a crate holds a string of coins.", "0-1")
    charm_chance: float = param(0.15, "Chance that a crate holds a paper charm.", "0-1")
    peach_chance: float = param(0.06, "Chance that a crate holds a peach of long life.", "0-1")
    charms_max: int = param(3, "Most paper charms Mei Lee can carry.", "charms")
    charm_grace: float = param(1.2, "Grace time after a charm has taken a blow for her.", "s")
    treasure_pop: float = param(110.0, "Upward speed of a treasure springing out of a crate.", "px/s")


@dataclass(frozen=True, slots=True)
class RiverConfig:
    """The journey down the river: the punt, and the jade the villagers hid along the banks."""

    punt_speed: float = param(62.0, "Speed of the punt while Mei Lee poles it (downstream, to the left).", "px/s")
    punt_glide: float = param(70.0, "How fast the punt gathers speed and loses it again.", "px/s^2")
    swim_speed: float = param(80.0, "Speed at which Mei Lee swims back to the punt after falling in.", "px/s")
    search_time: float = param(0.55, "How long Mei Lee kneels to search a spot for jade.", "s")
    search_reach: float = param(9.0, "How far from her a hiding place may be to be searched.", "px")
    trophy_time: float = param(1.9, "How long Mei Lee holds up a piece of jade she has found.", "s")
    stroke_time: float = param(1.3, "One stroke of the pole.", "s")
    glint_every: float = param(4.0, "A hiding place with jade in it glints this often; 0 for never.", "s")


@dataclass(frozen=True, slots=True)
class ScoreConfig:
    """Points."""

    seal: int = param(100, "Points per jade seal.", "points")
    gem: int = param(150, "Points per piece of jade found in its hiding place.", "points")
    hit: int = param(25, "Points per blow that lands without knocking down.", "points")
    crow_down: int = param(250, "Points for knocking a Crow down.", "points")
    golem_down: int = param(500, "Points for knocking a Golem down.", "points")
    chariot_down: int = param(1500, "Points for wrecking the war chariot.", "points")
    archer_down: int = param(350, "Points for knocking a terracotta archer down.", "points")
    warden_down: int = param(5000, "Points for defeating the Warden.", "points")
    gate: int = param(500, "Points when a set of gates opens.", "points")
    crate: int = param(50, "Points for smashing a crate.", "points")
    coins: int = param(200, "Points for a string of coins.", "points")
    book: int = param(250, "Points for reading a page of the chronicle.", "points")
    treasure_spare: int = param(300, "Points for a charm found while carrying the most there are.", "points")


@dataclass(frozen=True, slots=True)
class EndingConfig:
    """The ending: the great seal made whole, and the valley coming back to life."""

    shards: int = param(42, "Shards of jade that fly together into the great seal (one for every hall).", "shards")
    gather_time: float = param(10.0, "From the start until the last shard is in place.", "s")
    dawn_time: float = param(6.0, "The whole seal shining over the summit while the day breaks.", "s")
    grey_time: float = param(1.6, "How long the village lies grey before the seal's light reaches it.", "s")
    sweep_time: float = param(3.0, "The light's way across the village.", "s")
    morning_time: float = param(15.0, "The village by day, until the evening falls.", "s")
    dusk_time: float = param(4.0, "How long the evening takes to fall.", "s")
    firework_every: float = param(0.8, "Time between fireworks on the festival night; 0 for none.", "s")


@dataclass(frozen=True, slots=True)
class AudioConfig:
    """Sound effects, jingles and music."""

    enabled: bool = param(True, "Play sound.")
    volume: float = param(0.4, "Master volume.", "0-1")
    sample_rate: int = param(22050, "Mixer sample rate.", "Hz")
    music: bool = param(True, "Play music during the game (N switches it on and off).")
    music_volume: float = param(0.3, "Music volume, under the sound effects.", "0-1")
    music_fade: float = param(1.2, "Crossfade between rooms' music.", "s")


@dataclass(frozen=True, slots=True)
class ControlsConfig:
    """Key bindings (pygame key names)."""

    left: tuple[str, ...] = param(("left", "a"), "Run left.")
    right: tuple[str, ...] = param(("right", "d"), "Run right.")
    up: tuple[str, ...] = param(("up", "w"), "Jump / climb up.")
    down: tuple[str, ...] = param(("down", "s"), "Duck / climb down.")
    fire: tuple[str, ...] = param(("left ctrl", "space"), "Punch or flying kick; on the river: search.")
    pause: tuple[str, ...] = param(("p",), "Pause (shows the map).")
    map: tuple[str, ...] = param(("m", "tab"), "Hold to see the map of the monastery.")
    quit: tuple[str, ...] = param(("escape",), "Back to the title / quit, after a question.")
    music: tuple[str, ...] = param(("n",), "Music on and off.")


@dataclass(frozen=True, slots=True)
class Config:
    """Root of the configuration."""

    timing: TimingConfig = section(TimingConfig)
    screen: ScreenConfig = section(ScreenConfig)
    backdrop: BackdropConfig = section(BackdropConfig)
    game: GameConfig = section(GameConfig)
    player: PlayerConfig = section(PlayerConfig)
    combat: CombatConfig = section(CombatConfig)
    enemies: EnemyConfig = section(EnemyConfig)
    hazards: HazardConfig = section(HazardConfig)
    blocks: BlockConfig = section(BlockConfig)
    items: ItemConfig = section(ItemConfig)
    river: RiverConfig = section(RiverConfig)
    score: ScoreConfig = section(ScoreConfig)
    ending: EndingConfig = section(EndingConfig)
    audio: AudioConfig = section(AudioConfig)
    controls: ControlsConfig = section(ControlsConfig)


# ------------------------------------------------------------------ layering
def _coerce(value: Any, annotation: Any, name: str) -> Any:
    origin = typing.get_origin(annotation)
    if origin is tuple:
        if not isinstance(value, (list, tuple)):
            raise ConfigError(f"{name}: expected a list")
        item = typing.get_args(annotation)[0]
        return tuple(_coerce(v, item, name) for v in value)
    if annotation is float and isinstance(value, int) and not isinstance(value, bool):
        return float(value)
    if annotation in (int, float, str, bool) and type(value) is not annotation:
        raise ConfigError(f"{name}: expected {annotation.__name__}, got {value!r}")
    return value


def _apply(cfg: Any, values: dict[str, Any], prefix: str = "") -> Any:
    hints = typing.get_type_hints(type(cfg))
    names = {f.name for f in dataclasses.fields(cfg)}
    changes = {}
    for key, value in values.items():
        name = f"{prefix}{key}"
        if key not in names:
            raise ConfigError(f"unknown setting {name!r}")
        current = getattr(cfg, key)
        if dataclasses.is_dataclass(current):
            if not isinstance(value, dict):
                raise ConfigError(f"{name}: expected a table")
            changes[key] = _apply(current, value, f"{name}.")
        else:
            changes[key] = _coerce(value, hints[key], name)
    return dataclasses.replace(cfg, **changes)


def _parse_override(text: str) -> dict[str, Any]:
    key, sep, raw = text.partition("=")
    if not sep:
        raise ConfigError(f"override {text!r} must look like section.key=value")
    value = tomllib.loads(f"v = {raw}")["v"] if raw.strip() else ""
    tree: dict[str, Any] = {}
    node = tree
    *parents, leaf = key.strip().split(".")
    for part in parents:
        node = node.setdefault(part, {})
    node[leaf] = value
    return tree


def load_config(path: Path | None = None, overrides: typing.Iterable[str] = ()) -> Config:
    """Defaults, then ``path`` (TOML), then ``overrides``."""
    cfg = Config()
    if path is not None:
        cfg = _apply(cfg, tomllib.loads(Path(path).read_text(encoding="utf-8")))
    for text in overrides:
        try:
            cfg = _apply(cfg, _parse_override(text))
        except tomllib.TOMLDecodeError as exc:
            raise ConfigError(f"override {text!r}: {exc}") from exc
    return cfg


def to_toml(cfg: Config | None = None) -> str:
    """A complete, commented TOML file of ``cfg`` (defaults if omitted)."""
    cfg = cfg or Config()
    lines = ["# The Adventures of Mei Lee configuration. Delete what you don't change.", ""]
    for sec in dataclasses.fields(cfg):
        lines += [f"[{sec.name}]  # {sec.metadata['doc']}"]
        sub = getattr(cfg, sec.name)
        for f in dataclasses.fields(sub):
            meta = f.metadata
            lines.append(f"# {meta['doc']}" + (f" [{meta['unit']}]" if meta["unit"] else ""))
            lines.append(f"{f.name} = {_toml_value(getattr(sub, f.name))}")
        lines.append("")
    return "\n".join(lines)


def _toml_value(value: Any) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, str):
        return '"' + value.replace("\\", "\\\\").replace('"', '\\"') + '"'
    if isinstance(value, tuple):
        return "[" + ", ".join(_toml_value(v) for v in value) + "]"
    return repr(value)
