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
  `MeiLee/data/chronicle.txt` (one per book), figures in `figures.py`,
  crates, barrels, lecterns and treasures in `props.py`,
  scenery in `scenery.py`, `vistas.py` and `interiors.py`, the scroll script's letters in `script.py`,
  sounds in `audio.py`, music in `music.py` (composed by code from seeded
  motifs; new tunes come from changing a style, never from existing music).
  No downloaded fonts, images or sounds.
* The package is `MeiLee` (as the owner asked, not PEP 8 lowercase); the
  game is "The Adventures of Mei Lee", the hero "Mei Lee" in prose.
* Every tunable value goes in `config.py` with doc and unit.
* Rules stay free of pygame (`world.py`, `routes.py`, `items.py`, `physics.py`,
  `level.py`, `animation.py`), so they are tested headless.
* No em-dashes in prose or messages.
* `ruff check .` and `pytest` before committing. After editing rooms,
  `python -m MeiLee.levelcheck` must still say "finishable" and "every
  spike pit can be jumped" (it plays a real jump over each pit up to four
  tiles wide, from both sides: low ceilings and nets beside a pit fail it),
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
  (`render.py`, `scenery.py`, `raster.Canvas(detail=...)`).
* The world is 42 rooms on an 8 x 6 grid (`level.layout`). When adding or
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
  draw function in `figures.py` (capsules, ellipses, polygons per material,
  back to front, with layers) -> `raster.Canvas.to_surface` (6x
  supersampled, 4 tones per material, contact shadows between layers two or
  more apart, coloured outline). Check sprite and scenery changes by rendering
  them and looking at the picture, not just by running tests.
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
  with `kind="fire"`). Its long body (`figures.dragon_spine`, `DRAGON_*`)
  wraps the dancer and drags on the floor behind; it is costume only, not part of the hit box.
* `%` nets and `~` vines parse to `Tile.LADDER` (`level.CLIMB_LOOKS` keeps
  the look); room settings `bricks`, `grass`, `backdrop` are `Room.style`
  (`level.STYLE_KEYS`; the editor cycles them with F6, F7, F8). Close
  backdrops (vistas: great-temple, bamboo, waterfall, rice-terraces, river,
  city-wall, lake-pavilion) are painters in `vistas.VISTAS`, drawn on the
  land layer of open-air themes with colours tinted by `vistas._tinted`; a
  new one is a painter there plus its name in `level.BACKDROPS`. A
  `vistas.Vista` names where water falls or lies, and `ambience` animates
  it (`Cascade`, `Ripples`). Colours live in `palette.py`.
* Caves and halls have scenes too (`interiors.CAVES`, `interiors.HALLS`, one
  per inside room; names in `level.CAVE_BACKDROPS`/`HALL_BACKDROPS`;
  `level.backdrops_for(theme)` says what suits a theme). Painters use a `Brush`
  in units and return an `Interior` whose lamps, steam, sparks and water
  `ambience._inside` moves. Never paint what looks playable: no ladders, no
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
  kick a standing barrel at Mei Lee (`_kick_barrel`, `enemies.kick_every`)
  or hop over the crate, barrel, step, gap or spikes in the way when a hop
  played out on the sealed view lands safely, down off a crate or ledge
  only when Mei Lee is not above (`_hop`, `_hop_landing`,
  `enemies.hop_*`). The chariot smashes crates and bowls barrels on ahead.
* Off Mei Lee's floor, Crows, Golems, archers and the Warden plan a route to
  it (`world._follow_route`, `routes.Planner` on the sealed view, moves per
  kind from `world._moves`): walk, kick barrels aside, climb (Crows), hop and
  step down `enemies.hop_drop` (hoppers), leap and drop (Golems). Hops,
  leaps, drops and climbs are played out with the real physics (no grazing
  spikes); on her floor the kind's own think takes over. Planning is spread
  over ticks (`enemies.route_work`) and kept per room state (`_build_views`
  makes new planners). Foes wait out a vent that is set off (`_vent_hot`), hop, leap
  or back away from a blade coming at them (`_dodge_blade`). New moves for a
  kind go in `routes.Moves` and `_take_step`, never in the planner alone.
* Fire is edge-triggered: standing = punch, moving or airborne = flying
  kick. Jump needs a fresh press of up; holding up climbs.
* Thirty blows (`game.blows_per_life`) cost a life and send Mei Lee back to the
  start marker (`Game._begin_again`); seals, gates and kept foes stay. Ten
  lives, then game over. `GameState.blows` counts this life's blows.
* Blades turn back `hazards.blade_clearance` tiles before a low ceiling.
* Flame vents rest until a figure (Mei Lee or any awake foe) is over one
  (`Game._update_vents`, `GameState.vents_set_off`); it flickers, burns
  `hazards.vent_delay` later for `vent_active`, then rests `vent_rest`.
  The flame knocks down foes as well.
* A gate group opens when every room listing it in `unlocks` has no seals.
* Rooms sharing a `persist` name (`level.realm`; the three summit rooms) keep
  their foes in `GameState.kept`; awake foes follow Mei Lee sideways between
  them as `GameState.arriving` (`Game._leave_room`, `_followers_arrive`).
  The Warden below `enemies.chariot_call` of its strength calls the chariot
  in from its room, visited or not (`_call_chariot`).
* Crates (`x`) and barrels (`k`) are `level.PROPS`: in `SOLID` until the
  room's `GameState.cleared` set holds them (`RoomView(cleared=...)`).
  `levelcheck` treats them as cleared; `level.FIXED` is the solid that never
  goes away (use it for room edges). Books (`s`), peaches (`f`) and charms
  (`a`) are markers. Every book needs a page in `data/chronicle.txt`.
* A built program (`level.program_folder`, only when compiled by Nuitka) keeps
  the player's own map in `rooms.txt` next to itself: `--edit` makes it as a
  copy, playing prefers it, and a broken one is reported in a window and left
  alone (`__main__.editable_rooms`, `own_rooms`). Nothing is ever saved in the
  unpacked package data: that folder is temporary.
* The level editor works on `Draft` copies and writes the file with
  `level.format_rooms`, which round-trips the room file exactly; keep it
  that way when changing the format.

## Ideas for next steps

Ask before starting any of these: joystick support, a high-score table saved
to disk, saving progress through the 42 rooms.
