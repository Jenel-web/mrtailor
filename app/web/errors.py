"""Typed, user-readable errors for the web layer (T19).

`describe_error` turns any exception raised by a run into an `ErrorInfo`: a stable `code`, a
`message` saying what failed, a `what_to_do` line, the stage, and the pasted JD so nothing is lost.
Known failures (Gemini, Chromium, profile, privacy check) get their own text. Anything else gets a
generic message: the exception text and traceback never reach a response (they go to the server
log and the run folder's `error.json`).
"""

from __future__ import annotations

import logging
from typing import Any

from pydantic import BaseModel

from app.llm import LLMBadResponse, LLMError, LLMNoKey, LLMUnavailable, RecordingNotFound
from app.pipeline.orchestrator import StageError
from app.profile import PrivacyError, ProfileError

__all__ = ["ErrorInfo", "describe_error"]

log = logging.getLogger(__name__)

ERROR_FILE = "error.json"


class ErrorInfo(BaseModel):
    code: str
    stage: str
    message: str
    what_to_do: str
    retryable: bool
    jd_text: str
    run_id: str = ""

    def public(self) -> dict[str, Any]:
        return self.model_dump()


def _cause_chain(exc: BaseException) -> list[BaseException]:
    chain: list[BaseException] = []
    seen: set[int] = set()
    cur: BaseException | None = exc
    while cur is not None and id(cur) not in seen:
        seen.add(id(cur))
        chain.append(cur)
        cur = getattr(cur, "cause", None) or cur.__cause__
    return chain


def _is_playwright(exc: BaseException) -> bool:
    return type(exc).__module__.split(".")[0] == "playwright"


def describe_error(exc: BaseException, jd_text: str, run_id: str = "") -> ErrorInfo:
    stage = exc.stage if isinstance(exc, StageError) else ""
    chain = _cause_chain(exc)

    def info(code: str, message: str, what: str, retryable: bool) -> ErrorInfo:
        return ErrorInfo(
            code=code,
            stage=stage,
            message=message,
            what_to_do=what,
            retryable=retryable,
            jd_text=jd_text,
            run_id=run_id,
        )

    for e in chain:
        if isinstance(e, PrivacyError):
            return info(
                "PRIVACY_BLOCKED",
                "A personal contact detail was found in text that would be sent to Gemini, "
                "so nothing was sent.",
                "Remove the phone number, email or link from your profile facts or project "
                "README, then try again.",
                False,
            )
        if isinstance(e, ProfileError):
            return info(
                "PROFILE_INVALID",
                f"Your profile could not be used: {e}",
                "Fix that field in data/profile.json and try again. Your job description is kept.",
                False,
            )
        if isinstance(e, LLMNoKey):
            return info(
                "LLM_NO_KEY",
                "No Gemini API key is set.",
                "Put GEMINI_API_KEY in the .env file next to config.yaml (or set it as an "
                "environment variable), restart the app, and try again.",
                False,
            )
        if isinstance(e, LLMUnavailable):
            return info(
                "LLM_UNAVAILABLE",
                "Gemini did not answer in time (timeout, rate limit or busy servers) "
                "after several tries.",
                "Wait a minute and press Generate again. Your job description is kept.",
                True,
            )
        if isinstance(e, LLMBadResponse):
            return info(
                "LLM_BAD_RESPONSE",
                "Gemini answered, but not in a form the app could use.",
                "Try again. If it keeps happening, shorten the job description.",
                True,
            )
        if isinstance(e, RecordingNotFound | LLMError):
            return info(
                "LLM_ERROR",
                "The language-model step failed.",
                "Try again. Your job description is kept.",
                True,
            )
        if _is_playwright(e):
            return info(
                "RENDER_FAILED",
                "The browser that draws the PDF (Chromium) failed.",
                "Run 'python -m playwright install chromium', close other heavy programs, "
                "and try again.",
                True,
            )

    log.error("Unclassified run failure in stage %r", stage, exc_info=exc)
    return info(
        "INTERNAL",
        "Something unexpected went wrong"
        + (f" in the '{stage}' step." if stage else "."),
        "Try again. Your job description is kept; details are in the run folder's error.json.",
        True,
    )
