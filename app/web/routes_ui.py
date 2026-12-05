"""UI pages: the input screen (T14), the styleguide. The review page lives in routes_review (`/review/{id}`)."""

from pathlib import Path

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

router = APIRouter()
TEMPLATE_DIR = Path(__file__).resolve().parent.parent / "templates"
templates = Jinja2Templates(directory=str(TEMPLATE_DIR))


@router.get("/styleguide", response_class=HTMLResponse)
def styleguide(request: Request) -> HTMLResponse:
    return templates.TemplateResponse(request, "styleguide.html")


@router.get("/", response_class=HTMLResponse)
def input_screen(request: Request) -> HTMLResponse:
    web = request.app.state.config.web
    return templates.TemplateResponse(request, "input.html", {"poll_ms": web.progress_poll_ms})

