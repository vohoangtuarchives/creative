from pathlib import Path
from fastapi import APIRouter, Request
from fastapi.templating import Jinja2Templates
from fastapi.responses import HTMLResponse

from services.data_service import DashboardDataService

router = APIRouter()
TPL_DIR = str(Path(__file__).resolve().parent.parent / "templates")
templates = Jinja2Templates(directory=TPL_DIR)
service = DashboardDataService()


@router.get("/", response_class=HTMLResponse)
def list_novels(request: Request):
    novels = service.get_novels()
    return templates.TemplateResponse(request, "novels.html", {"novels": novels})


@router.get("/{slug}", response_class=HTMLResponse)
def novel_detail(request: Request, slug: str):
    novel = service.get_novel_detail(slug)
    if not novel:
        return templates.TemplateResponse(request, "novel_detail.html", {"novel": None, "slug": slug})
    return templates.TemplateResponse(request, "novel_detail.html", {"novel": novel, "slug": slug})
