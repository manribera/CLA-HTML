from __future__ import annotations

from fastapi import APIRouter, File, HTTPException, Request, UploadFile

from backend.models.mejoras import GuardarBorradorRequest, TokenMejoraRequest
from backend.services.mejoras_service import (
    analizar_pdf_revision,
    aprobar_sin_observaciones,
    crear_nueva_version,
    guardar_borrador,
    obtener_resumen,
)

router = APIRouter(prefix="/api/mejoras", tags=["Mejorar propuesta"])


def _usuario(request: Request) -> dict:
    usuario = request.session.get("usuario")
    if not usuario:
        raise HTTPException(status_code=401, detail="Sesión no iniciada.")
    return usuario


@router.post("/analizar-pdf")
async def analizar_pdf(request: Request, archivo: UploadFile = File(...)):
    _usuario(request)
    try:
        contenido = await archivo.read()
        return analizar_pdf_revision(contenido, archivo.filename or "revision.pdf")
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@router.post("/borrador")
def registrar_borrador(payload: GuardarBorradorRequest, request: Request):
    try:
        return guardar_borrador(payload.token, payload.model_dump(), _usuario(request))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@router.get("/resumen/{token}")
def resumen(token: str, request: Request):
    _usuario(request)
    try:
        return obtener_resumen(token)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@router.post("/crear-version")
def crear_version(payload: TokenMejoraRequest, request: Request):
    try:
        return crear_nueva_version(payload.token, _usuario(request))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@router.post("/aprobar")
def aprobar(payload: TokenMejoraRequest, request: Request):
    try:
        return aprobar_sin_observaciones(payload.token, _usuario(request))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
