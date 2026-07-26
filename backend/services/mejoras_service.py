from __future__ import annotations

import io
import secrets
from dataclasses import dataclass
from threading import RLock
from typing import Any

from backend.services.aplicar_mejoras import aplicar_mejoras_a_propuesta
from backend.services.borrador_mejoras import (
    guardar_borrador_observacion,
    obtener_resumen_borrador,
)
from backend.services.buscador_propuesta import buscar_propuesta
from backend.services.guardar_version import guardar_nueva_version
from backend.services.lector_pdf_revision import leer_campos_pdf_revision
from backend.services.validar_propuesta import validar_propuesta_revision


@dataclass
class ArchivoPDF:
    contenido: bytes
    name: str

    def getvalue(self) -> bytes:
        return self.contenido


_CACHE: dict[str, dict[str, Any]] = {}
_LOCK = RLock()


def _guardar_cache(datos: dict[str, Any]) -> str:
    token = secrets.token_urlsafe(24)
    with _LOCK:
        _CACHE[token] = datos
    return token


def _obtener_cache(token: str) -> dict[str, Any]:
    with _LOCK:
        datos = _CACHE.get(str(token or "").strip())
    if not datos:
        raise ValueError("La sesión de mejora no existe o expiró. Cargue nuevamente el PDF.")
    return datos


def _obtener_elemento(propuesta: dict[str, Any], observacion: dict[str, Any]) -> tuple[dict, dict, dict | None]:
    numero_linea = int(observacion.get("numero_linea") or 0)
    numero_accion = int(observacion.get("numero_accion") or 0)
    numero_indicador = int(observacion.get("numero_indicador") or 0)

    lineas = propuesta.get("lineas", [])
    if numero_linea < 1 or numero_linea > len(lineas):
        raise ValueError("La observación señala una línea que no existe en la propuesta.")

    linea = lineas[numero_linea - 1]
    tipo = str(observacion.get("tipo_elemento") or "").upper()

    if tipo == "LINEA":
        return linea, linea, None

    acciones = linea.get("__ACCIONES__", [])
    if numero_accion < 1 or numero_accion > len(acciones):
        raise ValueError("La observación señala una acción que no existe en la propuesta.")

    accion = acciones[numero_accion - 1]
    if tipo == "ACCION":
        return linea, accion, accion

    indicadores = accion.get("__INDICADORES__", [])
    if numero_indicador < 1 or numero_indicador > len(indicadores):
        raise ValueError("La observación señala un indicador que no existe en la propuesta.")

    return linea, indicadores[numero_indicador - 1], accion


def _enriquecer_observaciones(propuesta: dict[str, Any], observaciones: list[dict[str, Any]]) -> list[dict[str, Any]]:
    salida: list[dict[str, Any]] = []
    for observacion_original in observaciones:
        observacion = dict(observacion_original)
        linea, elemento, accion = _obtener_elemento(propuesta, observacion)
        observacion["id_linea_origen"] = linea.get("ID_LINEA", "")
        observacion["id_elemento_origen"] = (
            elemento.get("ID_LINEA", "")
            or elemento.get("ID_ACCION", "")
            or elemento.get("ID_INDICADOR", "")
        )
        observacion["elemento"] = elemento
        if accion is not None:
            observacion["id_accion_origen"] = accion.get("ID_ACCION", "")
        salida.append(observacion)
    return salida


