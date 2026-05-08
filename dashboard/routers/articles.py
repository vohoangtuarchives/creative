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
def list_articles(request: Request):
    articles = service.get_articles(limit=500)
    return templates.TemplateResponse(request, "articles.html", {"articles": articles})
