"""The layering rule is executable, not advisory.

domains/ holds business logic and must stay ignorant of how it is delivered or
what infrastructure backs it. This test is what stops that rule from eroding one
convenient import at a time.
"""

import ast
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


# Django's request/delivery layer (django.http, django.shortcuts, django.views,
# django.urls, django.template) plus rest_framework, must never be imported from
# domains/. domains/ IS allowed to import plain `django` (e.g. `django.db` for
# the ORM, since Phase 2 puts domain models at domains/<name>/models.py) — only
# the delivery-facing subpackages are off limits.
FORBIDDEN_MODULE_PREFIXES = (
    "django.http",
    "django.shortcuts",
    "django.views",
    "django.urls",
    "django.template",
    "rest_framework",
)

DOMAINS_ROOT = BACKEND_ROOT / "domains"


def _is_forbidden(module_name: str) -> bool:
    return any(
        module_name == prefix or module_name.startswith(prefix + ".")
        for prefix in FORBIDDEN_MODULE_PREFIXES
    )


def test_domains_do_not_import_django_request_layer() -> None:
    """domains/ must stay free of Django's request/delivery layer.

    import-linter (see test_import_contracts_hold above) cannot express this
    rule directly: it rejects `django.http` as a forbidden module with
    "subpackages of external packages are not valid", because import-linter's
    "forbidden" contract type only understands first-party subpackages, not
    subpackages of external/third-party packages. So import-linter is left
    enforcing only the coarser, first-party layers (api, tasks, integrations),
    and this test picks up exactly the gap: the Django request/delivery layer
    specifically (django.http, django.shortcuts, django.views, django.urls,
    django.template) and rest_framework, without blocking domains/ from using
    the Django ORM (plain `django.db` etc.), which Phase 2 domain models need.

    Implemented via `ast` parsing (not substring search) so that the word
    "django" appearing in a docstring/comment doesn't false-positive, and so
    that aliased imports (`import django.http as h`) don't false-negative.
    """
    violations: list[str] = []

    for path in sorted(DOMAINS_ROOT.rglob("*.py")):
        source = path.read_text(encoding="utf-8")
        tree = ast.parse(source, filename=str(path))

        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    if _is_forbidden(alias.name):
                        violations.append(
                            f"{path.relative_to(BACKEND_ROOT)}:{node.lineno}: "
                            f"imports forbidden module '{alias.name}'"
                        )
            elif isinstance(node, ast.ImportFrom):
                # Relative imports (`from . import x`) have module=None; they
                # cannot refer to django/rest_framework, so skip them.
                if node.module is not None and _is_forbidden(node.module):
                    violations.append(
                        f"{path.relative_to(BACKEND_ROOT)}:{node.lineno}: "
                        f"imports forbidden module '{node.module}'"
                    )

    assert not violations, (
        "domains/ must not import Django's request/delivery layer or "
        "rest_framework (the ORM and other plain `django.*` imports remain "
        "allowed). Offending import(s):\n\n" + "\n".join(violations)
    )
