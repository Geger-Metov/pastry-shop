"""The notifier is a separate service: it must not import code from the core (package `app`)."""

import ast
from pathlib import Path

SOURCE = Path(__file__).resolve().parent.parent / "src" / "notifier"
FORBIDDEN = "app"


def imported_modules(source: str) -> set[str]:
    """The full names of all modules that the source code imports."""
    modules: set[str] = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            modules.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            modules.add(node.module)
    return modules


def imports_the_core(source: str) -> bool:
    return any(m == FORBIDDEN or m.startswith(f"{FORBIDDEN}.") for m in imported_modules(source))


def test_the_check_detects_imports_of_the_core() -> None:
    # without this test the check below could be broken and still pass
    assert imports_the_core("from app.domain.lead import Lead")
    assert imports_the_core("import app")
    assert imports_the_core("import app.outbox.topology as topology")
    assert imports_the_core("def f() -> None:\n    from app.core.config import Settings")


def test_the_check_ignores_everything_else() -> None:
    assert not imports_the_core("from notifier.config import get_settings")
    assert not imports_the_core("from application.x import y")  # only the exact name `app`
    assert not imports_the_core("import appdirs")
    assert not imports_the_core("# from app.core import x\nname = 'import app'")
    assert not imports_the_core("from . import sibling")  # relative import: inside the notifier


def test_there_are_source_files_to_check() -> None:
    assert list(SOURCE.rglob("*.py")), f"no source files found in {SOURCE}"


def test_notifier_does_not_import_the_core() -> None:
    offenders = [
        path.relative_to(SOURCE).as_posix()
        for path in SOURCE.rglob("*.py")
        if imports_the_core(path.read_text(encoding="utf-8"))
    ]

    assert not offenders, f"these files import the core: {offenders}"
