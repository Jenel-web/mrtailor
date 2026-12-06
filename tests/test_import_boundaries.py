"""Dependencies point downward only, and only public names are imported."""

import ast
from pathlib import Path

APP = Path(__file__).resolve().parent.parent / "app"

# Higher number = higher layer. A module may import only from strictly lower layers.
LAYERS = {
    "app.config": 0,
    "app.models": 0,
    "app.profile": 1,
    "app.pipeline.coverage": 1,
    "app.llm": 1,
    "app.runs": 1,
    "app.pipeline.parse_jd": 2,
    "app.pipeline.rank": 2,
    "app.pipeline.validate": 2,
    "app.pipeline.render": 2,
    "app.pipeline.skills": 2,
    "app.pipeline.rewrite": 3,  # calls validate() itself
    "app.pipeline.summary": 3,  # calls validate() itself
    "app.pipeline.orchestrator": 4,
    "app.review": 4,
    "app.review.session": 4,
    "app.review.export": 3,  # pure helpers; the session imports them
    "app.cli": 5,
    "app.web": 5,
    "app.web.routes_run": 7,
    "app.web.routes_review": 7,
    "app.web.routes_ui": 7,
    "app.web.service": 6,
    "app.web.errors": 5,
    "app.web.review_view": 5,
    "app.main": 8,
}
PACKAGE_INITS = {"app", "app.pipeline"}  # empty packages, exempt


def _layer(name):
    """Layer of the longest known module prefix of `name`, or None."""
    parts = name.split(".")
    for i in range(len(parts), 0, -1):
        prefix = ".".join(parts[:i])
        if prefix in LAYERS:
            return LAYERS[prefix]
    return None


def check_source(module, source):
    """Return a list of violations for one module's source text."""
    problems = []
    me = LAYERS[module]
    for node in ast.walk(ast.parse(source)):
        targets = []
        if isinstance(node, ast.Import):
            targets = [(a.name, []) for a in node.names]
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            targets = [(node.module, [a.name for a in node.names])]
        for target, names in targets:
            if not target.startswith("app"):
                continue
            if any(p.startswith("_") for p in target.split(".")):
                problems.append(f"{module} imports private module {target}")
            for n in names:
                if n.startswith("_"):
                    problems.append(f"{module} imports private name {target}.{n}")
            if target in PACKAGE_INITS:
                continue
            other = _layer(target)
            if other is None:
                problems.append(f"{module} imports unmapped module {target}")
            elif other >= me and not (target == module or target.startswith(module + ".")):
                problems.append(f"{module} (layer {me}) imports {target} (layer {other})")
    return problems


def _module_name(path):
    rel = path.relative_to(APP.parent).with_suffix("")
    parts = list(rel.parts)
    if parts[-1] == "__init__":
        parts.pop()
    return ".".join(parts)


def test_every_app_module_is_mapped_and_clean():
    problems = []
    for path in sorted(APP.rglob("*.py")):
        module = _module_name(path)
        if module in PACKAGE_INITS:
            continue
        assert module in LAYERS, f"{module} missing from LAYERS in this test"
        problems += check_source(module, path.read_text(encoding="utf-8"))
    assert not problems, "\n".join(problems)


def test_checker_catches_upward_import():
    assert check_source("app.config", "from app.llm import LLMClient")
    assert check_source("app.pipeline.rank", "import app.pipeline.orchestrator")
    assert check_source("app.pipeline.rank", "from app.pipeline.rewrite import rewrite")


def test_checker_catches_private_names():
    assert check_source("app.main", "from app.config import _Section")
    assert check_source("app.main", "from app.config._x import y")


def test_checker_allows_downward_public_import():
    assert not check_source("app.pipeline.rank", "from app.config import Config")
