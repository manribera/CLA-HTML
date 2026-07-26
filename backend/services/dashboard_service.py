from backend.config import SHEET_ACCIONES, SHEET_INDICADORES, SHEET_LINEAS
from backend.services.sheets import leer_hoja


def _contar(nombre_hoja: str) -> int:
    try:
        return len(leer_hoja(nombre_hoja))
    except Exception:
        return 0


def obtener_resumen() -> dict[str, int]:
    return {
        "lineas": _contar(SHEET_LINEAS),
        "acciones": _contar(SHEET_ACCIONES),
        "indicadores": _contar(SHEET_INDICADORES),
        "hojas": 3,
    }
