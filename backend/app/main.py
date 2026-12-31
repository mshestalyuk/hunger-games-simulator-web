import logging
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import RedirectResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.api.routes import arenas, content, games, tributes
from app.config import get_settings

settings = get_settings()

# Show our own log lines (AI timings, fallbacks) next to uvicorn's in `docker compose logs backend`
logging.basicConfig(level=logging.INFO, format="%(levelname)s:     %(name)s: %(message)s")
logging.getLogger("httpx").setLevel(logging.WARNING)

app = FastAPI(title="Hunger Games Simulator", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)

for router in (tributes.router, arenas.router, games.router, content.router):
    app.include_router(router, prefix="/api")


@app.get("/", include_in_schema=False)
def root():
    return RedirectResponse("/docs")  # the UI is on the frontend port (8080); this port is the API


@app.get("/api/health", tags=["meta"])
def health():
    return {"status": "ok"}


@app.get("/api/ai", tags=["meta"])
def ai_status():
    """Which AI providers have keys, and which one reads bios. The UI uses this for its Gamemaker picker."""
    from app.director import PROVIDER_LABELS, PROVIDERS, configured_providers
    from app.profiling import profiler_name

    ready = configured_providers()
    return {"providers": [{"id": p, "label": PROVIDER_LABELS[p], "configured": p in ready} for p in PROVIDERS],
            "profiler": profiler_name()}


Path(settings.upload_dir).mkdir(parents=True, exist_ok=True)
app.mount("/uploads", StaticFiles(directory=settings.upload_dir), name="uploads")
