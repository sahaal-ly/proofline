"""A module may use another module's service and dependencies, not its internals."""

import ast
from pathlib import Path

APP = Path(__file__).resolve().parents[2] / "app"
MODULES = {p.name for p in APP.iterdir() if p.is_dir() and p.name not in {"core", "__pycache__"}}
PUBLIC = {"service", "dependencies", "schemas"}


def test_modules_do_not_import_each_others_internals() -> None:
    violations = []
    for module in MODULES:
        for path in (APP / module).rglob("*.py"):
            for node in ast.walk(ast.parse(path.read_text())):
                if not isinstance(node, ast.ImportFrom) or not node.module:
                    continue
                parts = node.module.split(".")
                if len(parts) < 2 or parts[0] != "app" or parts[1] not in MODULES - {module}:
                    continue
                names = parts[2:3] or [a.name for a in node.names]
                violations += [f"{path.name}: {node.module} {n}" for n in names if n not in PUBLIC]
    assert violations == []
