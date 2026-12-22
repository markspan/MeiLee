"""The summit, where the Warden is: foes that fall too often stay down, and the Warden mends."""

from __future__ import annotations

import pygame
from helpers import FLOOR, STEP, game, room, run, tap

from MeiLee.config import EnemyConfig
from MeiLee.items import Loot
from MeiLee.level import load_rooms
from MeiLee.render import Renderer
from MeiLee.world import Controls, Enemy, Game, Kind, Mode

IDLE = Controls()
QUICK = ("enemies.crow_entry=0", "enemies.chariot_entry=0")


def summit_pair(*overrides: str) -> Game:
    """Mei Lee and a Crow in a room of the Warden's group, the Warden next door."""
    return game(room("a", [".P..............c", FLOOR], right="b", persist="top"),
                room("b", ["...............W", FLOOR], left="a", persist="top"),
                room("c", ["................c", FLOOR]), overrides=QUICK + overrides)


def crow(g: Game):
    run(g, Controls(), 0.1)
    return next(e for e in g.state.enemies if e.kind is Kind.CROW)


def floor_it(g: Game, enemy) -> None:
    """Knock the foe down and, unless that was for good, let it get up again."""
    g.foes.damage(enemy, enemy.hp, 1)
    if enemy.mode is Mode.DOWN:
        run(g, Controls(down=True), g.cfg.enemies.down_time + 0.1)


def test_the_boss_rooms_are_the_wardens_group() -> None:
    g = summit_pair()
    assert g.boss_rooms == {"a", "b"}
    real = Game(g.cfg, load_rooms())
    assert real.boss_rooms and all(real.rooms[k].persist for k in real.boss_rooms)


def test_a_foe_at_the_summit_stays_down_after_its_fourth_fall() -> None:
    g = summit_pair()
    foe = crow(g)
    for fall in range(1, EnemyConfig().boss_falls):
        floor_it(g, foe)
        assert foe.mode is not Mode.DEFEATED and foe.falls == fall      # up again after each of the first three
    floor_it(g, foe)
    assert foe.mode is Mode.DEFEATED
    run(g, Controls(down=True), 10.0)
    assert foe.mode is Mode.DEFEATED                                       # for good


def test_elsewhere_foes_always_get_up() -> None:
    g = summit_pair("game.start_room='c'")
    foe = crow(g)
    assert g.state.room == "c"
    for _ in range(EnemyConfig().boss_falls + 2):
        floor_it(g, foe)
    assert foe.mode is not Mode.DEFEATED


def test_a_flame_counts_as_a_fall_too() -> None:
    g = game(room("a", [".P.....", "#####v#" + "#" * 33], persist="top"),
             room("b", ["...............W", FLOOR], persist="top"), overrides=QUICK)
    foe = g.foes.new(Kind.CROW, 5, 20)
    g.state.enemies.append(foe)
    foe.falls = EnemyConfig().boss_falls - 1
    g.state.vents_set_off[5, 21] = g.state.room_time - g.cfg.hazards.vent_delay
    run(g, Controls(down=True), 0.1)
    assert foe.mode is Mode.DEFEATED


def test_a_crow_that_stays_down_does_not_follow_mei_lee() -> None:
    g = summit_pair()
    foe = crow(g)
    foe.falls = EnemyConfig().boss_falls - 1
    floor_it(g, foe)
    g.state.player.body.x = 40 * 8 + 0.5
    g.update(Controls(), STEP)
    assert g.state.room == "b" and not g.state.arriving
    assert foe in g.state.kept["a"].enemies


def test_the_warden_mends_with_time_but_not_while_reeling() -> None:
    g = game(room("a", ["......P....................W", FLOOR]), overrides=("enemies.warden_rest=999",))
    run(g, Controls(), 1.2)
    warden = next(e for e in g.state.enemies if e.kind is Kind.WARDEN)
    e = g.cfg.enemies
    assert warden.hp == e.warden_hp
    warden.hp -= 10
    warden.mode, warden.timer = Mode.STAGGER, 2.0
    run(g, Controls(), 1.0)
    assert warden.hp == e.warden_hp - 10                                   # reeling: no mending
    warden.mode, warden.timer = Mode.STAND, 0.0
    run(g, Controls(), 5.0)
    assert warden.hp == e.warden_hp - 10 + round(5.0 * e.warden_mend)
    run(g, Controls(), 60.0)
    assert warden.hp == e.warden_hp                                        # never past its full strength


