"""The layering rule is executable, not advisory.

domains/ holds business logic and must stay ignorant of how it is delivered or
what infrastructure backs it. This test is what stops that rule from eroding one
convenient import at a time.
"""

import ast
import shutil
import subprocess
import textwrap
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
        f"Architectural import contracts are broken.\n\n{result.stdout}\n{result.stderr}"
    )


# Django's request/delivery layer (django.http, django.shortcuts, django.views,
# django.urls, django.template) plus rest_framework, must never be imported from
# domains/. domains/ IS allowed to import plain `django` (e.g. `django.db` for
# the ORM, since Phase 2 puts domain models at domains/<name>/models.py) — only
# the delivery-facing subpackages are off limits.
#
# The vendor-SDK entries below implement AGENTS.md's provider boundary rule:
# business logic imports provider *interfaces* (domains/<name>/ports.py), never
# a concrete provider. django.core.mail and smtplib are how mail actually
# leaves; jwt and rest_framework_simplejwt are how sessions are actually
# represented. Both are delivery and infrastructure concerns, and both have to
# stay swappable without editing a domain module.
FORBIDDEN_MODULE_PREFIXES = (
    "django.http",
    "django.shortcuts",
    "django.views",
    "django.urls",
    "django.template",
    "django.core.mail",
    "rest_framework",
    "rest_framework_simplejwt",
    "jwt",
    "smtplib",
    "httpx",
)

DOMAINS_ROOT = BACKEND_ROOT / "domains"


def _is_forbidden(module_name: str) -> bool:
    return any(
        module_name == prefix or module_name.startswith(prefix + ".")
        for prefix in FORBIDDEN_MODULE_PREFIXES
    )


def scan_for_forbidden_imports(root: Path) -> list[str]:
    """Return one description per forbidden import found beneath `root`.

    Extracted from the test body so the checker itself can be exercised against
    a fixture tree containing a known violation. Phase 1's lesson was that a
    tool which runs and exits 0 is not the same as a tool that checked
    anything; this is the seam that lets us prove which one this is.

    Implemented via `ast` parsing (not substring search) so that the word
    "django" appearing in a docstring/comment doesn't false-positive, and so
    that aliased imports (`import django.http as h`) don't false-negative.
    """
    violations: list[str] = []

    for path in sorted(root.rglob("*.py")):
        source = path.read_text(encoding="utf-8")
        tree = ast.parse(source, filename=str(path))

        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    if _is_forbidden(alias.name):
                        violations.append(
                            f"{path.name}:{node.lineno}: imports forbidden module '{alias.name}'"
                        )
            elif isinstance(node, ast.ImportFrom):
                # Relative imports (`from . import x`) have module=None; they
                # cannot refer to an external package, so skip them.
                if node.module is None:
                    continue
                if _is_forbidden(node.module):
                    violations.append(
                        f"{path.name}:{node.lineno}: imports forbidden module '{node.module}'"
                    )
                    continue
                # `from django.core import mail` never has "django.core.mail" as
                # node.module — module is the parent ("django.core") and "mail"
                # is only a NAME in node.names. Checking node.module alone misses
                # this form entirely, so also check module+alias for each name,
                # which is the effective fully-qualified module being imported.
                for alias in node.names:
                    qualified = f"{node.module}.{alias.name}"
                    if _is_forbidden(qualified):
                        violations.append(
                            f"{path.name}:{node.lineno}: imports forbidden module '{qualified}'"
                        )

    return violations


def test_domains_do_not_import_delivery_or_vendor_sdks() -> None:
    """domains/ must stay free of Django's request layer and of vendor SDKs.

    import-linter (see test_import_contracts_hold above) cannot express the
    subpackage half of this rule: it rejects `django.http` and
    `django.core.mail` as forbidden modules with "subpackages of external
    packages are not valid", because its "forbidden" contract type only
    understands first-party subpackages. So import-linter enforces the coarser,
    top-level prohibitions (api, tasks, integrations, rest_framework,
    rest_framework_simplejwt, jwt, celery) and this test picks up exactly the
    gap.
    """
    violations = scan_for_forbidden_imports(DOMAINS_ROOT)

    assert not violations, (
        "domains/ must not import Django's request/delivery layer, "
        "rest_framework, or a vendor SDK (the ORM and other plain `django.*` "
        "imports remain allowed). Business logic imports the port declared in "
        "domains/<name>/ports.py; the provider lives in integrations/. "
        "Offending import(s):\n\n" + "\n".join(violations)
    )


def test_the_forbidden_import_scan_detects_a_real_violation(tmp_path: Path) -> None:
    """Prove the scanner bites, using a fixture tree rather than the real one.

    Without this, `test_domains_do_not_import_delivery_or_vendor_sdks` passing
    is equally consistent with the scanner being correct and with it silently
    scanning nothing.
    """
    (tmp_path / "clean.py").write_text("from django.db import models\n", encoding="utf-8")
    (tmp_path / "violating.py").write_text(
        textwrap.dedent(
            """
            import smtplib
            import httpx
            import rest_framework_simplejwt.tokens as tokens
            from django.core.mail import send_mail
            """
        ).lstrip(),
        encoding="utf-8",
    )

    violations = scan_for_forbidden_imports(tmp_path)

    assert len(violations) == 4, violations
    assert any("smtplib" in v for v in violations)
    assert any("httpx" in v for v in violations)
    assert any("rest_framework_simplejwt" in v for v in violations)
    assert any("django.core.mail" in v for v in violations)
    assert all("clean.py" not in v for v in violations), (
        "django.db is the domain's own ORM and must not be flagged"
    )


