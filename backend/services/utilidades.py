from datetime import datetime
from zoneinfo import ZoneInfo


def normalizar(valor) -> str:
    if valor is None:
        return ""
    return " ".join(str(valor).strip().split())


def normalizar_mayus(valor) -> str:
    return normalizar(valor).upper()


def obtener_fecha_hora() -> str:
    return datetime.now(
        ZoneInfo("America/Costa_Rica")
    ).strftime("%Y-%m-%d %H:%M:%S")


def ahora_costa_rica() -> datetime:
    return datetime.now(
        ZoneInfo("America/Costa_Rica")
    )