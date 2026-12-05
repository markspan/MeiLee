# Bruce Lee port: context for Claude

Native Python/pygame-ce port of Datasoft's *Bruce Lee* (C64, 1984). Owner:
Mark (GitHub `markspan`). Sister projects: `markspan/Quintic` (same
architecture, read it for conventions), Tir Na Nog remake.

## Ground rules

* State-of-the-art Python: typed, data classes, plain rules, tested. **Never
  transliterate 6502 code.** The disassembly is for learning formats, rules
  and numbers; only the decoders in `tape.py`/`assets.py` mirror formats.
* No original data in the repo (tape, decoded graphics, screenshots of the
  original). Everything is decoded from the user's tape at runtime.
* Every tunable value goes in `config.py` with doc, unit and origin.
* No em-dashes in prose or messages.
* `ruff check .` and `pytest` (headless) before committing;
  `BRUCELEE_TAP=... pytest` also runs the tape tests.
* Graphics improvements come later, on request. Figures are original
  placeholders until sprites are decoded.

## Next steps (in order)

1. Floor rule: find readers of `$4EFA/$4F11/$4F28` (see docs "Floor
   collision") and replace `terrain.py`'s pixel inference.
2. Room handlers at `$4ED1` (docs "Per-room handlers"): lantern-opened
   passages first (they gate progress), then traps; decode the `$43AB`
   stamp format so changes are read from the tape.
3. Fight rules: script a fight in the harness for knock-down states and
   hit rules; kick pose.
4. Ending, extra falls (`$437B/$437F`), room colours, sound.

## Where things stand

See README "Status" and `docs/reverse-engineering.md` "Open questions".
`tools/re/harness.py` boots the original in py65 (F7 starts a game); use it
to measure speeds/arcs and to confirm any decoded format before relying on it.
Useful addresses: touched-cell dispatcher `$2E76` (exits, lanterns,
hazards, traps; see docs), room number `$29`, room draw `$0A8D-$0B22`, room
pointers `$4B41/$4B56`, IRQ vector via `$0408`, symbol fragment at tape
`$8F00+` (animation tables `ARUN*`, `AKICK*` etc. around `$4E36-$5330`).