def analizar_pdf_revision(contenido: bytes, nombre_archivo: str) -> dict[str, Any]:
    if not contenido:
        raise ValueError("El archivo PDF está vacío.")
    if not nombre_archivo.lower().endswith(".pdf"):
        raise ValueError("Debe cargar un archivo PDF.")

    archivo = ArchivoPDF(contenido=contenido, name=nombre_archivo)
    revision = leer_campos_pdf_revision(archivo)
    documento = revision.get("documento", {})
    codigo_control = str(documento.get("codigo_control") or "").strip().upper()
    delegacion = str(documento.get("delegacion") or "").strip()
    version = str(documento.get("version") or "V1").strip().upper()

    if not codigo_control:
        raise ValueError("No fue posible identificar el código de control en el nombre del PDF.")

    propuesta = buscar_propuesta(
        codigo_control=codigo_control,
        delegacion_pdf=delegacion,
        version_pdf=version,
    )

    observaciones = _enriquecer_observaciones(
        propuesta,
        revision.get("observaciones", []),
    )
    revision["observaciones"] = observaciones
    revision["cantidad_observaciones"] = len(observaciones)

    resumen_borrador = obtener_resumen_borrador(
        codigo_control,
        len(observaciones),
    )

    token = _guardar_cache(
        {
            "revision": revision,
            "propuesta": propuesta,
            "codigo_control": codigo_control,
            "version": propuesta.get("version", version),
        }
    )

    return {
        "ok": True,
        "token": token,
        "revision": revision,
        "propuesta": propuesta,
        "resumen_borrador": resumen_borrador,
    }


def guardar_borrador(token: str, payload: dict[str, Any], usuario: dict[str, Any]) -> dict[str, Any]:
    sesion = _obtener_cache(token)
    propuesta = sesion["propuesta"]

    observacion = {
        "campo_pdf": payload["campo_pdf"],
        "tipo_elemento": payload["tipo_elemento"],
        "numero_linea": payload["numero_linea"],
        "numero_accion": payload.get("numero_accion"),
        "numero_indicador": payload.get("numero_indicador"),
        "observacion": payload.get("observacion", ""),
    }
    linea, elemento, _ = _obtener_elemento(propuesta, observacion)
    observacion["id_linea_origen"] = linea.get("ID_LINEA", "")

    resultado = guardar_borrador_observacion(
        codigo_control=sesion["codigo_control"],
        version_origen=sesion["version"],
        observacion=observacion,
        id_elemento_origen=(
            elemento.get("ID_LINEA", "")
            or elemento.get("ID_ACCION", "")
            or elemento.get("ID_INDICADOR", "")
        ),
        datos_modificados=payload.get("datos_modificados", {}),
        usuario=usuario,
        estado=payload.get("estado", "PENDIENTE"),
    )

    resultado["resumen_borrador"] = obtener_resumen_borrador(
        sesion["codigo_control"],
        sesion["revision"].get("cantidad_observaciones", 0),
    )
    return resultado


def obtener_resumen(token: str) -> dict[str, Any]:
    sesion = _obtener_cache(token)
    return obtener_resumen_borrador(
        sesion["codigo_control"],
        sesion["revision"].get("cantidad_observaciones", 0),
    )


def crear_nueva_version(token: str, usuario: dict[str, Any]) -> dict[str, Any]:
    sesion = _obtener_cache(token)
    resumen = obtener_resumen(token)
    if not resumen.get("completo"):
        raise ValueError("Todas las observaciones deben estar guardadas como ATENDIDAS antes de crear una nueva versión.")

    proyecto = aplicar_mejoras_a_propuesta(
        propuesta_original=sesion["propuesta"],
        codigo_control=sesion["codigo_control"],
        version_origen=sesion["version"],
    )
    resultado = guardar_nueva_version(proyecto, usuario)
    with _LOCK:
        _CACHE.pop(token, None)
    return resultado


def aprobar_sin_observaciones(token: str, usuario: dict[str, Any]) -> dict[str, Any]:
    sesion = _obtener_cache(token)
    revision = sesion["revision"]
    if revision.get("resultado_revision") != "Aprobado sin observaciones":
        raise ValueError("El PDF no está marcado como aprobado sin observaciones.")

    resultado = validar_propuesta_revision(
        propuesta=sesion["propuesta"],
        codigo_control=sesion["codigo_control"],
        version=sesion["version"],
        revisor=revision.get("revisor", {}),
        usuario=usuario,
    )
    with _LOCK:
        _CACHE.pop(token, None)
    return resultado
