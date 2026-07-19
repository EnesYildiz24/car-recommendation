import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.admin_routes import router as admin_router
from app.api.auth_routes import router as auth_router
from app.api.routes import public_router, router
from app.config import settings
from app.db import Base, engine

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    import app.models_db  # noqa: F401 — Tabellen registrieren

    Base.metadata.create_all(engine)
    yield


app = FastAPI(title="Modellberater MVP", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    # Cookies dürfen nur mit expliziter Origin-Liste (nie "*") cross-origin
    # gesendet/empfangen werden — genau das ist hier schon der Fall.
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["Content-Type", "X-Imba-CSRF"],
)
app.include_router(public_router)
app.include_router(router)
app.include_router(auth_router)
app.include_router(admin_router)


@app.exception_handler(Exception)
async def log_unhandled_exception(request: Request, exc: Exception) -> JSONResponse:
    """Jeder unbehandelte Fehler landet strukturiert im Log (mit Pfad und
    Methode statt nur als roher Traceback) — sichtbar im Grafana-Panel
    "Fehler und Warnungen", ohne dass man manuell reproduzieren muss."""
    logger.exception("Unbehandelter Fehler bei %s %s", request.method, request.url.path)
    return JSONResponse(
        status_code=500, content={"detail": "Interner Fehler — bitte erneut versuchen."}
    )
