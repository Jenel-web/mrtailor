"""Review endpoints: state, bullet actions, undo, preview, export. Thin: the work is done by
`ReviewSession` (through `RunService`), and routes only translate errors into status codes."""

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel

from app.review.session import ReviewError
from app.web.review_view import review_view
from app.web.service import RunNotFound, RunNotReady

router = APIRouter()
templates = Jinja2Templates(directory=str(Path(__file__).resolve().parent.parent / "templates"))


class ActionBody(BaseModel):
    text: str | None = None  # edit
    alternative_id: str | None = None  # swap


class ExportBody(BaseModel):
    confirm: bool = False


@contextmanager
def _session(request: Request, run_id: str) -> Iterator:
    """The run's session, with service errors turned into HTTP errors."""
    try:
        with request.app.state.service.locked(run_id) as session:
            yield session
    except RunNotFound:
        raise HTTPException(status_code=404, detail=f"No run '{run_id}'.") from None
    except RunNotReady as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from None
    except ReviewError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from None


@router.get("/runs/{run_id}/review")
def review(run_id: str, request: Request) -> dict:
    with _session(request, run_id) as s:
        return {
            "run_id": run_id,
            "target": request.app.state.service.target(run_id),
            "state": s.state().model_dump(),
        }


@router.get("/review/{run_id}", response_class=HTMLResponse)
def review_page(run_id: str, request: Request) -> HTMLResponse:
    """The review screen (HTML). The JSON state is at /runs/{id}/review."""
    with _session(request, run_id) as s:
        view = review_view(s.state())
    return templates.TemplateResponse(
        request,
        "review.html",
        {"run_id": run_id, "target": request.app.state.service.target(run_id), "v": view},
    )


@router.get("/runs/{run_id}/bullets/{bullet_id}/alternatives")
def alternatives(run_id: str, bullet_id: str, request: Request) -> dict:
    with _session(request, run_id) as s:
        return {"alternatives": [a.model_dump() for a in s.alternatives(bullet_id)]}


@router.post("/runs/{run_id}/bullets/{bullet_id}/{action}")
def act(
    run_id: str,
    bullet_id: str,
    action: Literal["accept", "edit", "swap", "remove"],
    request: Request,
    body: ActionBody | None = None,
) -> dict:
    body = body or ActionBody()
    with _session(request, run_id) as s:
        if action == "accept":
            result = s.accept(bullet_id)
        elif action == "remove":
            result = s.remove(bullet_id)
        elif action == "edit":
            if body.text is None:
                raise HTTPException(status_code=400, detail="edit needs the new text.")
            result = s.edit(bullet_id, body.text)
        else:
            if not body.alternative_id:
                raise HTTPException(status_code=400, detail="swap needs an alternative_id.")
            result = s.swap(bullet_id, body.alternative_id)
        return {"result": result.model_dump(), "state": s.state().model_dump()}


@router.post("/runs/{run_id}/undo")
def undo(run_id: str, request: Request) -> dict:
    with _session(request, run_id) as s:
        result = s.undo()
        return {
            "result": result.model_dump() if result else None,
            "state": s.state().model_dump(),
        }


@router.get("/runs/{run_id}/preview.pdf")
def preview(run_id: str, request: Request) -> Response:
    try:
        pdf, stale = request.app.state.service.preview(run_id)
    except RunNotFound:
        raise HTTPException(status_code=404, detail=f"No run '{run_id}'.") from None
    except RunNotReady as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from None
    return Response(
        content=pdf,
        media_type="application/pdf",
        headers={"X-Preview-Stale": "1" if stale else "0", "Cache-Control": "no-store"},
    )


@router.post("/runs/{run_id}/export")
def export(
    run_id: str, response: Response, request: Request, body: ExportBody | None = None
) -> dict:
    with _session(request, run_id) as s:
        result = s.export(confirm=(body or ExportBody()).confirm)
    if result.status == "refused":
        response.status_code = 409
    return result.model_dump()