def test_the_forbidden_import_scan_catches_the_from_parent_import_child_form(
    tmp_path: Path,
) -> None:
    """`from django.core import mail` must be caught, not just `from django.core.mail import x`.

    For `from django.core import mail`, ast.ImportFrom.module is "django.core"
    and "mail" is only a NAME in node.names — never a dotted string on its own.
    A checker that only ever tests node.module against FORBIDDEN_MODULE_PREFIXES
    misses this entirely: `_is_forbidden("django.core")` is False since only
    "django.core.mail" (not all of "django.core") is forbidden. This was a real
    hole: a domain module could `from django.core import mail; mail.send_mail(...)`
    and both the AST scan and import-linter stayed silent.
    """
    (tmp_path / "violating.py").write_text(
        "from django.core import mail\n",
        encoding="utf-8",
    )

    violations = scan_for_forbidden_imports(tmp_path)

    assert len(violations) == 1, violations
    assert "django.core.mail" in violations[0]


def test_the_forbidden_import_scan_does_not_over_forbid_legal_from_imports(
    tmp_path: Path,
) -> None:
    """Fixing the `from parent import child` hole must not forbid all of `django.core`
    or `django.db`, or a real domain would break.

    `domains/accounts/models.py` depends on `from django.db import models` for
    the ORM, and `django.core.exceptions` is a normal, allowed Django import —
    only `django.core.mail` is forbidden, not all of `django.core`.
    """
    (tmp_path / "clean.py").write_text(
        textwrap.dedent(
            """
            from django.db import models
            from django.core import exceptions
            """
        ).lstrip(),
        encoding="utf-8",
    )

    violations = scan_for_forbidden_imports(tmp_path)

    assert not violations, violations


def test_the_import_contract_actually_fails_on_a_violation() -> None:
    """Prove `lint-imports` bites too, by planting a violation and removing it.

    The file is written into domains/ because import-linter's contracts are
    declared against the real root packages and cannot be redirected at a
    fixture directory. It is removed in a finally block; if this test ever
    leaves `_boundary_probe.py` behind, delete it — it is not source.
    """
    probe = DOMAINS_ROOT / "_boundary_probe.py"
    probe.write_text("import rest_framework_simplejwt\n", encoding="utf-8")
    try:
        result = subprocess.run(
            ["lint-imports"],
            cwd=BACKEND_ROOT,
            capture_output=True,
            text=True,
        )
    finally:
        probe.unlink(missing_ok=True)
        shutil.rmtree(DOMAINS_ROOT / "__pycache__", ignore_errors=True)

    assert result.returncode != 0, (
        "lint-imports reported success while domains/ imported a vendor SDK. "
        "The contract in backend/pyproject.toml is not covering what it claims "
        f"to.\n\n{result.stdout}\n{result.stderr}"
    )
    # A non-zero exit is not proof lint-imports caught THIS violation — it is
    # equally consistent with a config error, a missing package, or a typo in
    # pyproject.toml. Assert the planted module is actually named in the
    # output, so a broken contract can't hide behind an unrelated failure.
    combined_output = result.stdout + result.stderr
    assert "rest_framework_simplejwt" in combined_output, (
        "lint-imports failed, but not for the planted violation — the offending "
        "module name never appears in its output, so this failure may be "
        f"unrelated to the contract under test.\n\n{combined_output}"
    )


def test_the_import_contract_actually_fails_on_an_httpx_violation() -> None:
    """Prove `lint-imports` also bites on httpx, the provider boundary's HTTP client.

    httpx is the Paystack adapter's transport (added next task); it must stay
    confined to integrations/, never imported directly from domains/. Mirrors
    test_the_import_contract_actually_fails_on_a_violation above.
    """
    probe = DOMAINS_ROOT / "_httpx_probe.py"
    probe.write_text("import httpx\n", encoding="utf-8")
    try:
        result = subprocess.run(
            ["lint-imports"],
            cwd=BACKEND_ROOT,
            capture_output=True,
            text=True,
        )
    finally:
        probe.unlink(missing_ok=True)
        shutil.rmtree(DOMAINS_ROOT / "__pycache__", ignore_errors=True)

    assert result.returncode != 0, (
        "lint-imports reported success while domains/ imported httpx. "
        "The contract in backend/pyproject.toml is not covering what it claims "
        f"to.\n\n{result.stdout}\n{result.stderr}"
    )
    combined_output = result.stdout + result.stderr
    assert "httpx" in combined_output, (
        "lint-imports failed, but not for the planted violation — the offending "
        "module name never appears in its output, so this failure may be "
        f"unrelated to the contract under test.\n\n{combined_output}"
    )
