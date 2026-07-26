from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware

from backend.config import APP_TITLE, FRONTEND_DIR, SESSION_SECRET
from backend.routes.auth import router as auth_router
from backend.routes.dashboard import router as dashboard_router
from backend.routes.propuestas import router as propuestas_router
from backend.routes.mejoras import router as mejoras_router


app = FastAPI(
    title=f"{APP_TITLE} API",
    version="1.0.0",
)

app.add_middleware(
    SessionMiddleware,
    secret_key=SESSION_SECRET,
    same_site="lax",
    https_only=False,
    max_age=60 * 60 * 8,
)

# Rutas de la API
app.include_router(auth_router)
app.include_router(dashboard_router)
app.include_router(propuestas_router)
app.include_router(mejoras_router)

# Archivos estáticos del frontend
app.mount(
    "/css",
    StaticFiles(directory=FRONTEND_DIR / "css"),
    name="css",
)

app.mount(
    "/js",
    StaticFiles(directory=FRONTEND_DIR / "js"),
    name="js",
)

app.mount(
    "/assets",
    StaticFiles(directory=FRONTEND_DIR / "assets"),
    name="assets",
)


@app.get("/api/health")
def health():
    return {
        "ok": True,
        "app": APP_TITLE,
    }


@app.get("/", include_in_schema=False)
def index():
    return FileResponse(FRONTEND_DIR / "index.html")


@app.get("/{ruta:path}", include_in_schema=False)
def frontend_fallback(ruta: str):
    candidate = (FRONTEND_DIR / ruta).resolve()
    frontend_resuelto = FRONTEND_DIR.resolve()

    if (
        candidate.is_file()
        and frontend_resuelto in candidate.parents
    ):
        return FileResponse(candidate)

    return FileResponse(FRONTEND_DIR / "index.html")