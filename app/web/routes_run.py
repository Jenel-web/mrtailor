"""Run endpoints: start, progress, cancel. Thin: everything is in `RunService`."""

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

from app.web.service import RunNotFound

router = APIRouter()


class StartRun(BaseModel):
    jd_text: str
    target: str = ""


@router.post("/runs", status_code=202)
def start_run(body: StartRun, request: Request) -> dict[str, str]:
    try:
        run_id = request.app.state.service.start(body.jd_text, body.target)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None
    return {"run_id": run_id}


@router.get("/runs/{run_id}/progress")
def progress(run_id: str, request: Request) -> dict:
    try:
        return request.app.state.service.progress(run_id)
    except RunNotFound:
        raise HTTPException(status_code=404, detail=f"No run '{run_id}'.") from None


@router.post("/runs/{run_id}/cancel")
def cancel(run_id: str, request: Request) -> dict:
    try:
        return request.app.state.service.cancel(run_id)
    except RunNotFound:
        raise HTTPException(status_code=404, detail=f"No run '{run_id}'.") from None
