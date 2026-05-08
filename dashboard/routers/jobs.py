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
def list_jobs(request: Request):
    stats = service.get_job_stats()
    pending = service.get_jobs(status="pending", limit=100)
    running = service.get_jobs(status="running", limit=100)
    completed = service.get_jobs(status="completed", limit=100)
    failed = service.get_jobs(status="failed", limit=100)
    return templates.TemplateResponse(request, "jobs.html", {
        "stats": stats,
        "pending": pending,
        "running": running,
        "completed": completed,
        "failed": failed,
    })