def facing_the_warden(gap: float, *overrides: str) -> tuple[Game, Enemy]:
    """Mei Lee stands ``gap`` px left of a Warden who neither strikes nor breathes fire."""
    g = game(room("a", ["......P....................W", FLOOR]),
             overrides=("enemies.warden_rest=999", "enemies.warden_mend=0", *overrides))
    run(g, Controls(), 1.2)
    warden = next(e for e in g.state.enemies if e.kind is Kind.WARDEN)
    warden.cooldown = 99.0
    warden.body.x = g.state.player.body.x + gap
    return g, warden


def test_the_warden_crouches_under_a_punch_and_the_next_one_lands() -> None:
    g, warden = facing_the_warden(20)
    events = tap(g, Controls(fire=True))
    assert warden.mode is Mode.DUCK
    events += run(g, Controls(), g.cfg.enemies.warden_duck + 0.1)
    assert events.count("deny") == 1 and "hit" not in events
    assert warden.hp == g.cfg.enemies.warden_hp and warden.mode is not Mode.DUCK
    events = tap(g, Controls(fire=True)) + run(g, Controls(), 0.3)      # he cannot crouch again so soon
    assert "hit" in events and "deny" not in events
    assert warden.hp == g.cfg.enemies.warden_hp - 1


def test_the_warden_crouches_under_a_flying_kick_once() -> None:
    g, warden = facing_the_warden(60)
    events = tap(g, Controls(right=True, fire=True))
    assert warden.mode is not Mode.DUCK                                    # the kick is still far away
    events += run(g, Controls(), 1.0)
    assert events.count("deny") == 1 and "hit" not in events
    assert warden.hp == g.cfg.enemies.warden_hp


def test_a_warden_busy_striking_cannot_crouch() -> None:
    g, warden = facing_the_warden(20)
    warden.mode, warden.timer = Mode.STRIKE, 0.5
    events = tap(g, Controls(fire=True)) + run(g, Controls(), 0.2)
    assert "hit" in events and "deny" not in events


def behind_the_warden(gap: float) -> tuple[Game, Enemy]:
    """Mei Lee has slipped ``gap`` px behind a Warden who still looks the other way."""
    g, warden = facing_the_warden(80)
    warden.cooldown, warden.body.facing = 0.0, -1
    g.state.player.body.x = warden.body.x + gap
    return g, warden


def test_the_hind_legs_kick_at_mei_lee_behind_the_warden() -> None:
    g, warden = behind_the_warden(35)
    g.update(Controls(), STEP)
    assert warden.mode is Mode.WINDUP and warden.action == "hind" and warden.body.facing == -1
    events = run(g, Controls(down=True), g.cfg.enemies.warden_hind_windup + 0.1)
    assert "swing" in events and "struck" in events                        # ducking is no help


def test_the_wardens_claws_and_legs_count_for_more_than_one_blow() -> None:
    g, _ = behind_the_warden(35)
    run(g, Controls(), g.cfg.enemies.warden_hind_windup + 0.1)
    assert g.state.blows == g.cfg.enemies.warden_might > 1


def test_so_does_his_fire_but_not_an_archers_bolt() -> None:
    for kind, blows in (("W", EnemyConfig().warden_might), ("t", 1)):
        g = game(room("a", [f"......P............{kind}", FLOOR]))
        while not g.state.blows and g.state.time < 8.0:
            g.update(Controls(), STEP)
        assert g.state.blows == blows


def test_a_blow_too_heavy_for_what_is_left_costs_one_life() -> None:
    g, _ = behind_the_warden(35)
    g.state.blows, lives = g.cfg.game.blows_per_life - 1, g.state.lives
    run(g, Controls(), g.cfg.enemies.warden_hind_windup + g.cfg.combat.down_time + 0.5)
    assert g.state.lives == lives - 1 and g.state.blows == 0


def test_a_jump_clears_the_hind_legs() -> None:
    g, _ = behind_the_warden(35)
    run(g, Controls(), g.cfg.enemies.warden_hind_windup - 0.2)
    events = run(g, Controls(up=True), 0.3)
    assert "swing" in events and "struck" not in events


