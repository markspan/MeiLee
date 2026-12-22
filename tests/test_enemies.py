"""How Crows, Golems and the Warden move."""

from __future__ import annotations

from helpers import FLOOR, STEP, game, room, run

from MeiLee.level import TILE
from MeiLee.world import Controls, Kind, Mode

# Mei Lee on an upper floor; a ladder at column 20 joins it to the ground.
TWO_FLOORS = ["...P", "####################H###################"] + \
             ["....................H"] * 4 + ["....................H.........c", FLOOR]


def test_a_crow_climbs_a_ladder_to_reach_mei() -> None:
    g = game(room("a", TWO_FLOORS), overrides=("enemies.crow_entry=0",))
    seen_climbing = False
    for _ in range(round(8 / STEP)):
        g.update(Controls(), STEP)
        crow = g.state.enemies[0] if g.state.enemies else None
        seen_climbing |= crow is not None and crow.mode is Mode.CLIMB
        if crow and crow.mode is not Mode.CLIMB and crow.body.y == g.state.player.body.y:
            break
    assert seen_climbing
    assert crow is not None and crow.body.y == g.state.player.body.y
    assert crow.body.half_width == 5.0


def test_a_golem_drops_off_a_ledge_to_reach_mei_lee_below() -> None:
    rows = ["."] * 4 + [".........................g", "....................##########"] + ["."] * 5 + [".P", FLOOR]
    g = game(room("a", rows), overrides=("enemies.golem_statues=false", "enemies.golem_barrel_every=0"))
    run(g, Controls(), 6.0)
    golem = g.state.enemies[0]
    assert golem.kind is Kind.GOLEM
    assert golem.body.y == 21 * TILE                       # down on Mei Lee's floor


def test_enemies_turn_to_face_mei() -> None:
    g = game(room("a", ["c.........P", FLOOR]), overrides=("enemies.crow_entry=0",))
    run(g, Controls(), 0.2)
    assert g.state.enemies[0].body.facing == 1


def test_crows_appear_after_their_entry_time_golems_stand_as_statues() -> None:
    g = game(room("a", [".....P.......c..........g", FLOOR]), overrides=("enemies.crow_entry=1",))
    run(g, Controls(down=True), 0.9)
    assert [(e.kind, e.mode) for e in g.state.enemies] == [(Kind.GOLEM, Mode.STATUE)]
    run(g, Controls(down=True), 0.2)
    assert {e.kind for e in g.state.enemies} == {Kind.CROW, Kind.GOLEM}


def test_a_golem_statue_cannot_be_hurt_and_wakes_when_mei_lee_passes() -> None:
    g = game(room("a", [".....P....................g", FLOOR]))
    run(g, Controls(), 0.05)
    golem = g.state.enemies[0]
    assert golem.mode is Mode.STATUE
    p = g.state.player.body
    p.x = golem.body.x - 12
    g.hero.strikes((p.x, p.y - 30, golem.body.x + 20, p.y), 5)
    assert golem.hp == g.foes.traits[Kind.GOLEM].hp                       # stone takes no damage
    p.x = golem.body.x - 120
    run(g, Controls(), 0.5)
    assert golem.mode is Mode.STATUE                                # asleep while she is far off
    p.x = golem.body.x - 30
    run(g, Controls(), STEP)
    assert golem.mode is Mode.STAGGER                               # shaking off the stone
    run(g, Controls(down=True), 1.5)
    assert golem.mode is not Mode.STATUE



def test_leaving_a_room_sends_its_enemies_away() -> None:
    a = room("a", [".....P.......c", FLOOR], right="b")
    b = room("b", [".", FLOOR], left="a")
    g = game(a, b, overrides=("enemies.crow_entry=0",))
    run(g, Controls(), 0.1)
    assert g.state.enemies
    g.state.player.body.x = 318
    run(g, Controls(right=True), 0.1)
    assert g.state.room == "b" and not g.state.enemies


def test_a_terracotta_archer_shoots_bolts_that_a_duck_avoids() -> None:
    standing = game(room("a", [".....P..............t", FLOOR]), overrides=("enemies.archer_entry=0",))
    blows = standing.state.blows
    run(standing, Controls(), 3.0)
    assert any(e.kind is Kind.ARCHER for e in standing.state.enemies)
    assert standing.state.blows > blows or standing.state.player.mode is Mode.DOWN

    ducking = game(room("a", [".....P..............t", FLOOR]), overrides=("enemies.archer_entry=0",))
    blows = ducking.state.blows
    run(ducking, Controls(down=True), 3.0)
    assert ducking.state.blows == blows and ducking.state.player.mode is not Mode.DOWN


