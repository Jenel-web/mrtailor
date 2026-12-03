from pathlib import Path

import pytest
import yaml
from pydantic import ValidationError

from app.config import ConfigError, load_config

ROOT = Path(__file__).resolve().parent.parent


def _write(tmp_path, mutate=None):
    data = yaml.safe_load((ROOT / "config.yaml").read_text(encoding="utf-8"))
    if mutate:
        mutate(data)
    p = tmp_path / "config.yaml"
    p.write_text(yaml.safe_dump(data), encoding="utf-8")
    return p


def test_default_config_loads_with_expected_values():
    cfg = load_config()
    assert cfg.page.body_pt == 10.5
    assert cfg.page.name_pt == 20
    assert cfg.page.margin_in == 0.75
    assert cfg.fit.fill_min == 0.95
    assert cfg.fit.spacing_min_pt == 2 and cfg.fit.spacing_max_pt == 6
    assert cfg.content.max_bullet_chars == 200
    assert cfg.llm.model_fast and cfg.llm.model_strong


def test_config_is_frozen():
    cfg = load_config()
    with pytest.raises(ValidationError):
        cfg.page.body_pt = 12  # type: ignore[misc]
    with pytest.raises(ValidationError):
        cfg.page = None  # type: ignore[misc]


def test_paths_resolve_against_config_folder(tmp_path):
    p = _write(tmp_path)
    cfg = load_config(p)
    assert cfg.paths.profile == (tmp_path / "data/profile.json").resolve()
    assert cfg.paths.runs_dir.is_absolute()


def test_missing_key_names_the_key(tmp_path):
    p = _write(tmp_path, lambda d: d["page"].pop("body_pt"))
    with pytest.raises(ConfigError) as e:
        load_config(p)
    assert "page.body_pt" in str(e.value)


def test_missing_section_names_the_section(tmp_path):
    p = _write(tmp_path, lambda d: d.pop("fit"))
    with pytest.raises(ConfigError, match="fit"):
        load_config(p)


def test_invalid_value_names_the_key(tmp_path):
    p = _write(tmp_path, lambda d: d["fit"].update(fill_min=1.5))
    with pytest.raises(ConfigError, match="fit.fill_min"):
        load_config(p)


def test_unknown_key_rejected(tmp_path):
    p = _write(tmp_path, lambda d: d["page"].update(colour="red"))
    with pytest.raises(ConfigError, match="page.colour"):
        load_config(p)


def test_inverted_range_rejected(tmp_path):
    p = _write(tmp_path, lambda d: d["fit"].update(spacing_min_pt=9))
    with pytest.raises(ConfigError, match="spacing_min_pt"):
        load_config(p)


def test_missing_file(tmp_path):
    with pytest.raises(ConfigError):
        load_config(tmp_path / "nope.yaml")


def test_missing_validation_section_names_the_section(tmp_path):
    p = _write(tmp_path, lambda d: d.pop("validation"))
    with pytest.raises(ConfigError, match="validation"):
        load_config(p)
