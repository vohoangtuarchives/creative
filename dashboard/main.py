"""Creative House Admin Dashboard."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "orchestrator"))

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from routers import dashboard, novels, articles, system, jobs

app = FastAPI(title="Creative House Dashboard", version="1.0.0")

# Static & templates
app.mount("/static", StaticFiles(directory=str(Path(__file__).parent / "static")), name="static")
templates = Jinja2Templates(directory=str(Path(__file__).parent / "templates"))

# Register routers
app.include_router(dashboard.router, prefix="", tags=["Dashboard"])
app.include_router(novels.router, prefix="/novels", tags=["Novels"])
app.include_router(articles.router, prefix="/articles", tags=["Articles"])
app.include_router(system.router, prefix="/system", tags=["System"])
app.include_router(jobs.router, prefix="/jobs", tags=["Jobs"])

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8080, reload=False)
