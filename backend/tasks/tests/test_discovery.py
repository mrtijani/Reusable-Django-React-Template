"""Regression test for task autodiscovery.

Guards against the class of bug where a new tasks/*.py module is added but
never gets imported (and therefore its @shared_task functions never register
with the Celery app). Prior to the fix, config/celery.py called
app.autodiscover_tasks(["tasks"], related_name="demo"), which only ever
looked for a submodule literally named "demo" — any other module was
silently never discovered.

config/celery.py now calls app.autodiscover_tasks(...) with its `packages`
argument as a callable and the default force=False. That makes discovery
lazy by design: Celery only runs it when something actually imports the
app's "default modules", which normally happens once, at worker/beat/celery-
CLI startup (see celery.loaders.base.BaseLoader.import_default_modules and
its callers). Neither `import config.celery` nor merely accessing
`app.tasks` triggers it — `app.tasks` only calls `app.finalize()`, which
evaluates pending `@shared_task` decorators, not autodiscovery. So this test
calls `app.loader.import_default_modules()` itself, exactly reproducing what
a real worker/beat process does on boot, before asserting anything is
registered. Without that call this test would pass vacuously (nothing
registered by autodiscovery, but also nothing asserted as missing) — see the
regression proof in the Task 8 report for what an unpatched/broken config
does once that call is made honestly.

Deliberately important: this test does NOT import the tasks/*.py submodules
itself. @shared_task registers into Celery's process-wide "pending shared
tasks" list the moment its module is imported, by *any* code, and that list
gets attached to app.tasks as soon as app.tasks is finalized — regardless of
whether config.celery's own autodiscovery step is what triggered the import.
If this test imported tasks.<module> directly to find its @shared_task
functions, it would cause those functions to become registered itself, and
the test would pass even with a broken autodiscovery config — a false
negative that defeats the point of the test.

Instead, task names are extracted with static AST parsing (no import), and
only the explicit `app.loader.import_default_modules()` call below (mirroring
real worker/beat startup) is allowed to populate app.tasks.
"""

import ast
import pkgutil
from pathlib import Path

import tasks as tasks_package
from config.celery import app


def _explicit_task_name(call: ast.Call) -> str | None:
    for keyword in call.keywords:
        if (
            keyword.arg == "name"
            and isinstance(keyword.value, ast.Constant)
            and isinstance(keyword.value.value, str)
        ):
            return keyword.value.value
    return None


def _extract_shared_task_names(source: str, module_dotted_name: str) -> list[str]:
    """Statically find every @shared_task-decorated function in `source` and
    return the Celery task name it registers under (the explicit name= kwarg
    if given, otherwise Celery's default "<module>.<function>")."""
    tree = ast.parse(source)
    names = []
    for node in ast.walk(tree):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        for decorator in node.decorator_list:
            call = decorator if isinstance(decorator, ast.Call) else None
            target = call.func if call is not None else decorator
            target_name = getattr(target, "id", None) or getattr(target, "attr", None)
            if target_name != "shared_task":
                continue
            explicit_name = _explicit_task_name(call) if call is not None else None
            names.append(explicit_name or f"{module_dotted_name}.{node.name}")
    return names


def _iter_task_module_source_files() -> list[tuple[str, Path]]:
    package_dir = Path(tasks_package.__file__).parent
    result = []
    for module_info in pkgutil.iter_modules([str(package_dir)]):
        if module_info.name == "tests" or module_info.ispkg:
            continue
        result.append((f"tasks.{module_info.name}", package_dir / f"{module_info.name}.py"))
    return result


def test_every_shared_task_in_every_tasks_submodule_is_registered() -> None:
    module_files = _iter_task_module_source_files()

    # Sanity check: if this ever comes back empty, the test would trivially
    # "pass" without checking anything.
    assert module_files, "expected at least one module under tasks/"

    discovered_task_names: set[str] = set()
    for dotted_name, source_path in module_files:
        source = source_path.read_text(encoding="utf-8")
        discovered_task_names.update(_extract_shared_task_names(source, dotted_name))

    assert discovered_task_names, "expected at least one @shared_task in tasks/"

    # Autodiscovery is registered lazily (packages=callable, force=False) so
    # that importing config.celery never eagerly imports tasks/. Reproduce
    # what a real worker/beat process does at startup to actually trigger it.
    app.loader.import_default_modules()

    for task_name in discovered_task_names:
        assert task_name in app.tasks, (
            f"{task_name!r} was found in a tasks/ submodule via @shared_task "
            f"but is not registered in app.tasks — autodiscovery missed it"
        )
