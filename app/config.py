"""Typed, frozen configuration loaded from config.yaml."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

DEFAULT_CONFIG_PATH = Path(__file__).resolve().parent.parent / "config.yaml"

__all__ = ["Config", "ConfigError", "load_config"]


class ConfigError(ValueError):
    """Raised when config.yaml is missing, unreadable, or has a bad key."""

    def __init__(self, key: str, problem: str):
        self.key = key
        super().__init__(f"config key '{key}': {problem}")


class _Section(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class LLMConfig(_Section):
    api_key_env: str = Field(min_length=1)
    model_fast: str = Field(min_length=1)
    model_strong: str = Field(min_length=1)
    temperature: float = Field(ge=0, le=2)
    timeout_seconds: float = Field(gt=0)
    max_retries: int = Field(ge=0)
    timeout_retries: int = Field(ge=0)
    backoff_seconds: float = Field(ge=0)
    stage_models: dict[str, Literal["fast", "strong"]]


class PageConfig(_Section):
    width_in: float = Field(gt=0)
    height_in: float = Field(gt=0)
    margin_in: float = Field(ge=0)
    font_family: str = Field(min_length=1)
    font_fallback: str = Field(min_length=1)
    name_pt: float = Field(gt=0)
    body_pt: float = Field(gt=0)
    line_height: float = Field(gt=0)
    section_gap_pt: float = Field(ge=0)
    rule_pt: float = Field(gt=0)
    bullet_indent_in: float = Field(ge=0)
    name_line_height: float = Field(gt=0)
    tight_gap_pt: float = Field(ge=0)
    small_gap_pt: float = Field(ge=0)
    date_gap_pt: float = Field(ge=0)


class FitConfig(_Section):
    fill_min: float = Field(gt=0, le=1)
    fill_max: float = Field(gt=0, le=1)
    spacing_min_pt: float = Field(ge=0)
    spacing_max_pt: float = Field(ge=0)
    spacing_default_pt: float = Field(ge=0)
    max_iterations: int = Field(ge=1)

    @model_validator(mode="after")
    def _ranges(self) -> FitConfig:
        if self.fill_min > self.fill_max:
            raise ValueError("fill_min must be <= fill_max")
        if self.spacing_min_pt > self.spacing_max_pt:
            raise ValueError("spacing_min_pt must be <= spacing_max_pt")
        if not self.spacing_min_pt <= self.spacing_default_pt <= self.spacing_max_pt:
            raise ValueError("spacing_default_pt must be within the spacing range")
        return self


class ContentConfig(_Section):
    bullets_per_entry_min: int = Field(ge=1)
    bullets_per_entry_max: int = Field(ge=1)
    max_bullet_chars: int = Field(ge=1)
    max_bold_phrases_per_bullet: int = Field(ge=0)
    max_summary_chars: int = Field(ge=1)
    max_summary_lines: int = Field(ge=1)
    max_readme_tokens: int = Field(ge=1)
    chars_per_token: float = Field(gt=0)
    placeholder: str = Field(min_length=1)

    @model_validator(mode="after")
    def _ranges(self) -> ContentConfig:
        if self.bullets_per_entry_min > self.bullets_per_entry_max:
            raise ValueError("bullets_per_entry_min must be <= bullets_per_entry_max")
        return self


class ValidationConfig(_Section):
    ignore_terms: tuple[str, ...]
    technique_patterns: tuple[str, ...]
    irregular_past_verbs: tuple[str, ...]
    non_verb_starts: tuple[str, ...]
    first_person_words: tuple[str, ...]
    method_words: tuple[str, ...]
    filler_words: tuple[str, ...]
    quantity_words: tuple[str, ...]
    tool_intro_words: tuple[str, ...]
    summary_banned_words: tuple[str, ...]
    banned_phrases: tuple[str, ...]
    banned_verbs: tuple[str, ...]
    verb_max_uses: int = Field(ge=1)
    max_commas: int = Field(ge=0)
    max_ands: int = Field(ge=0)
    max_by: int = Field(ge=0)
    garbled_phrases: tuple[str, ...]
    verb_evidence: dict[str, tuple[str, ...]]
    summary_generic_words: tuple[str, ...]


class CoverageConfig(_Section):
    required_weight: float = Field(gt=0)
    preferred_weight: float = Field(ge=0)
    weak_ratio: float = Field(ge=0, le=1)
    weak_required_ratio: float = Field(ge=0, le=1)


class SelectionConfig(_Section):
    min_entry_score: float = Field(ge=0, le=1)
    min_fact_score: float = Field(ge=0, le=1)
    max_entries: dict[Literal["experience", "projects"], int]
    top_entries: int = Field(ge=0)
    lower_entry_bullets: int = Field(ge=1)
    education_max_bullets: int = Field(ge=0)
    reserve_entries: int = Field(ge=0)
    repeat_skill_penalty: float = Field(ge=0)
    partial_match_weight: float = Field(ge=0, le=1)
    impact_order: tuple[str, ...]
    token_match_weight: float = Field(ge=0, le=1)
    min_entries: dict[Literal["education", "experience", "projects"], int]

    @model_validator(mode="after")
    def _limits(self) -> SelectionConfig:
        if any(n < 0 for n in self.max_entries.values()):
            raise ValueError("max_entries values must be >= 0")
        if any(n < 0 for n in self.min_entries.values()):
            raise ValueError("min_entries values must be >= 0")
        if set(self.min_entries) != {"education", "experience", "projects"}:
            raise ValueError("min_entries needs education, experience and projects")
        return self


class SkillsConfig(_Section):
    generic_tech: tuple[str, ...]
    languages: tuple[str, ...]
    ambiguous_languages: tuple[str, ...]
    keyword_weight: float = Field(ge=0)
    responsibility_weight: float = Field(ge=0)


class PathsConfig(_Section):
    profile: Path
    profile_schema: Path
    projects_dir: Path
    output_dir: Path
    runs_dir: Path
    exports_dir: Path
    recorded_dir: Path


class ExportConfig(_Section):
    file_pattern: str = Field(min_length=1)
    draft_suffix: str
    fallback_name: str = Field(min_length=1)
    max_name_chars: int = Field(gt=0)


class WebConfig(_Section):
    preview_debounce_seconds: float = Field(ge=0)
    max_jd_chars: int = Field(gt=0)
    progress_poll_ms: int = Field(gt=0)


class Config(_Section):
    llm: LLMConfig
    page: PageConfig
    fit: FitConfig
    content: ContentConfig
    validation: ValidationConfig
    coverage: CoverageConfig
    selection: SelectionConfig
    skills: SkillsConfig
    paths: PathsConfig
    export: ExportConfig
    web: WebConfig
    role_focus: dict[str, str]


def _key(loc: tuple[Any, ...]) -> str:
    return ".".join(str(p) for p in loc) or "<root>"


def load_config(path: str | Path | None = None) -> Config:
    """Load config.yaml (default: repo root) into a frozen Config.

    Raises ConfigError naming the offending key. Relative paths resolve
    against the folder holding the config file.
    """
    cfg_path = Path(path) if path is not None else DEFAULT_CONFIG_PATH
    try:
        raw = yaml.safe_load(cfg_path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise ConfigError(str(cfg_path), f"cannot read file ({exc.strerror})") from exc
    except yaml.YAMLError as exc:
        raise ConfigError(str(cfg_path), f"invalid YAML ({exc})") from exc
    if not isinstance(raw, dict):
        raise ConfigError("<root>", "must be a mapping")

    try:
        cfg = Config.model_validate(raw)
    except ValidationError as exc:
        err = exc.errors()[0]
        raise ConfigError(_key(err["loc"]), err["msg"]) from exc

    base = cfg_path.resolve().parent
    resolved = {
        name: (base / value).resolve() if not value.is_absolute() else value
        for name, value in cfg.paths
    }
    return cfg.model_copy(update={"paths": PathsConfig(**resolved)})
