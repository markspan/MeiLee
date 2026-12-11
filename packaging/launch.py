"""Entry script for the Nuitka build (see ``packaging/build.py``).

Nuitka compiles a script, not ``python -m MeiLee``; this does the same.
"""

from __future__ import annotations

from MeiLee.__main__ import main

if __name__ == "__main__":
    raise SystemExit(main())
