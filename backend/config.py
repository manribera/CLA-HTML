from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


FRONTEND_DIR = BASE_DIR / "frontend"

APP_TITLE = "SIGESS"
YEAR = "2026"
CONTACT_EMAIL = "sembremosseguridad.dppp@msp.go.cr"

SHEET_DELEGACIONES = "DELEGACION_REGION"
SHEET_BASE = "BASE_PROBLEMATICAS_NORMALIZADA"
SHEET_LINEAS = "LINEAS_ACCION"
SHEET_ACCIONES = "ACCIONES_ESTRATEGICAS"
SHEET_INDICADORES = "INDICADORES_METAS"
SHEET_USUARIOS = "USUARIOS_CLA"
SHEET_HISTORIAL = "HISTORIAL_LINEAS"
SHEET_CONTROL_VERSIONES = "CONTROL_VERSIONES_STL_APP"
SHEET_PARAMETROS = "PARAMETROS_REVISION"
SHEET_MEJORAS = "MEJORAS_LINEAS"
SHEET_DESCARGAS = "HISTORIAL_DESCARGAS"

ROLES_VALIDOS = {"ADMINISTRADOR", "USUARIO"}

SESSION_SECRET = os.getenv(
    "SESSION_SECRET",
    "CAMBIE-ESTA-CLAVE-ANTES-DE-PUBLICAR",
)

GOOGLE_SHEET_ID = os.getenv("GOOGLE_SHEET_ID", "").strip()
GOOGLE_CREDENTIALS_FILE = os.getenv(
    "GOOGLE_CREDENTIALS_FILE",
    "",
).strip()

GOOGLE_CREDENTIALS_JSON = os.getenv(
    "GOOGLE_CREDENTIALS_JSON",
    "",
).strip()


def get_google_credentials_info() -> dict[str, Any]:
    """
    Obtiene las credenciales de Google desde:

    1. La variable GOOGLE_CREDENTIALS_JSON.
    2. El archivo indicado en GOOGLE_CREDENTIALS_FILE.
    3. credentials.json ubicado en la raíz del proyecto.
    """

    if GOOGLE_CREDENTIALS_JSON:
        try:
            return json.loads(GOOGLE_CREDENTIALS_JSON)
        except json.JSONDecodeError as exc:
            raise RuntimeError(
                "GOOGLE_CREDENTIALS_JSON no contiene un JSON válido."
            ) from exc

    if GOOGLE_CREDENTIALS_FILE:
        path = Path(GOOGLE_CREDENTIALS_FILE)

        if not path.is_absolute():
            path = BASE_DIR / path

        if not path.exists():
            raise RuntimeError(
                f"No existe el archivo de credenciales: {path}"
            )

        return json.loads(path.read_text(encoding="utf-8"))

    default_path = BASE_DIR / "credentials.json"

    if default_path.exists():
        return json.loads(
            default_path.read_text(encoding="utf-8")
        )

    raise RuntimeError(
        "No se configuraron las credenciales de Google. "
        "Coloque credentials.json en la raíz del proyecto "
        "o configure GOOGLE_CREDENTIALS_FILE."
    )