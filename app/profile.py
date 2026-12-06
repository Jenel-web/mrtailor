"""Profile loading, validation and contact stripping."""

from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path

from jsonschema import Draft202012Validator
from pydantic import ValidationError

from app.config import Config, load_config
from app.models import Profile

__all__ = [
    "PrivacyError",
    "ProfileError",
    "assert_no_contact",
    "load_profile",
    "read_readme",
    "scrub_contact_text",
    "strip_contact",
]

# Sections kept from a README, in this order. docs/PLAN.md T02 list (superset of PIPELINE.md).
_README_SECTIONS = ("overview", "features", "stack", "results", "targeting")
_SECTION_ALIASES = {
    "about": "overview",
    "description": "overview",
    "introduction": "overview",
    "tech stack": "stack",
    "technologies": "stack",
    "built with": "stack",
    "outcomes": "results",
    "impact": "results",
    "target": "targeting",
    "audience": "targeting",
}


class ProfileError(ValueError):
    def __init__(self, path: str | Path, field: str, message: str = ""):
        self.path = str(path)
        self.field = field
        self.message = message
        super().__init__(f"{path}: field '{field}' {message}".rstrip())


def _field(parts) -> str:
    out = ""
    for p in parts:
        out += f"[{p}]" if isinstance(p, int) else (f".{p}" if out else str(p))
    return out or "<root>"


def _all_ids(data: dict) -> list[tuple[str, str, str | None]]:
    """(field path, id, required prefix or None) for every entry and fact."""
    found = []
    for section in ("education", "experience", "projects"):
        for i, entry in enumerate(data.get(section) or []):
            found.append((f"{section}[{i}].id", entry["id"], None))
            for j, fact in enumerate(entry.get("facts") or []):
                found.append((f"{section}[{i}].facts[{j}].id", fact["id"], entry["id"] + "-"))
    return found


def _check_ids(path: Path, data: dict) -> None:
    seen: set[str] = set()
    for field, ident, prefix in _all_ids(data):
        if ident in seen:
            raise ProfileError(path, field, f"duplicate id '{ident}'")
        seen.add(ident)
        if prefix and not ident.startswith(prefix):
            raise ProfileError(path, field, f"fact id '{ident}' must start with '{prefix}'")


def load_profile(path: str | Path, cfg: Config | None = None) -> Profile:
    """Read, validate and type a profile file. Raises ProfileError(path, field)."""
    path = Path(path)
    cfg = cfg or load_config()
    if not path.is_file():
        raise ProfileError(
            path, "<file>", "not found. Copy fixtures/profile.sample.json there and edit it."
        )
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ProfileError(path, f"line {exc.lineno}", f"is not valid JSON ({exc.msg})") from exc
    except OSError as exc:
        raise ProfileError(path, "<file>", f"cannot be read ({exc.strerror})") from exc

    schema = json.loads(cfg.paths.profile_schema.read_text(encoding="utf-8"))
    errors = sorted(
        Draft202012Validator(schema).iter_errors(data), key=lambda e: [str(p) for p in e.path]
    )
    if errors:
        err = errors[0]
        parts = list(err.path)
        if err.validator in ("required", "additionalProperties"):
            parts.append(re.findall(r"'([^']+)'", err.message)[0])
        raise ProfileError(path, _field(parts), err.message)

    _check_ids(path, data)

    base = path.resolve().parent
    for i, proj in enumerate(data.get("projects") or []):
        rel = proj.get("readme_path")
        if rel:
            full = (base / rel).resolve()
            if not full.is_file():
                raise ProfileError(path, f"projects[{i}].readme_path", f"file not found: {rel}")
            proj["readme_path"] = str(full)

    try:
        return Profile.model_validate(data)
    except ValidationError as exc:  # schema and model disagree
        err = exc.errors()[0]
        raise ProfileError(path, _field(err["loc"]), err["msg"]) from exc


def strip_contact(profile: Profile) -> Profile:
    """Copy of the profile with phone, email, links and repo URLs removed."""
    basics = profile.basics.model_copy(update={"phone": None, "email": None, "links": []})
    projects = [p.model_copy(update={"repo_url": None}) for p in profile.projects]
    return profile.model_copy(update={"basics": basics, "projects": projects})