def test_the_warden_turns_round_when_mei_lee_is_out_of_his_hind_legs_reach() -> None:
    g, warden = behind_the_warden(EnemyConfig().warden_hind_reach + 10)
    g.update(Controls(), STEP)
    assert warden.action != "hind" and warden.body.facing == 1
    assert warden.dance.turning == 1.0                                     # his long body has yet to come round


def test_the_warden_can_do_nothing_while_he_turns() -> None:
    g, warden = facing_the_warden(20)
    warden.body.facing, warden.body.x = 1, g.state.player.body.x + 10      # she stands behind him
    warden.cooldown = 99.0
    g.update(Controls(), STEP)
    warden.cooldown = 0.0
    events = tap(g, Controls(fire=True)) + run(g, Controls(), 0.2)
    assert "hit" in events and "deny" not in events                        # he cannot crouch either
    g, warden = behind_the_warden(EnemyConfig().warden_hind_reach + 10)
    x = warden.body.x
    run(g, Controls(), EnemyConfig().warden_turn - 0.1)
    assert warden.dance.turning > 0 and warden.body.x == x and warden.mode is Mode.STAND
    run(g, Controls(), 0.3)
    assert warden.dance.turning == 0


def test_a_warden_told_not_to_crouch_takes_every_blow() -> None:
    g, warden = facing_the_warden(20, "enemies.warden_duck_every=0")
    events = tap(g, Controls(fire=True)) + run(g, Controls(), 0.2)
    assert "hit" in events and "deny" not in events


