import copy
import json
import shutil
from pathlib import Path

import pytest
import yaml
from fastapi.testclient import TestClient

from app.config import load_config
from app.main import create_app
from app.profile import ProfileError, load_profile, read_readme, strip_contact

ROOT = Path(__file__).resolve().parent.parent
SAMPLE = ROOT / "fixtures" / "profile.sample.json"


@pytest.fixture
def raw():
    return json.loads(SAMPLE.read_text(encoding="utf-8"))


def _write(tmp_path, data):
    p = tmp_path / "profile.json"
    p.write_text(json.dumps(data), encoding="utf-8")
    return p


def test_sample_validates_with_expected_shape():
    p = load_profile(SAMPLE)
    assert len(p.experience) == 2
    assert len(p.projects) == 3
    assert p.education and p.skills
    assert all(Path(pr.readme_path).is_file() for pr in p.projects)
    facts = [f for e in (*p.experience, *p.projects) for f in e.facts]
    assert any(not f.result for f in facts), "sample must include facts with no metric"


def test_missing_file_is_clear_error(tmp_path):
    with pytest.raises(ProfileError) as e:
        load_profile(tmp_path / "profile.json")
    assert "profile.json" in str(e.value) and "not found" in str(e.value)


def test_bad_json_names_path(tmp_path):
    p = tmp_path / "profile.json"
    p.write_text("{nope", encoding="utf-8")
    with pytest.raises(ProfileError) as e:
        load_profile(p)
    assert str(p) == e.value.path


def test_missing_required_field_named(tmp_path, raw):
    del raw["basics"]["name"]
    with pytest.raises(ProfileError) as e:
        load_profile(_write(tmp_path, raw))
    assert e.value.field == "basics.name"
    assert "profile.json" in e.value.path


def test_bad_date_names_field(tmp_path, raw):
    raw["experience"][0]["start"] = "June 2024"
    with pytest.raises(ProfileError) as e:
        load_profile(_write(tmp_path, raw))
    assert e.value.field == "experience[0].start"


def test_unknown_field_named(tmp_path, raw):
    raw["basics"]["salary"] = "lots"
    with pytest.raises(ProfileError) as e:
        load_profile(_write(tmp_path, raw))
    assert e.value.field == "basics.salary"


def test_duplicate_fact_id_fails(tmp_path, raw):
    raw["experience"][0]["facts"][1]["id"] = raw["experience"][0]["facts"][0]["id"]
    with pytest.raises(ProfileError, match="duplicate"):
        load_profile(_write(tmp_path, raw))


def test_duplicate_id_across_sections_fails(tmp_path, raw):
    raw["projects"][0]["id"] = raw["experience"][0]["id"]
    with pytest.raises(ProfileError, match="duplicate"):
        load_profile(_write(tmp_path, raw))


def test_fact_id_must_have_entry_prefix(tmp_path, raw):
    raw["experience"][0]["facts"][0]["id"] = "wrong-1"
    with pytest.raises(ProfileError) as e:
        load_profile(_write(tmp_path, raw))
    assert e.value.field == "experience[0].facts[0].id"
    assert "acme-intern-" in str(e.value)


def test_missing_readme_file_names_field(tmp_path, raw):
    raw["projects"][0]["readme_path"] = "projects/missing.md"
    shutil.copytree(SAMPLE.parent / "projects", tmp_path / "projects")
    with pytest.raises(ProfileError) as e:
        load_profile(_write(tmp_path, raw))
    assert e.value.field == "projects[0].readme_path"


def test_strip_contact_removes_everything_contact_like():
    original = load_profile(SAMPLE)
    stripped = strip_contact(original)
    dumped = stripped.model_dump_json()
    raw = json.loads(SAMPLE.read_text(encoding="utf-8"))
    secrets = [raw["basics"]["phone"], raw["basics"]["email"]]
    secrets += [link["url"] for link in raw["basics"]["links"]]
    secrets += [p["repo_url"] for p in raw["projects"]]
    for s in secrets:
        assert s and s not in dumped
    assert "example.com" not in dumped
    assert stripped.basics.name == original.basics.name
    assert original.basics.email, "original must be untouched"


def test_readme_trimmed_to_wanted_sections():
    p = load_profile(SAMPLE)
    text = read_readme(p.projects[0])
    assert text.startswith("# TaskBoard")
    for wanted in ("Overview", "Features", "Stack", "Results"):
        assert f"## {wanted}" in text
    assert "npm install" not in text


def test_readme_aliases_map_to_sections():
    p = load_profile(SAMPLE)
    text = read_readme(p.projects[2])  # uses "About" and "Technologies"
    assert "## Overview" in text and "## Stack" in text
    assert "MIT" not in text


def test_readme_respects_token_limit(tmp_path):
    cfg = load_config()
    big = tmp_path / "big.md"
    big.write_text("# Big\n\n## Overview\n" + "word " * 5000, encoding="utf-8")
    p = load_profile(SAMPLE)
    proj = p.projects[0].model_copy(update={"readme_path": str(big)})
    out = read_readme(proj)
    assert len(out) <= cfg.content.max_readme_tokens * cfg.content.chars_per_token


def test_no_readme_returns_empty():
    p = load_profile(SAMPLE)
    assert read_readme(p.projects[0].model_copy(update={"readme_path": None})) == ""


def _cfg_with_profile(tmp_path, profile_path):
    data = yaml.safe_load((ROOT / "config.yaml").read_text(encoding="utf-8"))
    data = copy.deepcopy(data)
    data["paths"]["profile"] = str(profile_path)
    data["paths"]["profile_schema"] = str(ROOT / "specs/profile.schema.json")
    cfg_file = tmp_path / "config.yaml"
    cfg_file.write_text(yaml.safe_dump(data), encoding="utf-8")
    return load_config(cfg_file)


def test_startup_refuses_invalid_profile(tmp_path, raw, capsys):
    del raw["basics"]["name"]
    cfg = _cfg_with_profile(tmp_path, _write(tmp_path, raw))
    with pytest.raises(SystemExit):
        create_app(cfg)
    err = capsys.readouterr().err
    assert "profile.json" in err and "basics.name" in err


def test_startup_missing_profile_clear_message(tmp_path, capsys):
    cfg = _cfg_with_profile(tmp_path, tmp_path / "profile.json")
    with pytest.raises(SystemExit):
        create_app(cfg)
    assert "not found" in capsys.readouterr().err


def test_startup_ok_with_valid_profile(tmp_path):
    cfg = _cfg_with_profile(tmp_path, SAMPLE)
    client = TestClient(create_app(cfg))
    assert client.get("/health").status_code == 200
    assert client.app.state.profile.basics.name


# ---- F7: optional project status -----------------------------------------------------


@pytest.mark.parametrize("status", ["active", "paused", "complete"])
def test_project_status_is_accepted(tmp_path, raw, status):
    shutil.copytree(SAMPLE.parent / "projects", tmp_path / "projects")
    raw["projects"][0]["status"] = status
    assert load_profile(_write(tmp_path, raw)).projects[0].status == status


def test_project_status_is_optional(tmp_path, raw):
    shutil.copytree(SAMPLE.parent / "projects", tmp_path / "projects")
    assert load_profile(_write(tmp_path, raw)).projects[0].status is None


def test_a_bad_project_status_names_the_field(tmp_path, raw):
    raw["projects"][0]["status"] = "stopped"
    with pytest.raises(ProfileError) as e:
        load_profile(_write(tmp_path, raw))
    assert "status" in str(e.value) or "status" in e.value.field