class PrivacyError(ValueError):
    """A prompt about to be sent to the model contains one of the user's contact details."""

    def __init__(self, stage: str, kind: str):
        self.stage = stage
        self.kind = kind
        super().__init__(
            f"Privacy check failed: the '{stage}' prompt contains your {kind}. Nothing was sent. "
            "Remove it from the profile text or README it came from."
        )


_PHONE_RUN = re.compile(r"\+?\d[\d\s().\-/_]{5,}\d")
_ANY_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
_ANY_URL = re.compile(r"(?:https?://|www\.)\S+", re.IGNORECASE)
_REMOVED = "[removed]"


def _link_forms(url: str) -> list[str]:
    """Ways a link may be written: as given, without scheme, without www and trailing slash."""
    u = url.strip().lower()
    bare = re.sub(r"^https?://", "", u).rstrip("/")
    forms = {u.rstrip("/"), bare, re.sub(r"^www\.", "", bare)}
    return [f for f in forms if f]


def _normalize(text: str) -> str:
    """Fold look-alike forms so a contact detail cannot hide: fullwidth characters, zero-width
    and other invisible characters, "[.]" / "(dot)", "[at]" / "(at)" and spaces around "@"."""
    text = unicodedata.normalize("NFKC", text)
    text = "".join(ch for ch in text if unicodedata.category(ch) != "Cf")
    text = re.sub(r"\s*[\[(]\s*dot\s*[\])]\s*|\[\.\]", ".", text, flags=re.IGNORECASE)
    text = re.sub(r"\s*[\[(]\s*at\s*[\])]\s*", "@", text, flags=re.IGNORECASE)
    return re.sub(r"\s*@\s*", "@", text)


def assert_no_contact(text: str, profile: Profile, stage: str = "") -> None:
    """Raise PrivacyError if `text` holds the profile's phone, email or any link (basics links
    and project repo URLs). Run this on every prompt that carries profile content."""
    text = _normalize(text)
    low = text.lower()
    email = (profile.basics.email or "").strip().lower()
    if email and email in low:
        raise PrivacyError(stage, "email address")
    phone = re.sub(r"\D", "", profile.basics.phone or "")
    if len(phone) >= 7:
        for m in _PHONE_RUN.finditer(text):
            if phone in re.sub(r"\D", "", m.group()):
                raise PrivacyError(stage, "phone number")
    urls = [link.url for link in profile.basics.links] + [
        p.repo_url for p in profile.projects if p.repo_url
    ]
    for url in urls:
        if any(form in low for form in _link_forms(url)):
            raise PrivacyError(stage, "link")


def scrub_contact_text(text: str) -> str:
    """Replace any email address or web link in free text (such as a README) with a marker."""
    return _ANY_URL.sub(_REMOVED, _ANY_EMAIL.sub(_REMOVED, text))


def _sections(text: str) -> tuple[str, dict[str, list[str]]]:
    title = ""
    sections: dict[str, list[str]] = {}
    current = "overview"  # text before any heading counts as overview
    for line in text.splitlines():
        m = re.match(r"^(#{1,6})\s+(.*?)\s*$", line)
        if m:
            name = m.group(2).strip().lower()
            if len(m.group(1)) == 1 and not title:
                title = m.group(2).strip()
                current = "overview"
                continue
            current = _SECTION_ALIASES.get(name, name)
            continue
        sections.setdefault(current, []).append(line)
    return title, sections


def read_readme(project, cfg: Config | None = None) -> str:
    """Trimmed README: title plus the useful sections, under the token limit."""
    cfg = cfg or load_config()
    rel = getattr(project, "readme_path", None)
    if not rel:
        return ""
    text = Path(rel).read_text(encoding="utf-8")
    title, sections = _sections(text)
    parts = [f"# {title}"] if title else []
    for name in _README_SECTIONS:
        body = "\n".join(sections.get(name, [])).strip()
        if body:
            parts.append(f"## {name.capitalize()}\n{body}")
    out = scrub_contact_text("\n\n".join(parts))
    limit = int(cfg.content.max_readme_tokens * cfg.content.chars_per_token)
    return out if len(out) <= limit else out[:limit].rstrip()
