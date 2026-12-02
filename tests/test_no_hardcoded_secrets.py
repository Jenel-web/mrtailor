"""No model names or API keys in code. They live in config.yaml and env vars."""

import re
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
CODE = [*ROOT.glob("app/**/*.py"), *ROOT.glob("app/templates/*"), *ROOT.glob("app/static/*")]

KEY_PATTERNS = [
    re.compile(r"AIza[0-9A-Za-z_\-]{20,}"),
    re.compile(r"(?i)(api[_-]?key|secret|token)\s*=\s*['\"][^'\"]{8,}['\"]"),
]


def _model_names():
    cfg = yaml.safe_load((ROOT / "config.yaml").read_text(encoding="utf-8"))
    names = {v for k, v in cfg["llm"].items() if k.startswith("model_")}
    return names | {"gemini-"}


def test_code_files_exist():
    assert any(p.suffix == ".py" for p in CODE)


def test_no_model_names_in_code():
    hits = [
        f"{p.relative_to(ROOT)}: {name}"
        for p in CODE
        if p.is_file()
        for name in _model_names()
        if name in p.read_text(encoding="utf-8")
    ]
    assert not hits, hits


def test_no_api_keys_in_code_or_config():
    files = [*CODE, ROOT / "config.yaml"]
    hits = [
        f"{p.relative_to(ROOT)}: {pat.pattern}"
        for p in files
        if p.is_file()
        for pat in KEY_PATTERNS
        if pat.search(p.read_text(encoding="utf-8"))
    ]
    assert not hits, hits
