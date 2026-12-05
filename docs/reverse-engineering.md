# Reverse-engineering notes

What is known about the cassette version (Datasoft, 1984, C64), how it was
established, and what is still open. Addresses are the *relocated* ones
the running game uses, unless marked "tape".

## Tape

| Part | Format | Contents |
|---|---|---|
| KERNAL file `BRUCE LEE` | ROM loader | BASIC stub `SYS 2061`; the header block holds the turbo IRQ handler at `$0351` |
| main turbo file | 1 bit per pulse, >500 cycles = 1, LSB first | 174 pages: `$08-$A4`, `$C0`, `$C1`, `$CF`, `$E0-$E4`, `$EF-$F5`, `$FE`, `$FF` |
| `BRUCE-E000` turbo file | same bits, different framing | 19 pages at `$E000` (music and sound driver; jump table at `$E000`) |

Main file framing: sync (`$80` in a sliding register), `$AA $55`, then
`page, 256 bytes, sum` per block, sum = page + data mod 256. The loader's
state machine lives in the BCC offset at `$0365`; a page of `$F0` starts the
loading screen at `$E000` while loading continues under interrupts.

`BRUCE-E000` framing: `$AA`, name length, name, six header bytes, header sum,
then 256 data bytes and a running checksum per block. The six header bytes
(`00 DF 00 F2 00 13`) end with the block count; the load address `$E000`
comes from the name (the loader at `$FE00` installs itself as the LOAD
vector at `$02A7`).

The tail of the tape after `BRUCE-E000` is noise. The original turbo loader,
left running, stores garbage over pages `$1B $21 $45 $6F $80 $82`; the
Python decoder stops at the file ends and keeps the good pages.

## Start-up

The code at `$C000` (tape) is padded with `$80 xx` two-byte NOPs. It moves
`$0900-$A4FF` down to `$0400-$9FFF`, stores `RTS` at `$0080`, sets vectors,
and jumps to `$0400`. Cold start then expands the four charsets, sets the IRQ
to `$10FA` (which jumps through `$0408`) and enters the title. F7 starts a
game.

## Video

VIC bank 2 (`$DD00 = 1`): screen `$8C00`, sprite pointers `$8FF8`.
Multicolour text. Raster IRQs split the screen; the handler chain uses
`$0408` as its vector and a line table at `$47E2`.

## Character sets

| Packed (src) | Unpacked | Used by |
|---|---|---|
| `$9000` | `$A000-$A7FF` | rooms 0-9 (`$D018 = $38`) |
| `$9400` | `$A800-$AFFF` | rooms 10-17, 19 (`$3A`) |
| `$9800` | `$B000-$B7FF` | room 18 (`$3C`) |
| `$9C00` | `$B800-$BFFF` | title |

Expander at `$487F`: 128 packed characters of 8 bytes; bytes 0-3 become the
upper half-cell (each row doubled) at char `n`, bytes 4-7 the lower half at
`n + $80`. Verified against the running game: identical except characters
134, 147, 148, 177 and 231 (sets 0 and 1), which the game rewrites while
running; likely animated cells (lanterns? doors?), a lead for terrain work.

## Rooms

Draw routine `$0A8D` (room number in `$29`). Pointers: low `$4B41,X`, high
`$4B56,X` (21 entries; entry 20 repeats 19). Output starts at `$8C78` (text
row 3), 40 x 11 double-height cells: char `v` above, `v | $80` below.

Stream: `$80` end; `$81-$FF` literal count `n & $7F`; `$00-$7F` repeat the
next byte `n` times, where 0 means 256 (the loop is DEX/BNE). Value bit 7:
colour RAM `$F8` for both halves (multicolour, colour 0), otherwise the
default `$0E`. All 20 rooms decode to exactly 440 cells; verified against the
original's screen memory (`tools/re/verify.py`).

