from __future__ import annotations

import random
import threading
import time
from functools import lru_cache
from typing import Any, Callable, TypeVar

import gspread
from gspread.exceptions import APIError
from google.oauth2.service_account import Credentials

from backend.config import (
    GOOGLE_SHEET_ID,
    get_google_credentials_info,
)


SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/drive",
]

CACHE_TTL_SECONDS = 1800  # 30 minutos

T = TypeVar("T")


# ============================================================
# CACHÉS
# ============================================================

_cache_lock = threading.RLock()

# Registros completos de las hojas
_sheet_cache: dict[
    str,
    tuple[float, list[dict[str, Any]]],
] = {}

# Encabezados de cada hoja
_headers_cache: dict[
    str,
    tuple[float, list[str]],
] = {}

# Locks individuales para evitar lecturas simultáneas
# de una misma hoja.
_sheet_read_locks: dict[
    str,
    threading.Lock,
] = {}


# ============================================================
# CLIENTE DE GOOGLE SHEETS
# ============================================================

@lru_cache(maxsize=1)
def get_gspread_client():
    credentials = Credentials.from_service_account_info(
        get_google_credentials_info(),
        scopes=SCOPES,
    )

    return gspread.authorize(credentials)


@lru_cache(maxsize=1)
def get_workbook():
    if not GOOGLE_SHEET_ID:
        raise RuntimeError(
            "No se configuró GOOGLE_SHEET_ID "
            "en el archivo .env."
        )

    return ejecutar_con_reintento(
        get_gspread_client().open_by_key,
        GOOGLE_SHEET_ID,
    )


# ============================================================
# REINTENTOS
# ============================================================

def obtener_codigo_error_api(
    excepcion: APIError,
) -> int | None:
    response = getattr(
        excepcion,
        "response",
        None,
    )

    codigo = getattr(
        response,
        "status_code",
        None,
    )

    if codigo is not None:
        return codigo

    try:
        return int(
            excepcion.response.status_code
        )
    except (
        AttributeError,
        TypeError,
        ValueError,
    ):
        return None


def ejecutar_con_reintento(
    funcion: Callable[..., T],
    *args,
    **kwargs,
) -> T:
    """
    Ejecuta una operación de Google Sheets.

    Cuando Google devuelve un error 429, realiza reintentos
    con espera exponencial.
    """
    max_intentos = 6

    for intento in range(max_intentos):
        try:
            return funcion(
                *args,
                **kwargs,
            )

        except APIError as exc:
            codigo = obtener_codigo_error_api(
                exc
            )

            if (
                codigo != 429
                or intento == max_intentos - 1
            ):
                raise

            espera = min(
                (2 ** intento)
                + random.uniform(0.5, 1.5),
                45,
            )

            time.sleep(espera)

    raise RuntimeError(
        "No fue posible completar la operación "
        "con Google Sheets."
    )


# ============================================================
# HOJAS DE TRABAJO
# ============================================================

@lru_cache(maxsize=64)
def obtener_worksheet(
    nombre_hoja: str,
):
    """
    Obtiene una hoja y conserva la referencia en memoria.

    Esto evita ejecutar workbook.worksheet() en cada
    solicitud del backend.
    """
    nombre_hoja = nombre_hoja.strip()

    if not nombre_hoja:
        raise ValueError(
            "Debe indicarse el nombre de la hoja."
        )

    return ejecutar_con_reintento(
        get_workbook().worksheet,
        nombre_hoja,
    )


def obtener_lock_hoja(
    nombre_hoja: str,
) -> threading.Lock:
    """
    Devuelve un lock exclusivo para una hoja.

    Evita que dos solicitudes simultáneas descarguen la
    misma hoja cuando todavía no existe caché.
    """
    with _cache_lock:
        if nombre_hoja not in _sheet_read_locks:
            _sheet_read_locks[nombre_hoja] = (
                threading.Lock()
            )

        return _sheet_read_locks[nombre_hoja]


# ============================================================
# LECTURA DE DATOS
# ============================================================

def leer_hoja(
    nombre_hoja: str,
    usar_cache: bool = True,
) -> list[dict[str, Any]]:
    """
    Lee todos los registros de una hoja.

    De manera predeterminada utiliza un caché de 30 minutos.
    """
    nombre_hoja = nombre_hoja.strip()
    ahora = time.time()

    if usar_cache:
        with _cache_lock:
            cached = _sheet_cache.get(
                nombre_hoja
            )

            if (
                cached
                and ahora - cached[0]
                < CACHE_TTL_SECONDS
            ):
                return cached[1]

    lock_hoja = obtener_lock_hoja(
        nombre_hoja
    )

    with lock_hoja:
        # Se revisa nuevamente el caché porque otra
        # solicitud pudo haber cargado la hoja mientras
        # esta esperaba el lock.
        ahora = time.time()

        if usar_cache:
            with _cache_lock:
                cached = _sheet_cache.get(
                    nombre_hoja
                )

                if (
                    cached
                    and ahora - cached[0]
                    < CACHE_TTL_SECONDS
                ):
                    return cached[1]

        worksheet = obtener_worksheet(
            nombre_hoja
        )

        registros = ejecutar_con_reintento(
            worksheet.get_all_records,
        )

        with _cache_lock:
            _sheet_cache[nombre_hoja] = (
                time.time(),
                registros,
            )

        return registros