def test_the_war_chariot_races_wall_to_wall_and_tramples() -> None:
    rows = ["#.......R..............................#", "#....P.................................#",
            "########################################"]
    g = game(room("a", rows), overrides=("enemies.chariot_entry=0", "enemies.chariot_shoot_every=999"))
    run(g, Controls(), 0.1)
    chariot = next(e for e in g.state.enemies if e.kind is Kind.CHARIOT)
    blows, x0 = g.state.blows, chariot.body.x
    run(g, Controls(down=True), 0.5)
    assert chariot.body.x != x0
    assert g.state.blows > blows or g.state.player.mode is Mode.DOWN     # run over while ducking
    seen = set()
    for _ in range(300):
        run(g, Controls(), STEP)
        seen.add(chariot.body.facing)
    assert seen == {1, -1}                                               # it turned at a wall


def test_a_jump_always_clears_a_rolling_barrel_or_the_chariot() -> None:
    from MeiLee.world import Mode as M
    rows = ["#.............................R.......#", "#....P.................................#",
            "########################################"]
    g = game(room("a", rows), overrides=("enemies.chariot_entry=0", "enemies.chariot_shoot_every=999"))
    run(g, Controls(), 0.1)
    chariot = next(e for e in g.state.enemies if e.kind is Kind.CHARIOT)
    chariot.body.facing, chariot.throw_timer = -1, 999.0          # no bolts: this is about trampling
    blows = g.state.blows
    p = g.state.player.body
    for _ in range(400):                                        # jump each time it comes close
        near = abs(chariot.body.x - p.x) < chariot.body.half_width + 14
        run(g, Controls(up=near and g.state.player.mode is not M.AIR), STEP)
        run(g, Controls(), STEP)
    assert g.state.blows == blows and g.state.player.mode is not M.DOWN


# ------------------------------------------------------------ resourceful foes
def test_a_crow_hops_over_a_crate_in_its_way() -> None:
    g = game(room("a", [".P..............x.........c", FLOOR]), overrides=("enemies.crow_entry=0",))
    events = run(g, Controls(down=True), 4.0)
    crow = g.state.enemies[0]
    assert "hop" in events
    assert crow.body.x < 16 * TILE and crow.body.y == g.state.player.body.y       # past the crate, on the floor


def test_a_crow_kicks_a_standing_barrel_at_mei_lee() -> None:
    g = game(room("a", [".P..............k.........c", FLOOR]), overrides=("enemies.crow_entry=0",))
    events = run(g, Controls(down=True), 2.5)
    assert "kick" in events
    assert any(barrel.hostile and barrel.body.vx < 0 for barrel in g.state.barrels) or "hurt" in events


def test_a_crow_will_not_hop_into_a_spike_pit() -> None:
    g = game(room("a", [".P........^^^^^^^^^^^^......c", FLOOR]), overrides=("enemies.crow_entry=0",))
    events = run(g, Controls(down=True), 3.0)
    crow = g.state.enemies[0]
    assert "hop" not in events and crow.body.x > 22 * TILE and crow.mode is not Mode.DOWN


def test_the_war_chariot_smashes_through_a_crate() -> None:
    g = game(room("a", ["P", "##########", "", "", "", "", "............x..........R", FLOOR]),
             overrides=("enemies.chariot_entry=0",))
    run(g, Controls(), 3.0)
    assert (12, 20) in g.state.cleared["a"]                  # Mei Lee waits up on the ledge, out of its way
    assert g.state.score == 0                                # nobody scores for the chariot's work


def test_a_crow_on_a_crate_hops_down_to_mei_lee() -> None:
    g = game(room("a", [".P..............c", "................x", FLOOR]), overrides=("enemies.crow_entry=0",))
    run(g, Controls(down=True), 3.0)
    crow = g.state.enemies[0]
    assert crow.body.y == g.state.player.body.y and crow.body.x < 16 * TILE


def test_a_crow_does_not_hop_down_when_mei_lee_is_above_it() -> None:
    rows = ["", ".P", "######", "", "", "", "................c", "................x", FLOOR]
    g = game(room("a", rows), overrides=("enemies.crow_entry=0",))
    events = run(g, Controls(down=True), 3.0)
    assert "hop" not in events and g.state.enemies[0].body.y == 20 * TILE


# ------------------------------------------------------------ planned routes
def crow_game(rows: list[str], *overrides: str):
    return game(room("a", rows), overrides=("enemies.crow_entry=0", *overrides))


