"""The layering, kept by a test rather than by memory.

Read from the source, not from what happens to be imported, so an import inside
a function counts too. When one of these fails, the usual fix is to move the
shared piece down a layer, not to add an entry here.
"""

import ast
from pathlib import Path

import pytest

APP = Path(__file__).resolve().parents[1] / "app"

# Each layer, and the layers it may import.
LAYERS = {
    "main": {"api", "ai", "rag"},
    "api": {"services", "ai", "rag", "schemas", "models", "core"},
    "services": {"ai", "rag", "schemas", "models", "core"},
    "ai": {"schemas", "core"},
    "rag": {"models", "core"},
    "schemas": {"core"},
    "models": {"core"},
    "core": set(),
}

# The same for the packages inside services. ask, theses and evaluation answer
# different questions about the same data and never call each other.
SERVICES = {
    "common": set(),
    "graph": {"common"},
    "documents": {"common", "graph"},
    "signals": {"common", "graph", "documents"},
    "ask": {"common", "graph"},
    "theses": {"common", "graph"},
    "evaluation": {"common", "graph", "signals"},
    "reports": {"common", "documents", "theses", "evaluation"},
}

# A library, and the only place besides main.py that may know it.
LIBRARIES = {
    "anthropic": "ai/providers",
    "fastapi": "api",
}


def imported_modules(path: Path) -> set[str]:
    modules: set[str] = set()

    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            modules.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            # Relative imports would slip past every rule below.
            assert node.level == 0, f"{path} imports relatively"
            modules.add(node.module or "")

    return modules


def imports() -> list[tuple[str, str]]:
    """(file inside app, module it imports) for the whole application."""

    return [
        (path.relative_to(APP).as_posix(), module)
        for path in sorted(APP.rglob("*.py"))
        for module in sorted(imported_modules(path))
    ]


def app_target(module: str) -> list[str] | None:
    """The path of an imported app module, or None for anything else."""

    parts = module.split(".")
    return parts[2:] if parts[:2] == ["backend", "app"] else None


def layer_of(file: str) -> str:
    return file.split("/")[0].removesuffix(".py")


def test_each_layer_imports_only_the_layers_below_it() -> None:
    wrong = [
        f"{file} imports {module}"
        for file, module in imports()
        if (target := app_target(module))
        and target[0] != layer_of(file)
        and target[0] not in LAYERS.get(layer_of(file), set())
    ]

    assert wrong == []


def test_each_service_package_imports_only_the_ones_below_it() -> None:
    wrong = [
        f"{file} imports {module}"
        for file, module in imports()
        if file.startswith("services/")
        and file.count("/") == 2
        and (target := app_target(module))
        and target[0] == "services"
        and target[1] != file.split("/")[1]
        and target[1] not in SERVICES[file.split("/")[1]]
    ]

    assert wrong == []


def test_every_service_belongs_to_a_package() -> None:
    packages = {path.name for path in (APP / "services").iterdir() if path.is_dir()}

    assert packages - {"__pycache__"} == set(SERVICES)
    assert [path.name for path in (APP / "services").glob("*.py")] == ["__init__.py"]


@pytest.mark.parametrize("library", LIBRARIES)
def test_a_library_is_known_in_one_place(library: str) -> None:
    home = LIBRARIES[library]
    wrong = [
        file
        for file, module in imports()
        if module.split(".")[0] == library
        and not file.startswith(home)
        and file != "main.py"
    ]

    assert wrong == []


def test_the_application_never_imports_its_scripts_or_tests() -> None:
    wrong = [
        f"{file} imports {module}"
        for file, module in imports()
        if module.startswith(("backend.scripts", "backend.tests"))
    ]

    assert wrong == []