def test_the_hud_shows_the_wardens_strength() -> None:
    g = game(room("a", ["......P....................W", FLOOR]))
    renderer = Renderer(detail=2)
    frame = pygame.Surface(renderer.size)
    run(g, Controls(), 1.2)
    warden = next(e for e in g.state.enemies if e.kind is Kind.WARDEN)

    def fire(hp: int) -> int:
        warden.hp = hp
        renderer.draw_game(frame, g)
        hud = frame.subsurface((0, 0, frame.get_width(), renderer.top))
        return sum(1 for x in range(hud.get_width()) for y in range(hud.get_height())
                   if hud.get_at((x, y))[:3] == (232, 96, 40))
    full, half = fire(g.cfg.enemies.warden_hp), fire(g.cfg.enemies.warden_hp // 2)
    assert full > half > 0


# -- the acts and figures of his dance

def dancing(*acts: str, overrides: tuple[str, ...] = (), rows: tuple[str, ...] = ()) -> tuple[Game, Enemy]:
    """Mei Lee 80 px left of a Warden about to begin the first figure of ``acts``."""
    g = game(room("a", [*rows, "......P....................W", FLOOR]),
             overrides=(f"enemies.warden_acts={list(acts)}", "enemies.warden_mend=0", "enemies.warden_rest=0.5",
                        *overrides))
    run(g, Controls(), 1.02)
    warden = next(e for e in g.state.enemies if e.kind is Kind.WARDEN)
    warden.body.x, warden.throw_timer = g.state.player.body.x + 80, 0.0
    return g, warden


def until(g: Game, event: str, controls: Controls = IDLE, limit: float = 6.0) -> list[str]:
    """Play on until ``event`` happens; everything that happened."""
    events: list[str] = []
    while event not in events:
        assert limit > 0, f"no {event!r}: {events}"
        g.update(controls, STEP)
        events += g.state.events
        limit -= STEP
    return events


def test_the_acts_are_written_in_beats_the_warden_knows() -> None:
    acts = EnemyConfig().warden_acts
    assert len(acts) == 3 and all(act.split() and set(act) <= set("hlpr ") for act in acts)


def test_a_figure_ends_with_the_warden_out_of_breath_and_then_blows_count_for_more() -> None:
    g, warden = dancing("hhh")
    events = until(g, "dazed", Controls(down=True))
    assert events.count("throw") == 3 and warden.mode is Mode.DAZED
    warden.body.x = g.state.player.body.x + 20
    strength = warden.hp
    g.state.discs.clear()
    g.state.player.invulnerable = 9.0
    run(g, Controls(), 0.1)
    for _ in range(3):
        tap(g, Controls(fire=True))
        run(g, Controls(), 0.28)
    assert strength - warden.hp == 3 * g.cfg.enemies.warden_open_damage and warden.mode is Mode.DAZED


def test_blows_do_not_stop_a_figure() -> None:
    g, warden = dancing("hh")
    until(g, "inhale")
    g.foes.damage(warden, 1, 1)
    assert warden.mode is Mode.WINDUP
    assert until(g, "dazed", Controls(down=True)).count("throw") == 2


def test_an_act_won_stays_won_and_the_next_one_begins_with_a_roar() -> None:
    g, warden = dancing("h", "l", "p", overrides=("enemies.warden_hp=30", "enemies.warden_mend=50"))
    g.foes.damage(warden, 25, 1)
    assert warden.hp == 20 and warden.dance.act == 2 and warden.mode is Mode.ROAR    # no blow skips an act
    run(g, Controls(down=True), 0.2)
    assert not g.state.discs and any(t.kind is Loot.CHARM for t in g.state.treasures["a"])
    warden.hp = 15
    run(g, Controls(down=True), 1.0)
    assert warden.hp == 20                                                 # he mends, but not past the notch


def test_blows_glance_off_the_roaring_warden() -> None:
    g, warden = facing_the_warden(20)
    warden.mode, warden.timer = Mode.ROAR, 1.0
    events = tap(g, Controls(fire=True)) + run(g, Controls(), 0.2)
    assert "deny" in events and "hit" not in events


def test_a_high_fireball_punched_back_dazes_the_warden() -> None:
    g, warden = dancing("hhhh")
    until(g, "throw")
    player = g.state.player
    while g.state.discs[0].x - player.body.x > 22:
        g.update(Controls(), STEP)
    strength = warden.hp
    events = tap(g, Controls(fire=True)) + run(g, Controls(), 0.6)
    assert "deflect" in events and "hurt" not in events and "dazed" in events
    assert warden.hp == strength - g.cfg.enemies.warden_singe and not warden.dance.beats


def test_a_pounce_comes_down_where_mei_lee_was_and_sends_flames_both_ways() -> None:
    g, warden = dancing("p")
    x = g.state.player.body.x
    until(g, "leap")
    g.state.player.body.x -= 30                                            # out from under him
    events = until(g, "quake")
    assert abs(warden.body.x - x) < 4 and "hurt" not in events
    waves = [d for d in g.state.discs if d.kind == "wave"]
    assert sorted(d.vx > 0 for d in waves) == [False, True]
    events = run(g, Controls(up=True), 0.45)                               # a jump clears the flames
    assert "hurt" not in events and warden.mode is Mode.DAZED


def test_the_flames_of_a_pounce_burn_whoever_stands_there() -> None:
    g, _ = dancing("p")
    until(g, "leap")
    g.state.player.body.x -= 30
    until(g, "quake")
    assert {"hurt", "wave"} <= set(run(g, Controls(), 0.5))


def test_fire_rains_on_mei_lee_unless_she_steps_aside() -> None:
    for controls, hurt in ((Controls(), True), (Controls(right=True), False)):
        g, _ = dancing("r", overrides=("enemies.warden_rain=1",))
        until(g, "throw")
        run(g, controls, 0.2)
        assert ("hurt" in run(g, Controls(), 2.0)) is hurt


def test_no_ledge_is_safe_from_the_warden_and_he_comes_down_again() -> None:
    ledge = "....=========" + "." * 27
    g, warden = dancing("h", rows=(ledge, *["." * 40] * 4))
    body = g.state.player.body
    body.y = body.apex = warden.body.y - 6 * 8
    until(g, "quake")
    assert warden.body.y == body.y < 21 * 8.0
    body.x, body.y = 120.0, 21 * 8.0                                       # she jumps down, and he after her
    until(g, "quake", limit=9.0)
    assert warden.body.y == 21 * 8.0


def test_each_act_is_quicker_than_the_last() -> None:
    times = []
    for act in (1, 3):
        g, warden = dancing("h", "h", "h")
        warden.dance.act, start = act, g.state.time
        until(g, "throw", Controls(down=True))
        times.append(g.state.time - start)
    assert times[1] < times[0]
