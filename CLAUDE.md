# The Adventures of Mei Lee: context for Claude

An original martial-arts platformer in Python/pygame-ce. Owner: Mark
(GitHub `markspan`). The repository began as a port of a 1984 commercial
game and was turned into this original game in December 2026; that history
is in git (`1976a66`). Do not bring the port back or copy anything from
existing games (names, characters, art, music, levels, look).

## Ground rules

* State-of-the-art Python: typed, data classes, plain rules, tested.
* All content is original and made by code or our own data files: rooms in
  `MeiLee/data/rooms.txt` (edit by hand or with `python -m MeiLee --edit`),
  the backstory in `MeiLee/data/story.txt`, the chronicle's pages in
  `MeiLee/data/chronicle.txt` (one per book), figures in `figures/`,
  crates, barrels, lecterns and treasures in `props.py`, the special blocks in
  `blockart.py`, scenery in `scenery/`, `vistas/`, `interiors/` and
  `riverside.py`, the scroll script's letters in `script.py`,
  sounds in `audio.py`, music in `music.py` (composed by code from seeded
  motifs; new tunes come from changing a style, never from existing music).
  No downloaded fonts, images or sounds.
* The package is `MeiLee` (as the owner asked, not PEP 8 lowercase); the
  game is "The Adventures of Mei Lee", the hero "Mei Lee" in prose.
* Every tunable value goes in `config.py` with doc and unit.
* Rules stay free of pygame (`world/`, `level/`, `routes.py`, `river.py`,
  `blocks.py`, `items.py`, `physics.py`, `animation.py`), so they are tested headless.
* Packages show their public names in `__init__.py`; `_private` names stay in
  their module. Import a name from the module that defines it. A new subpackage
  also goes in `packages` in `pyproject.toml`. Modules stay under about 450
  lines and functions short; `DEVELOPING.md` ("Code") has the map of modules.
* No em-dashes in prose or messages.
* `ruff check .` and `pytest` before committing. After editing rooms,
  `python -m MeiLee.levelcheck` must still say "finishable" and "every
  spike pit can be jumped" (it plays a real jump over each pit up to four
  tiles wide, from both sides: low ceilings and nets beside a pit fail it),
  "every foe can come out to fight", "nowhere on the river to get stranded"
  and "no spikes or blades under a low ceiling" (a jump needs seven free rows,
  `world.jump_rows`; remove the hazard rather than loosen the check).
* `README.md` is for players: Mei Lee's story, screenshots, how to play.
  No history or programming details there; those go in `DEVELOPING.md`.
  The screenshots in `docs/images` come from `python tools/readme_shots.py`;
  run it again when the look of the game or the staged rooms change.

## How the rules fit together

* Coordinates: world units, `x` body centre, `y` feet, 8-unit tiles,
  40 x 22 tiles per room. Logic runs at a fixed 50 Hz and never sees pixels:
  `screen.detail` (default 4) is pixels per unit, applied only when drawing
  (`render/`, `scenery/`, `raster.Canvas(detail=...)`).
* `world.Game` owns one `System` per part of the rules (`game.hero`, `voyage`,
  `foes`, `footwork`, `hazards`, `contraptions`, `goods`, `locks`, `passage`)
  and runs them each tick on the plain data in `world/state.py`. Each kind of
  foe has a `Tactics` (`crow.py`, `golem.py`, `warden.py`, `terracotta.py`).
* `render.Renderer` owns one `Painter` per part of the picture (`room`, `river`,
  `action`, `hud`, `map`, `scenes`) that share a `Kit` (scale, font, figures).
* The world is 50 rooms on an 8 x 7 grid (`level.layout`). When adding or
  changing rooms: `level.validate` and `python -m MeiLee.levelcheck`
  must pass, and the random-play soak in `tests/test_rooms.py` catches
  spawn points and seals placed where figures cannot stand.
* `physics.move` handles gravity, walls and one-way platforms; ladders are
  climbed with `physics.climb`. Figures use a slim box while climbing so
  they fit one-tile shafts.
* `world.RoomView` is the room as the rules see it (seals taken, gates
  open); outside an edge with an exit the edge continues, so floors and
  ladders lead into the next room. Enemies use a sealed view.
* Figures: `poses.Rig` (angles) -> `poses.solve` (joints) -> a character's
  draw function in `figures/` (capsules, ellipses, polygons per material,
  back to front, with layers) -> `raster.Canvas.to_surface` (6x
  supersampled, 4 tones per material, contact shadows between layers two or
  more apart, coloured outline). Check sprite and scenery changes by rendering
  them and looking at the picture, not just by running tests.
* Opaque pictures come from `raster.opaque(size)`, never `pygame.Surface(size)`: a plain
  surface has an alpha channel on a Mac and figures then show as filled boxes
  (`tests/test_opaque.py` imitates a Mac and scans the code).
* Backdrops are layered (`scenery.Layers`: sky, then land; `ambience.Scene`
  adds the tiles). Moving parts are pure functions of time and the room's
  seed, drawn between the layers and never in front of the tiles (a test
  checks this). `render_static` flattens a room into a still for the editor.
