from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


class GuardarBorradorRequest(BaseModel):
    token: str
    campo_pdf: str
    tipo_elemento: Literal["LINEA", "ACCION", "INDICADOR"]
    numero_linea: int = Field(ge=1)
    numero_accion: int | None = Field(default=None, ge=1)
    numero_indicador: int | None = Field(default=None, ge=1)
    observacion: str
    datos_modificados: dict[str, Any]
    estado: Literal["PENDIENTE", "ATENDIDA"] = "PENDIENTE"


class TokenMejoraRequest(BaseModel):
    token: str
