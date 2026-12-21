"""Monster Vault — backend FastAPI.

Fase 1: scheletro minimale (health check + frontend statico).
Le API reali per le lattine arrivano nella fase 2 (vedi docs/ROADMAP.md).
"""
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse

BASE_DIR = Path(__file__).resolve().parent
ROOT_DIR = BASE_DIR.parent
FRONTEND_DIR = ROOT_DIR / "frontend"
DATA_DIR = ROOT_DIR / "data"


@asynccontextmanager
async def lifespan(app: FastAPI):
    DATA_DIR.mkdir(exist_ok=True)
    (DATA_DIR / "foto").mkdir(exist_ok=True)
    yield


app = FastAPI(title="Monster Vault API", lifespan=lifespan)


@app.get("/api/health")
def health():
    return {"status": "ok", "service": "monster-vault"}


@app.get("/")
def index():
    return FileResponse(FRONTEND_DIR / "index.html")
