"""Format and lint everything: uv run python tools/format.py [--check]

The git hook and the agents' after-edit hooks run this same script.
"""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STYLUA_2_7_0 = (
    "git+https://github.com/JohnnyMorganz/StyLua@5b8e3eb3b415b312bab9d185a05b7deffc859c9f"
)
STYLUA = ["uvx", "--from", STYLUA_2_7_0, "stylua"]
RUFF = [sys.executable, "-m", "ruff"]
PYTHON = ["src", "tests", "tools"]
LUA = ["mod", "src"]

CHECK = [
    [*RUFF, "format", "--check", *PYTHON],
    [*RUFF, "check", *PYTHON],
    [*STYLUA, "--check", *LUA],
]
FIX = [
    [*RUFF, "check", "--fix", "--quiet", *PYTHON],
    [*RUFF, "format", "--quiet", *PYTHON],
    [*STYLUA, *LUA],
    [*STYLUA, *LUA],  # StyLua needs a second pass to settle long calls
]


def main() -> int:
    commands = CHECK if "--check" in sys.argv[1:] else FIX
    results = [subprocess.run(command, cwd=ROOT).returncode for command in commands]
    return int(any(results))


if __name__ == "__main__":
    sys.exit(main())
