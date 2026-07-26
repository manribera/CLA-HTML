from __future__ import annotations

import io
import re
import threading
import time
import unicodedata
import uuid
from typing import Any

from backend.config import SHEET_DELEGACIONES
from backend.services.excel_reader import analizar_excel
from backend.services.guardar_propuesta import guardar_proyecto
from backend.services.sheets import leer_hoja
from backend.services.utilidades import normalizar

_ANALISIS_TTL = 60 * 60
_analisis_lock = threading.Lock()
_analisis: dict[str, tuple[float, dict[str, Any], str]] = {}


class ArchivoEnMemoria(io.BytesIO):
    def __init__(self, contenido: bytes, nombre: str):
        super().__init__(contenido)
        self.name = nombre


def normalizar_encabezado(valor: Any) -> str:
    texto = normalizar(valor).upper()
    texto = unicodedata.normalize("NFKD", texto)
    texto = "".join(c for c in texto if not unicodedata.combining(c))
    texto = re.sub(r"[^A-Z0-9]+", "_", texto)
    return texto.strip("_")


def obtener_numero_delegacion(nombre: str) -> int:
    coincidencia = re.match(r"^\s*D(\d+)", normalizar(nombre), flags=re.IGNORECASE)
    return int(coincidencia.group(1)) if coincidencia else 9999


def obtener_catalogo_delegaciones() -> list[dict[str, str]]:
    registros = leer_hoja(SHEET_DELEGACIONES)
    catalogo: list[dict[str, str]] = []
    agregadas: set[str] = set()

    for registro in registros:
        normalizado = {normalizar_encabezado(k): v for k, v in registro.items()}
        delegacion = normalizar(normalizado.get("DELEGACION_POLICIAL", ""))
        region = normalizar(
            normalizado.get("DELEGACION_REGIONAL", "")
            or normalizado.get("DIRECCION_REGIONAL", "")
        )
        bloque = normalizar(normalizado.get("BLOQUE", "")).upper()

        if not delegacion or delegacion in agregadas:
            continue
        if bloque not in {"A", "B"}:
            bloque = ""

        catalogo.append(
            {
                "delegacion": delegacion,
                "region": region,
                "bloque": bloque,
            }
        )
        agregadas.add(delegacion)

    catalogo.sort(key=lambda item: (obtener_numero_delegacion(item["delegacion"]), item["delegacion"]))
    return catalogo


def _limpiar_analisis_vencidos() -> None:
    ahora = time.time()
    vencidos = [token for token, (creado, _, _) in _analisis.items() if ahora - creado > _ANALISIS_TTL]
    for token in vencidos:
        _analisis.pop(token, None)


def analizar_archivo(contenido: bytes, nombre: str, usuario_nombre: str) -> dict[str, Any]:
    if not nombre.lower().endswith(".xlsx"):
        raise ValueError("Debe seleccionar un archivo Excel con extensión .xlsx.")

    resultado = analizar_excel(ArchivoEnMemoria(contenido, nombre))
    token = uuid.uuid4().hex

    with _analisis_lock:
        _limpiar_analisis_vencidos()
        _analisis[token] = (time.time(), resultado, usuario_nombre)

    return {"token": token, "resultado": resultado}


def guardar_analisis(token: str, usuario: dict[str, Any], datos_generales: dict[str, Any]) -> dict[str, Any]:
    with _analisis_lock:
        _limpiar_analisis_vencidos()
        entrada = _analisis.get(token)

    if not entrada:
        raise ValueError("El análisis venció o no existe. Analice nuevamente el archivo Excel.")

    _, proyecto, propietario = entrada
    if normalizar(propietario) != normalizar(usuario.get("nombre", "")):
        raise ValueError("El análisis no pertenece al usuario de la sesión actual.")

    usuario_original = {
        "NOMBRE": usuario.get("nombre", ""),
        "CARGO": usuario.get("cargo", ""),
        "ROL": usuario.get("rol", ""),
    }

    respuesta = guardar_proyecto(proyecto, usuario_original, datos_generales)
    with _analisis_lock:
        _analisis.pop(token, None)
    return respuesta
