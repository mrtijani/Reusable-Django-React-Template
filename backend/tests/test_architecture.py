"""The layering rule is executable, not advisory.

domains/ holds business logic and must stay ignorant of how it is delivered or
what infrastructure backs it. This test is what stops that rule from eroding one
convenient import at a time.
"""

import subprocess
import sys
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parent.parent


def test_import_contracts_hold() -> None:
    # `python -m importlinter.cli lint` is silently a no-op: importlinter has no
    # `__main__.py`, so `-m` just imports the module without invoking any command
    # (exit code 0, no output). The installed console script wired to the actual
    # check is `lint-imports` (importlinter.cli:lint_imports_command).
    result = subprocess.run(
        ["lint-imports"],
        cwd=BACKEND_ROOT,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, (
        "Architectural import contracts are broken.\n\n"
        f"{result.stdout}\n{result.stderr}"
    )
