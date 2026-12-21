"""Try a program made by ``packaging/build.py``: does it really start?

Run from the project folder after a build, or name the program::

    python packaging/check.py [dist/MeiLee.exe]

``--help`` alone proves little, since it never loads the graphics. So this
also starts the game and the level editor for a few seconds, without a
window or sound, and looks whether the editor put ``rooms.txt`` next to the
program, and whether a Mac app carries the game's version. The GitHub
workflow runs it before it uploads anything.
"""

from __future__ import annotations

import os
import plistlib
import signal
import subprocess
import sys
import tempfile
from pathlib import Path

from build import DIST, version

PLAY_TIME = 20.0                 # how long the game and the editor must keep running (s)
PATIENCE = 180.0                 # longest wait for a command that should end by itself (s)


def built_program() -> Path:
    """What ``packaging/build.py`` leaves in ``dist`` on this platform."""
    if sys.platform == "darwin":
        return DIST / "MeiLee.app" / "Contents" / "MacOS" / "MeiLeeApp"
    return DIST / ("MeiLee.exe" if sys.platform == "win32" else "MeiLee")


def home_of(program: Path) -> Path:
    """The folder the player sees the program in (around the bundle on a Mac)."""
    bundle = next((parent for parent in program.parents if parent.suffix == ".app"), program)
    return bundle.parent


def check_version(program: Path) -> None:
    """A Mac app must show the version of ``pyproject.toml`` in its information window."""
    info = program.parent.parent / "Info.plist"
    if not info.exists():                                            # not a Mac app
        return
    shown = plistlib.loads(info.read_bytes()).get("CFBundleShortVersionString")
    if shown != version():
        raise SystemExit(f"the app says it is version {shown}, not {version()}")
    print("version:", shown)


def stop(process: subprocess.Popen[bytes]) -> None:
    """End the program and everything it started (a one-file program runs as two processes)."""
    if sys.platform == "win32":
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(process.pid)], capture_output=True, check=False)
    else:
        os.killpg(process.pid, signal.SIGKILL)


def run(program: Path, arguments: list[str], keeps_running: bool) -> None:
    """Start the program; it must end well by itself, or else still be running after :data:`PLAY_TIME`."""
    print("trying:", program.name, *arguments, flush=True)
    quiet = dict(os.environ, SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy")
    process = subprocess.Popen([str(program), *arguments], env=quiet, stdout=subprocess.PIPE,
                               stderr=subprocess.STDOUT, start_new_session=sys.platform != "win32")
    try:
        output, _ = process.communicate(timeout=PLAY_TIME if keeps_running else PATIENCE)
        ended = True
    except subprocess.TimeoutExpired:
        stop(process)
        output, _ = process.communicate()
        ended = False
    if ended == keeps_running or (ended and process.returncode != 0):
        what = f"ended with code {process.returncode}" if ended else "did not end"
        raise SystemExit(f"{program.name} {' '.join(arguments)} {what}:\n{output.decode(errors='replace')}")


def main() -> None:
    program = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else built_program()
    if not program.exists():
        raise SystemExit(f"there is no program at {program}")
    own_map = home_of(program) / "rooms.txt"
    if own_map.exists():
        raise SystemExit(f"{own_map} is in the way: move your own map elsewhere first")
    check_version(program)
    run(program, ["--help"], keeps_running=False)
    with tempfile.TemporaryDirectory() as folder:
        settings = Path(folder) / "settings.toml"
        run(program, ["--write-config", str(settings)], keeps_running=False)
        if not settings.stat().st_size:
            raise SystemExit("--write-config wrote nothing")
    run(program, [], keeps_running=True)
    try:
        run(program, ["--edit"], keeps_running=True)
        if not own_map.exists():
            raise SystemExit(f"the editor did not make {own_map}")
    finally:
        own_map.unlink(missing_ok=True)
    print(f"{program.name} starts, plays and edits")


if __name__ == "__main__":
    main()
