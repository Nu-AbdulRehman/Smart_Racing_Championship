"""Checks the one-way layer rule and the banned shortcuts in graded code.
Scans source files with ast, so nothing is imported or executed."""

import ast
import sys
from pathlib import Path

SOURCE_ROOT = Path(__file__).resolve().parents[1] / "src" / "srace"

LAYER_RANK = {"core": 0, "algorithms": 1, "engine": 2, "ui": 3, "fx": 3}
HEADLESS_LAYERS = {"core", "algorithms", "engine"}
NUMPY_LAYERS = {"fx"}

BANNED_ALGORITHM_MODULES = {"heapq", "bisect", "networkx"}
BANNED_ALGORITHM_CALLS = {"sorted", "sort", "cmp_to_key"}


def layer_of(path: Path, root: Path) -> str:
    return path.relative_to(root).parts[0]


def package_parts(path: Path, root: Path) -> list[str]:
    # Both "pkg/module.py" and "pkg/__init__.py" belong to package "pkg".
    relative = path.relative_to(root.parent)
    return list(relative.parts[:-1])


def imported_modules(path: Path, root: Path) -> list[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    names = []

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                names.append(alias.name)

        if isinstance(node, ast.ImportFrom):
            names.append(absolute_name(path, node, root))

    return names


def absolute_name(path: Path, node: ast.ImportFrom, root: Path) -> str:
    if node.level == 0:
        return node.module or ""

    base = package_parts(path, root)
    base = base[: len(base) - (node.level - 1)]

    if node.module:
        base.append(node.module)

    return ".".join(base)


def called_names(path: Path) -> list[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    names = []

    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            names.append(node.func.id)

        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
            names.append(node.func.attr)

        if isinstance(node, ast.alias):
            names.append(node.name)

    return names


def layer_violations(path: Path, root: Path) -> list[str]:
    layer = layer_of(path, root)
    problems = []

    for module in imported_modules(path, root):
        top = module.split(".")[0]

        if top == "srace":
            target = module.split(".")[1] if "." in module else ""
            is_higher = LAYER_RANK.get(target, 0) > LAYER_RANK[layer]

            if is_higher:
                problems.append(f"{path.name}: {layer} imports {module}")

        elif layer in HEADLESS_LAYERS and top not in sys.stdlib_module_names:
            problems.append(f"{path.name}: {layer} imports non-stdlib {module}")

        elif top == "numpy" and layer not in NUMPY_LAYERS:
            problems.append(f"{path.name}: numpy outside fx")

        elif top == "matplotlib":
            problems.append(f"{path.name}: matplotlib outside experiments")

    return problems


def source_files() -> list[Path]:
    return list(SOURCE_ROOT.rglob("*.py"))


def test_source_tree_exists():
    for layer in LAYER_RANK:
        assert (SOURCE_ROOT / layer / "__init__.py").exists()


def test_layers_import_one_way_only():
    problems = []

    for path in source_files():
        if path.parent != SOURCE_ROOT:
            problems.extend(layer_violations(path, SOURCE_ROOT))

    assert problems == []


def test_algorithms_use_no_library_shortcuts():
    problems = []

    for path in (SOURCE_ROOT / "algorithms").rglob("*.py"):
        for module in imported_modules(path, SOURCE_ROOT):
            if module.split(".")[0] in BANNED_ALGORITHM_MODULES:
                problems.append(f"{path.name}: imports {module}")

        for name in called_names(path):
            if name in BANNED_ALGORITHM_CALLS:
                problems.append(f"{path.name}: uses {name}")

    assert problems == []


def test_checker_catches_bad_imports(tmp_path: Path):
    root = tmp_path / "srace"
    (root / "core").mkdir(parents=True)

    bad_file = root / "core" / "bad.py"
    bad_file.write_text("import pygame\nfrom ..engine import race\n", encoding="utf-8")

    problems = layer_violations(bad_file, root)

    assert len(problems) == 2
