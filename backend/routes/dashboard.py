from fastapi import APIRouter, HTTPException, Request

from backend.services.dashboard_service import obtener_resumen

router = APIRouter(prefix="/api/dashboard", tags=["Dashboard"])


@router.get("/resumen")
def resumen(request: Request):
    if not request.session.get("usuario"):
        raise HTTPException(status_code=401, detail="Sesión no iniciada.")
    return obtener_resumen()
