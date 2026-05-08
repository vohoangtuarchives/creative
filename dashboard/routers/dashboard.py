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
def index(request: Request):
    health = service.get_health_status()
    cost_summary = service.get_cost_summary(days=7)
    job_stats = service.get_job_stats()
    novels = service.get_novels()
    articles = service.get_articles(limit=10)
    return templates.TemplateResponse(request, "index.html", {
        "health": health,
        "cost_summary": cost_summary,
        "job_stats": job_stats,
        "novels": novels,
        "articles": articles,
    })