`$0153-$0166` (20 bytes per room, copied from the pointer table at `$4AB5`)
feeds the raster IRQ: `$0153-$0155` go to `$D021-$D023` at the top of the
playfield and the chain reads further entries per band. The records overlap
in memory. Meaning of the remaining bytes and the band lines: **open**.

## Sprites

Frame builder `$2706` / `$268D`, double-buffered into `$8180-$833F`
(pointers alternate between two sets). 210 images; tables indexed by image
number: pointer `$59BD`/`$5A8F`, rows `$5B61`, colour `$5C33`, width flag
`$5CBF`. Narrow: rows + 1 bytes, one per sprite row. Wide: 2 bytes per row.
Sprites are hi-res and X-expanded. A figure is two overlaid sprites: pose
`p` = images `p` (sprite 0) and `p + 1` (sprite 1), each in its own colour.
Current pose per actor: `$4F5B,X`.

### Actors and animation states

Three actors share one numbering of animation states (`$4F58,X`); the pose
drawn is `state + base`. Sprite layers per actor: `$275A,X` and `$275D,X`.

| Actor | X | Base | Sprites | Colours |
|---|---|---|---|---|
| player | 0 | -1 | 0 + 1 | yellow, black |
| Yamo | 1 | 69 | 2 + 3 | green, black |
| Ninja | 2 | 139 | 4 only | black |

States seen: 0 entering, 1/3 stand left/right, 5/7 punch left/right, 9 jump,
15+17 walk left, 19+21 walk right, 31/33 jump, 39+41 leap, 43+45 Yamo
waiting off-screen, 49+51 Ninja strike, 67 duck, 69 climb (down 0.62 px a
frame).

Room 0, idle player: the Ninja enters after 16 frames at the right edge of
the upper ledge, walks left at about 1.2 px a frame, climbs down and strikes
alternating 49/51. The Yamo enters after 424 frames, also from the right.

Measured (player, `tools/re`): stand 2; run right 18/20 and left 14/16, 3
frames each, about 84 px/s; jump 8, 30, 32 (12 px hop); leap 38, 40 (about
48 px, 11 px high); punch 6 for 12 frames; duck 66. Kick, climb and the
enemies' poses: open.

## What actors touch: dispatcher `$2E76`

`$2E5B` reads the three cells beside an actor and dispatches on the
character (low 7 bits):

| Characters | Handler | Meaning |
|---|---|---|
| 2, 3, 4, 5 | `$2F29-$2F7B` | exits, only when the actor is at a screen edge (`$30D1`: x < 16, x > 161, y > 197 or y < 49) |
| 19, 20, 49 | `$2EF1` | lanterns, player only; 125 points (`$3172`, A = `$7D`) |
| 15, 64, 84-90, 113-124; 102 from room 10 | `$3048` | hazards: the player is knocked down (`$406A`), an enemy is removed; never in room 18 |
| 96 | `$3068` | trap trigger: arms one of three slots `$4FEB-$4FF3` and marks the cell's colour RAM `$FD` |
| 98 | `$3109` | sets actor state `$17` (23) when moving; meaning open |
| 45, 46 in room 16 | `$2FD3` | at y >= 160: special (extra fall via `$28`); open |

Exit tables, 20 entries each, per exit character 2-5: destination room
`$4B6B $4B7F $4B93 $4BA7`, entry x (2-pixel units) `$4C0B $4C33 $4C5B $4C83`,
entry y (screen lines) `$4C1F $4C47 $4C6F $4C97`.

Lantern lists: pointer per room at `$4CEF`; entries `flag, replacement,
column, row + 2`, ended by bit 7. 90 lanterns in all, every one on a lantern
character. Remaining per room in zero page `$2A + room`. When a room's count
reaches zero, room-specific code changes cells (opens passages): rooms 3
(`$36F8`), 6 (`$362F`, `$3997`), 9 (`$3BD2`), 15 (`$3F22`), 16 (`$3F4D`),
writing characters with `$17FA` (A = char, X = row, Y = column).

