"""Regression test for task autodiscovery.

Guards against the class of bug where a new tasks/*.py module is added but
never gets imported (and therefore its @shared_task functions never register
with the Celery app). Prior to the fix, config/celery.py called
app.autodiscover_tasks(["tasks"], related_name="demo"), which only ever
looked for a submodule literally named "demo" — any other module was
silently never discovered.

Deliberately important: this test does NOT import the tasks/*.py submodules
itself. @shared_task registers into Celery's process-wide "pending shared
tasks" list the moment its module is imported, by *any* code, and that list
gets attached to app.tasks as soon as app.tasks is finalized — regardless of
whether config.celery's own autodiscovery step is what triggered the import.
If this test imported tasks.<module> directly to find its @shared_task
functions, it would cause those functions to become registered itself, and
the test would pass even with the broken `related_name="demo"` autodiscovery
config — a false negative that defeats the point of the test.

Instead, task names are extracted with static AST parsing (no import), and
only `config.celery`'s own import (which is what other test modules already
trigger) is allowed to populate app.tasks.
"""

import ast
import pkgutil
from pathlib import Path

import tasks as tasks_package
from config.celery import app


def _explicit_task_name(call: ast.Call) -> str | None:
    for keyword in call.keywords:
        if keyword.arg == "name" and isinstance(keyword.value, ast.Constant):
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

    for task_name in discovered_task_names:
        assert task_name in app.tasks, (
            f"{task_name!r} was found in a tasks/ submodule via @shared_task "
            f"but is not registered in app.tasks — autodiscovery missed it"
        )