def test_a_crow_takes_the_ladder_that_leads_to_mei_lee_not_the_nearest() -> None:
    # The ladder near the Crow (column 30) ends on a ledge that goes nowhere; the far one reaches her.
    rows = [".P", "##########H"] + ["..........H"] * 3 + ["..........H...............####H####"] + \
           ["..........H...................H"] * 4 + ["..........H...................H.....c", FLOOR]
    g = crow_game(rows)
    p, on_dead_end = g.state.player.body, False
    for _ in range(round(12 / STEP)):
        g.update(Controls(down=True), STEP)
        crow = g.state.enemies[0]
        on_dead_end |= crow.body.grounded and crow.body.y == 15 * TILE and crow.body.x > 25 * TILE
        if crow.mode is not Mode.CLIMB and crow.body.y == p.y and abs(crow.body.x - p.x) < 4 * TILE:
            break
    assert crow.body.y == p.y and abs(crow.body.x - p.x) < 4 * TILE     # up on her ledge, beside her
    assert not on_dead_end                                              # never went up the dead end


def test_a_crow_hops_up_onto_a_platform_with_no_ladder() -> None:
    g = crow_game(["", ".........P", ".....========", "", ".............................c", FLOOR])
    events, p = [], g.state.player.body
    for _ in range(round(6 / STEP)):
        g.update(Controls(down=True), STEP)
        events += g.state.events
        crow = g.state.enemies[0]
        if crow.body.grounded and crow.body.y == p.y:
            break
    assert "hop" in events and crow.body.y == p.y                       # up on the platform with her


def test_a_crow_kicks_a_barrel_out_of_a_low_passage_to_reach_mei_lee_above() -> None:
    # A barrel blocks a passage too low to hop in; Mei Lee waits up the ladder, off the Crow's floor.
    rows = [".P", "#####H##################################"] + ["....." + "H"] * 4 + \
           [".....H.........###########"] + ["....." + "H"] * 3 + [".....H..............k.............c", FLOOR]
    g = crow_game(rows, "enemies.kick_every=1")
    events, p = [], g.state.player.body
    for _ in range(round(12 / STEP)):
        g.update(Controls(down=True), STEP)
        events += g.state.events
        crow = g.state.enemies[0]
        if crow.mode is not Mode.CLIMB and crow.body.y == p.y:
            break
    assert "kick" in events
    assert crow.body.y == p.y                                           # through the passage and up the ladder


def test_a_crow_waits_for_a_flame_to_go_out() -> None:
    g = crow_game([".P........................c", FLOOR[:15] + "v" + FLOOR[16:]])
    def burning(*_: object) -> bool:                             # the flame burns for the first three seconds
        return g.state.room_time < 3.0

    g.hazards.vent_burning = g.hazards.vent_hot = burning
    vent_right = 16 * TILE
    events = []
    for _ in range(round(2.9 / STEP)):
        g.update(Controls(down=True), STEP)
        events += g.state.events
        crow = g.state.enemies[0]
        assert crow.body.left >= vent_right - 1                  # it waits beside the flame
    events += run(g, Controls(down=True), 4.0)
    assert "knockdown" not in events
    assert g.state.enemies[0].body.x < 12 * TILE                 # and goes on once it is out


def test_a_crow_hops_over_a_sliding_blade() -> None:
    g = crow_game([".P", "................b.........c", FLOOR], "enemies.crow_entry=0.5")
    g.state.blades[0].vx = abs(g.state.blades[0].vx)             # sliding at the Crow
    events = run(g, Controls(down=True), 5.0)
    assert "hop" in events and "knockdown" not in events


def test_planned_hops_still_give_mei_lee_time() -> None:
    # Two gaps on the way: a hop, then a pause of at least enemies.hop_every before the next.
    g = crow_game([".P", "########...######...###############c", "", "", "", FLOOR])
    times, p = [], g.state.player.body
    for _ in range(round(10 / STEP)):
        g.update(Controls(down=True), STEP)
        if "hop" in g.state.events:
            times.append(g.state.room_time)
    assert len(times) >= 2
    assert all(b - a >= g.cfg.enemies.hop_every - 1e-9 for a, b in zip(times, times[1:], strict=False))
    assert g.state.enemies[0].body.y == p.y


def test_an_archer_goes_the_long_way_round_to_get_down_to_mei_lee() -> None:
    # Toward her the platform ends six tiles up, too far to hop down; away from her a block is a step down.
    rows = ["..............................t", "....................==============", "", "",
            "..................................###", "..................................###",
            ".P................................###", FLOOR]
    g = game(room("a", rows), overrides=("enemies.archer_entry=0", "enemies.archer_shoot_every=999"))
    run(g, Controls(down=True), 10.0)
    archer = g.state.enemies[0]
    assert archer.body.y == g.state.player.body.y and archer.body.x < 30 * TILE     # down on her floor
