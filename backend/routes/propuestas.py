from __future__ import annotations

from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile

from backend.services.propuestas_service import (
    analizar_archivo,
    guardar_analisis,
    obtener_catalogo_delegaciones,
)

router = APIRouter(prefix="/api/propuestas", tags=["Propuestas"])


def usuario_sesion(request: Request) -> dict:
    usuario = request.session.get("usuario")
    if not usuario:
        raise HTTPException(status_code=401, detail="Sesión no iniciada.")
    return usuario


@router.get("/delegaciones")
def delegaciones(request: Request):
    usuario_sesion(request)
    try:
        return {"delegaciones": obtener_catalogo_delegaciones()}
    except Exception as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.post("/analizar")
async def analizar(request: Request, archivo: UploadFile = File(...)):
    usuario = usuario_sesion(request)
    try:
        contenido = await archivo.read()
        if not contenido:
            raise ValueError("El archivo está vacío.")
        return analizar_archivo(contenido, archivo.filename or "propuesta.xlsx", usuario["nombre"])
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"No fue posible analizar el Excel: {exc}") from exc


@router.post("/guardar")
def guardar(
    request: Request,
    token: str = Form(...),
    delegacion: str = Form(...),
    region: str = Form(...),
    bloque: str = Form(...),
    condicion: str = Form(...),
):
    usuario = usuario_sesion(request)

    if condicion == "validada":
        datos = {
            "DELEGACION_POLICIAL": delegacion,
            "DIRECCION_REGIONAL": region,
            "BLOQUE": bloque,
            "ESTADO_INICIAL": "Validada sin observaciones",
            "TIPO_CAMBIO_INICIAL": "Aprobado sin observaciones",
            "TIPO_DOCUMENTO_INICIAL": "Propuesta validada",
            "TIPO_VALIDACION": "VALIDADA_EN_SITIO",
        }
    else:
        datos = {
            "DELEGACION_POLICIAL": delegacion,
            "DIRECCION_REGIONAL": region,
            "BLOQUE": bloque,
            "ESTADO_INICIAL": "Propuesta de línea",
            "TIPO_CAMBIO_INICIAL": "Creación inicial",
            "TIPO_DOCUMENTO_INICIAL": "Propuesta para revisión",
        }

    try:
        return guardar_analisis(token, usuario, datos)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"No fue posible guardar la propuesta: {exc}") from exc