* Golems start as statues (`Mode.STATUE`, drawn as `golem_statue`: same
  shapes in weathered grey) that neither hurt nor can be hurt, and wake
  when Mei Lee passes (`golem_wake_range`, `golem_wake_height`).
* Terracotta archers (`t`) keep their range and shoot bolts (`Disc` with
  `kind="bolt"`, chest height: duck). The war chariot (`R`, summit) races
  wall to wall and tramples anyone on the floor below `CHARIOT_CLEARANCE`.
  The Warden is drawn as the Dragon Warden and breathes fireballs (`Disc`
  with `kind="fire"`). Its long body is a figure of its own (`warden_body`,
  posed by `animation.dragon_pose`, drawn just behind `warden`): it dances on a
  second dancer's legs while waves run to the tail, which beats by angle like a
  flagellum: over a phrase (`DANCE_CYCLE`) it rears up, curls over and sweeps low
  (`figures/dragon.py`). It is costume only, not part
  of the hit box. Anything that draws the Warden must draw both (`figures.together`).
* `%` nets and `~` vines parse to `Tile.LADDER` (`level.CLIMB_LOOKS` keeps
  the look); room settings `bricks`, `grass`, `backdrop` are `Room.style`
  (`level.STYLE_KEYS`; in the editor F8 shows all looks, F6 and F7 cycle). Close
  backdrops (vistas: great-temple, bamboo, waterfall, rice-terraces, river,
  city-wall, lake-pavilion) are painters in `vistas.VISTAS`, drawn on the
  land layer of open-air themes with colours tinted by `vistas.craft.tinted`; a
  new one is a painter there plus its name in `level.BACKDROPS`. A
  `vistas.Vista` names where water falls or lies, and `ambience` animates
  it (`Cascade`, `Ripples`). Colours live in `palette.py`.
* Caves and halls have scenes too (`interiors.CAVES`, `interiors.HALLS`, one
  per inside room; names in `level.CAVE_BACKDROPS`/`HALL_BACKDROPS`;
  `level.backdrops_for(theme)` says what suits a theme). Painters use a `Brush`
  in units and return an `Interior` whose lamps, steam, sparks and water
  `ambience` moves. Never paint what looks playable: no ladders, no
  flames near the floor, nothing brighter than the figures.
* The ending is `ending.Ending` (pure function of time, timing in
  `config.EndingConfig`, cues and sounds in `ending.Cues`), with the village and
  its people in `village.py`. Its music is the styles `homecoming` and
  `victory` in `music.py`; `victory` starts as the last shard lands.
* The icon is `icon.paint_icon` (Mei Lee's kick before the seal; plain disc
  under 96 px, no figure under 24 px); `packaging/build.py` makes the `.ico` and
  `.icns` from it at build time. Look at all sizes when changing it.
* Golems are big (`world.SIZES`, drawn through `figures.Scaled` at
  `GOLEM_SCALE`), so their spawn points need six free rows (`level.validate`).
  They leap (`Mode.AIR`, landing shakes the ground and throws Mei Lee down
  without counting as a blow), drop off ledges toward her, and roll hostile barrels
  (`RollingBarrel.hostile`) that her blows send back. `Enemy.action` says
  what a wind-up leads to.
* Crows, archers and the Warden (`world.HOPPERS`) that find their way barred
  kick a standing barrel at Mei Lee (`Footwork._kick_barrel`, `enemies.kick_every`)
  or hop over the crate, barrel, step, gap or spikes in the way when a hop
  played out on the sealed view lands safely, down off a crate or ledge
  only when Mei Lee is not above (`_hop`, `hop_landing`,
  `enemies.hop_*`). The chariot smashes crates and bowls barrels on ahead.
* Off Mei Lee's floor, Crows, Golems, archers and the Warden plan a route to
  it (`Footwork.follow_route`, `routes.Planner` on the sealed view, moves per
  kind from `Footwork._moves`): walk, kick barrels aside, climb (Crows), hop and
  step down `enemies.hop_drop` (hoppers), leap and drop (Golems). Hops,
  leaps, drops and climbs are played out with the real physics (no grazing
  spikes); on her floor the kind's own think takes over. Planning is spread
  over ticks (`enemies.route_work`) and kept per room state (`Game.build_views`
  makes new planners). Foes wait out a vent that is set off (`Hazards.vent_hot`), hop, leap
  or back away from a blade coming at them (`Footwork.dodge_blade`). New moves for a
  kind go in `routes.Moves` and `_take_step`, never in the planner alone.
* The quit key asks before it leaves (`App._leaves`, `HudPainter.question`): Y leaves, N or the
  quit key again stays, and the game stands still meanwhile. The ending is left at once.
* Fire is edge-triggered: standing = punch, moving or airborne = flying
  kick. Jump needs a fresh press of up; holding up climbs.
