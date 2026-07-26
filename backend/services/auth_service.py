from __future__ import annotations

from backend.config import ROLES_VALIDOS, SHEET_USUARIOS
from backend.services.sheets import leer_hoja
from backend.services.utilidades import normalizar, normalizar_mayus


def obtener_usuarios() -> list[dict[str, str]]:
    usuarios: list[dict[str, str]] = []
    for row in leer_hoja(SHEET_USUARIOS):
        nombre = normalizar(row.get("NOMBRE", ""))
        cargo = normalizar(row.get("CARGO", ""))
        activo = normalizar_mayus(row.get("ACTIVO", ""))
        rol = normalizar_mayus(row.get("ROL", ""))
        clave = normalizar(row.get("CLAVE", ""))

        if nombre and activo == "SI":
            usuarios.append(
                {
                    "NOMBRE": nombre,
                    "CARGO": cargo,
                    "ROL": rol if rol in ROLES_VALIDOS else "USUARIO",
                    "CLAVE": clave,
                }
            )

    usuarios.sort(key=lambda item: item["NOMBRE"].casefold())
    return usuarios


def listar_usuarios_publicos() -> list[dict[str, str]]:
    return [
        {"nombre": u["NOMBRE"], "cargo": u["CARGO"], "rol": u["ROL"]}
        for u in obtener_usuarios()
    ]


def validar_login(nombre: str, clave: str) -> dict[str, str] | None:
    for usuario in obtener_usuarios():
        if usuario["NOMBRE"] == normalizar(nombre) and usuario["CLAVE"] == str(clave):
            return {
                "nombre": usuario["NOMBRE"],
                "cargo": usuario["CARGO"],
                "rol": usuario["ROL"],
            }
    return None