Falls (lives): `$28`. Extra fall thresholds: next at `$437F`, step `$437B`
(3 bytes each); score bytes `$41-$43`. Exact number base still open.

## Per-room handlers

Word table at `$4ED1`, one routine per room, run during play: traps, moving
objects and the passages that open when a room's lanterns are gone. Room 0's
is a bare `RTS`.

| Room | Handler | Room | Handler |
|---|---|---|---|
| 0 | `$362E` | 10 | `$3B9E` |
| 1 | `$3665` | 11 | `$3C7C` |
| 2 | `$3692` | 12 | `$3CAC` |
| 3 | `$36EE` | 13 | `$3E38` |
| 4 | `$374C` | 14 | `$3E68` |
| 5 | `$3897` | 15 | `$3EB8` |
| 6 | `$3996` | 16 | `$3ED2` |
| 7 | `$39AF` | 17 | `$3F47` |
| 8 | `$3AC0` | 18 | `$3F5D` |
| 9 | `$3B9E`?, see note | 19 | `$3CC8` |

Note: the table read from `$4ED1` is offset by one entry relative to the
room-count checks found in the code (e.g. the room 15 check `LDA $39` sits in
`$3ED2+`); confirm the index base with the harness before relying on it.
Shared progress counters `$4EA4-$4EA6` are decremented by several rooms'
scripts and tested by others: they carry "passage opened" state between
rooms.

Cells are changed with `$17FA`: A = object number, X = row, Y = column. The
object number indexes a stamp table at `$43AB` (two bytes per object); stamp
format: open. Making the scripts fire in the harness needs a proper room
entry (through an exit), not the shortcut at `$0A65`: with the shortcut only
room 6 changed a cell.

## Floor collision

`$5313` reads the three cells under an actor's outline and, for each glyph
byte, ANDs it with the actor's outline masks (`$CAE0`, `$CB00`, `$CB20`).
Non-zero results are recorded by nibble (two multicolour pixels) in tables
`$4EFA`, `$4F11`, `$4F28`. Which nibble values count as standing ground is
decided by the code that reads those tables. Readers from `$5465` OR
together the entries for every nibble containing a given pair: `%01`
(`$5465`), `%10` (`$54BB`), `%11` (`$5555`), results counted in
`$4F49-$4F4B`. Tried and rejected: "floor = `%01` under the feet, climb =
`%10`" (finds almost no ledges in room 0 and marks backgrounds climbable).
The meaning of each class must come from the code that consumes
`$4F49-$4F4B` and the per-row tables, not from guessing.

## Symbols

A fragment of the assembler's symbol table survives at `$8F00+` (tape):
entries `lo, hi, $80|len, name`. Names include animation tables for running,
kicking, leaping, jumping, climbing, ducking and falling (`ARUN*`, `AKICK*`,
`ALEAP*`, `AJUMP*`, `ACLIMB*`, `BDUCK*`, `ADOWN*`), the Yamo's kicks
(`YKICK*`), and sprite plotting tables (`PLTBLL/H`, `PLSIZE`, `PLCLR`,
`IMGL/H`) around `$4B10-$5330`. Starting point for sprite decoding.

## Input

Keyboard scanned both ways through CIA 1 (`$13B6`); joystick in port 1 for
player 1.

## Open questions (next steps)

1. **Poses**: kick, falling and knock-down states; enemy behaviour beyond
   room 0 (entry points per room, climbing decisions, hit rules).
2. **Terrain**: which character codes are floor, climbable and lanterns. The
   port infers terrain from pixels until this is decoded.
3. **Lantern events**: port the five room scripts (cells opened when a
   room's lanterns are gone); read their operands from the image.
4. **Traps** (char 96, three slots), char 98, room 16 special, enemy AI
   beyond room 0, the ending, extra falls, room colours.
5. **Colour bands**: meaning of the 20-byte records.
6. Measure speeds and jump arcs by scripting the joystick in the harness.