* Thirty blows (`game.blows_per_life`) cost a life and send Mei Lee back to the
  start marker or the last waypoint `p` she came to (`Hero._begin_again`; there is one at the
  Mountain Gate and one in `summit-west`, the only way up to the summit); seals, gates and kept foes stay. Ten
  lives, then game over. `GameState.blows` counts this life's blows.
* Blades turn back `hazards.blade_clearance` tiles before a low ceiling.
* Flame vents rest until a figure (Mei Lee or any awake foe) is over one
  (`Hazards.update_vents`, `GameState.vents_set_off`); it flickers, burns
  `hazards.vent_delay` later for `vent_active`, then rests `vent_rest`.
  The flame knocks down foes as well.
* The boss level is `Game.boss_rooms` (the rooms of the Warden's `persist`
  group): there a foe's `enemies.boss_falls`-th fall (`Enemy.falls`,
  `Foes.knock_down`, blows and flames alike) leaves it `Mode.DEFEATED` for
  good. The Warden (`world/warden.py`) fights in acts: `enemies.warden_acts`, one string
  per act, figures as words of beats (`h`/`l` fireball high/low, `p` pounce, `r` rain).
  While he dances a figure (`Dance.dancing`) blows do not stop him; it ends in `Mode.DAZED`
  (`enemies.warden_open`), when blows count `warden_open_damage` times. His strength is
  shared over the acts (`act_top`): no blow reaches past the end of an act, `warden_mend`
  never past its beginning; an act lost makes him roar (`Mode.ROAR`, blows glance off) and
  drops a charm. A punched high fireball flies back (`Foes.return_fire`) and dazes him.
  Every attack must show itself first and have one clear answer: the owner found a Warden
  with more strength and faster fire "not much fun", so tune the acts, not his strength.
  A pounce goes to Mei Lee's floor through any ledges above it (`WithoutLedges`), so no
  ledge is safe. Turning takes `warden_turn` (`Dance.turning`, 1 to 0) and he can do nothing
  meanwhile; it is drawn front first (`animation.turned_front`), then the body with the
  tail last (figure `warden_turn`). The HUD shows his strength (`Hud._warden_bar`, notched
  per act, gold while dazed) in place of the room count while he is in the room. Between
  figures he crouches (`Mode.DUCK`, `Warden._blow_coming`) for `enemies.warden_duck` under
  a punch or kick, which glances off (`Foes.glances_off`, event "deny"), at most every
  `warden_duck_every`. With Mei Lee behind him within `enemies.warden_hind_reach` he does
  not turn but kicks with the hind legs (`Enemy.action` "hind"): a jump clears it. His hits
  count as `enemies.warden_might` blows each (`Hero.hurt`, `Disc.might`).
* A gate group opens when every room listing it in `unlocks` has no seals and
  no hidden jade left.
* Rooms sharing a `persist` name (`level.realm`; the three summit rooms) keep
  their foes in `GameState.kept`; awake foes follow Mei Lee sideways between
  them as `GameState.arriving` (`Passage.leave`, `followers_arrive`).
  The Warden below `enemies.chariot_call` of its strength calls the chariot
  in from its room, visited or not (`Passage.call_chariot`).
* Crates (`x`) and barrels (`k`) are `level.PROPS`: in `SOLID` until the
  room's `GameState.cleared` set holds them (`RoomView(cleared=...)`).
  `levelcheck` treats them as cleared; `level.FIXED` is the solid that never
  goes away (use it for room edges). Books (`s`), peaches (`f`) and charms
  (`a`) are markers. Every book needs a page in `data/chronicle.txt`.
* Drums (`d`), crumbling ledges (`-`), ice (`i`), icicles (`j`) and lanterns
  (`l`): `blocks.py`, `world/contraptions.py`, `[blocks]` settings, `blockart.py`.
  A new block also needs an entry in `editor/catalogue.py` (a test insists).
* The river (bottom row, 8 rooms from `bothy`, theme `mist` or open air) has no
  foes and no fighting (`Game.peaceful`): the punt only goes left
  (`river.punt_reach`, one mooring `m` per river room), fire searches the hiding
  place she stands at (`h` jade, `n` nothing; they must look alike), and a find
  is held up as a trophy (`Mode.TROPHY`). All jade opens gate `O`, on the path
  from the far left back to the Mountain Gate, whose waypoint `p` becomes the
  place where a new life begins.
* A built program (`level.program_folder`, only when compiled by Nuitka) keeps
  the player's own map in `rooms.txt` next to itself: `--edit` makes it as a
  copy, playing prefers it, and a broken one is reported in a window and left
  alone (`__main__.editable_rooms`, `own_rooms`). Nothing is ever saved in the
  unpacked package data: that folder is temporary.
* The level editor (`editor/`): `Document` holds the map with undo and never
  draws; `Editor` (`window.py`) handles input; canvas, bars, panel and overlays
  are each a `View`. It works on `Draft` copies and writes the file with
  `level.format_rooms`, which round-trips the room file exactly; keep it
  that way when changing the format.

## Ideas for next steps

Ask before starting any of these: joystick support, a high-score table saved
to disk, saving progress through the 50 rooms.
