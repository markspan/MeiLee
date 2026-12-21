"""Build a standalone Mei Lee with Nuitka, the same way on every platform.

Run from the project folder, with Nuitka, numpy and pygame-ce installed::

    python packaging/build.py

Windows gets ``dist/MeiLee.exe`` (one file); macOS gets ``dist/MeiLee.app``.
The GitHub workflow ``.github/workflows/build.yml`` runs this script.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"
NAME = "MeiLee"
PRODUCT = "The Adventures of Mei Lee"
# The executable inside the macOS bundle. It sits next to the package's data
# folder MeiLee, and macOS ignores case, so it must not be called MeiLee.
MAC_EXECUTABLE = "MeiLeeApp"


def version() -> str:
    """The version in pyproject.toml."""
    with (ROOT / "pyproject.toml").open("rb") as file:
        return str(tomllib.load(file)["project"]["version"])


def icon_options(folder: Path) -> list[str]:
    """Draw the game's icon into ``folder`` and tell Nuitka to use it."""
    sys.path.insert(0, str(ROOT))
    from MeiLee.icon import icns_file, ico_file, paint_icon, png  # drawn by the game's own code

    option, name, data = {
        "win32": ("--windows-icon-from-ico", "icon.ico", ico_file),
        "darwin": ("--macos-app-icon", "icon.icns", icns_file),
    }.get(sys.platform, ("--linux-icon", "icon.png", lambda: png(paint_icon(256))))
    path = folder / name
    path.write_bytes(data())
    return [f"{option}={path}"]


def nuitka_command(output_dir: Path) -> list[str]:
    """The Nuitka command line for this platform."""
    command = [
        sys.executable, "-m", "nuitka", str(ROOT / "packaging" / "launch.py"),
        "--mode=app",  # one file; an app bundle on macOS
        "--include-package=MeiLee",
        "--include-package-data=MeiLee",  # rooms, story and chronicle
        "--nofollow-import-to=pytest,tests",
        f"--output-dir={output_dir}",
        f"--output-filename={MAC_EXECUTABLE if sys.platform == 'darwin' else NAME}",
        f"--product-name={PRODUCT}",
        f"--product-version={version()}",
        f"--file-version={version()}",
        "--assume-yes-for-downloads",
        *icon_options(output_dir),
    ]
    if sys.platform == "win32":
        command += ["--msvc=latest", "--windows-console-mode=attach"]
    elif sys.platform == "darwin":
        # The version macOS shows; it does not look at --product-version.
        command += [f"--macos-app-name={PRODUCT}", "--macos-app-mode=gui", f"--macos-app-version={version()}"]
    return command


def main() -> None:
    """Build in a temporary folder, then move the program into ``dist``.

    Nuitka's scratch folders stay out of the project, where OneDrive or a
    virus scanner can lock them and make the clean-up fail.
    """
    work = Path(tempfile.mkdtemp(prefix="meilee-nuitka-"))
    try:
        environment = dict(os.environ, PYTHONPATH=str(ROOT))
        subprocess.run(nuitka_command(work), check=True, env=environment)
        if sys.platform == "darwin":
            found = list(work.glob("*.app"))
            target = DIST / f"{NAME}.app"
        else:
            found = list(work.glob(NAME + (".exe" if sys.platform == "win32" else "")))
            target = DIST / (found[0].name if found else NAME)
        if len(found) != 1:
            raise SystemExit(f"expected one program in {work}, found {found}")
        DIST.mkdir(exist_ok=True)
        if target.is_dir():
            shutil.rmtree(target)
        elif target.exists():
            target.unlink()
        shutil.move(str(found[0]), str(target))
        print(f"built {target}")
    finally:
        shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    main()