def leer_headers(
    nombre_hoja: str,
    usar_cache: bool = True,
) -> list[str]:
    """
    Lee la primera fila de una hoja y devuelve los
    encabezados respetando su orden real.
    """
    nombre_hoja = nombre_hoja.strip()
    ahora = time.time()

    if usar_cache:
        with _cache_lock:
            cached = _headers_cache.get(
                nombre_hoja
            )

            if (
                cached
                and ahora - cached[0]
                < CACHE_TTL_SECONDS
            ):
                return cached[1]

    lock_hoja = obtener_lock_hoja(
        nombre_hoja
    )

    with lock_hoja:
        ahora = time.time()

        if usar_cache:
            with _cache_lock:
                cached = _headers_cache.get(
                    nombre_hoja
                )

                if (
                    cached
                    and ahora - cached[0]
                    < CACHE_TTL_SECONDS
                ):
                    return cached[1]

        worksheet = obtener_worksheet(
            nombre_hoja
        )

        valores = ejecutar_con_reintento(
            worksheet.row_values,
            1,
        )

        headers = [
            str(header).strip()
            for header in valores
            if str(header).strip()
        ]

        with _cache_lock:
            _headers_cache[nombre_hoja] = (
                time.time(),
                headers,
            )

        return headers


# ============================================================
# CONTROL DEL CACHÉ
# ============================================================

def limpiar_cache(
    nombre_hoja: str | None = None,
    limpiar_headers: bool = False,
) -> None:
    """
    Limpia el caché de registros.

    Los encabezados solamente se eliminan cuando se indica
    limpiar_headers=True, porque normalmente no cambian al
    agregar o modificar registros.
    """
    with _cache_lock:
        if nombre_hoja:
            _sheet_cache.pop(
                nombre_hoja,
                None,
            )

            if limpiar_headers:
                _headers_cache.pop(
                    nombre_hoja,
                    None,
                )

            return

        _sheet_cache.clear()

        if limpiar_headers:
            _headers_cache.clear()


def limpiar_todos_los_caches() -> None:
    """
    Limpia registros, encabezados y referencias almacenadas.
    """
    with _cache_lock:
        _sheet_cache.clear()
        _headers_cache.clear()
        _sheet_read_locks.clear()

    obtener_worksheet.cache_clear()
    get_workbook.cache_clear()
    get_gspread_client.cache_clear()


# ============================================================
# ESCRITURA DE DATOS
# ============================================================

def append_rows(
    nombre_hoja: str,
    filas: list[list[Any]],
) -> None:
    """
    Agrega varias filas al final de una hoja.
    """
    if not filas:
        return

    worksheet = obtener_worksheet(
        nombre_hoja
    )

    ejecutar_con_reintento(
        worksheet.append_rows,
        filas,
        value_input_option="USER_ENTERED",
    )

    # Se limpian los registros, pero no los encabezados.
    limpiar_cache(nombre_hoja)


def append_row(
    nombre_hoja: str,
    fila: list[Any],
) -> None:
    """
    Agrega una fila al final de una hoja.
    """
    if not fila:
        return

    worksheet = obtener_worksheet(
        nombre_hoja
    )

    ejecutar_con_reintento(
        worksheet.append_row,
        fila,
        value_input_option="USER_ENTERED",
    )

    limpiar_cache(nombre_hoja)


def update_row(
    nombre_hoja: str,
    numero_fila: int,
    fila: list[Any],
) -> None:
    """
    Reemplaza el contenido completo de una fila.

    numero_fila corresponde al número real de fila en
    Google Sheets. La fila 1 contiene los encabezados.
    """
    if numero_fila < 2:
        raise ValueError(
            "No se puede actualizar la fila "
            "de encabezados."
        )

    if not fila:
        raise ValueError(
            "No se recibió contenido "
            "para actualizar."
        )

    worksheet = obtener_worksheet(
        nombre_hoja
    )

    ultima_celda = (
        gspread.utils.rowcol_to_a1(
            numero_fila,
            len(fila),
        )
    )

    rango = (
        f"A{numero_fila}:"
        f"{ultima_celda}"
    )

    ejecutar_con_reintento(
        worksheet.update,
        range_name=rango,
        values=[fila],
        value_input_option="USER_ENTERED",
    )

    limpiar_cache(nombre_hoja)


# ============================================================
# BÚSQUEDA DE FILAS
# ============================================================

def buscar_fila_por_id(
    nombre_hoja: str,
    nombre_columna: str,
    valor_buscado: Any,
) -> int | None:
    """
    Busca un valor utilizando los registros almacenados
    en caché.

    Devuelve el número real de fila de Google Sheets.
    La primera fila de datos corresponde a la fila 2.
    """
    registros = leer_hoja(
        nombre_hoja
    )

    if not registros:
        return None

    encabezados = registros[0].keys()

    if nombre_columna not in encabezados:
        raise ValueError(
            f"La columna '{nombre_columna}' "
            f"no existe en la hoja "
            f"'{nombre_hoja}'."
        )

    buscado = str(
        valor_buscado
    ).strip().casefold()

    for numero_fila, registro in enumerate(
        registros,
        start=2,
    ):
        valor = registro.get(
            nombre_columna,
            "",
        )

        if (
            str(valor)
            .strip()
            .casefold()
            == buscado
        ):
            return numero_fila

    return None