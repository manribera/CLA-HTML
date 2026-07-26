import hashlib
import json
from typing import Dict, List

from backend.config import SHEET_MEJORAS
from backend.services.sheets import (
    append_row,
    buscar_fila_por_id,
    leer_headers,
    leer_hoja,
    update_row,
)
from backend.services.utilidades import (
    ahora_costa_rica,
    normalizar,
)


def _crear_id_mejora(
    codigo_control: str,
    campo_pdf: str,
) -> str:
    """
    Genera un identificador estable para cada observación.

    La misma observación del mismo PDF conservará siempre
    el mismo ID, permitiendo actualizar el borrador sin
    duplicar filas.
    """
    base = (
        f"{normalizar(codigo_control).upper()}|"
        f"{normalizar(campo_pdf).lower()}"
    )

    codigo = hashlib.sha1(
        base.encode("utf-8")
    ).hexdigest()[:12].upper()

    return f"MEJ-{codigo}"


def _serializar_datos(
    datos: Dict,
) -> str:
    """
    Guarda los campos modificables como texto JSON.

    Ejemplo:
    {
        "ACCION_ESTRATEGICA": "...",
        "LIDER_ESTRATEGICO": "...",
        "COGESTORES": "..."
    }
    """
    return json.dumps(
        datos,
        ensure_ascii=False,
        sort_keys=True,
    )


def _construir_fila_segun_headers(
    registro: Dict,
) -> List:
    """
    Respeta el orden real de columnas de MEJORAS_LINEAS.
    """
    headers = leer_headers(
        SHEET_MEJORAS
    )

    if not headers:
        raise ValueError(
            "La hoja de mejoras no tiene encabezados."
        )

    return [
        registro.get(
            encabezado,
            "",
        )
        for encabezado in headers
    ]


def guardar_borrador_observacion(
    *,
    codigo_control: str,
    version_origen: str,
    observacion: Dict,
    id_elemento_origen: str,
    datos_modificados: Dict,
    usuario: Dict,
    estado: str = "PENDIENTE",
) -> Dict:
    """
    Crea o actualiza el borrador correspondiente a una
    observación del PDF.

    No crea V2 y no modifica LINEAS_ACCION,
    ACCIONES_ESTRATEGICAS ni INDICADORES_METAS.
    """

    codigo_control = normalizar(
        codigo_control
    ).upper()

    campo_pdf = normalizar(
        observacion.get(
            "campo_pdf",
            "",
        )
    )

    tipo_elemento = normalizar(
        observacion.get(
            "tipo_elemento",
            "",
        )
    ).upper()

    id_elemento_origen = normalizar(
        id_elemento_origen
    )

    if not codigo_control:
        raise ValueError(
            "No se recibió el código de control del PDF."
        )

    if not campo_pdf:
        raise ValueError(
            "La observación no contiene el nombre "
            "del campo PDF."
        )

    if tipo_elemento not in {
        "LINEA",
        "ACCION",
        "INDICADOR",
    }:
        raise ValueError(
            "El tipo de elemento observado no es válido."
        )

    if not id_elemento_origen:
        raise ValueError(
            "No fue posible identificar el elemento original."
        )

    estado = normalizar(
        estado
    ).upper()

    if estado not in {
        "PENDIENTE",
        "ATENDIDA",
    }:
        estado = "PENDIENTE"

    id_mejora = _crear_id_mejora(
        codigo_control,
        campo_pdf,
    )

    ahora = ahora_costa_rica()

    registro = {
        "ID_MEJORA": id_mejora,
        "FECHA_REGISTRO": ahora.strftime(
            "%d/%m/%Y %H:%M:%S"
        ),
        "ID_LINEA_ORIGEN": normalizar(
            observacion.get(
                "id_linea_origen",
                "",
            )
        ),
        "ID_LINEA_NUEVA": "",
        "VERSION_ORIGEN": normalizar(
            version_origen
        ),
        "VERSION_NUEVA": "",
        "OBSERVACION_RECIBIDA": normalizar(
            observacion.get(
                "observacion",
                "",
            )
        ),
        "MODIFICADO_POR": normalizar(
            usuario.get(
                "NOMBRE",
                "",
            )
        ),
        "CARGO_MODIFICADOR": normalizar(
            usuario.get(
                "CARGO",
                "",
            )
        ),
        "TIPO_CAMBIO": "BORRADOR DE MEJORA",
        "CODIGO_CONTROL_ORIGEN": codigo_control,
        "TIPO_ELEMENTO": tipo_elemento,
        "ID_ELEMENTO_ORIGEN": id_elemento_origen,
        "NUMERO_LINEA": (
            observacion.get(
                "numero_linea",
                "",
            )
            or ""
        ),
        "NUMERO_ACCION": (
            observacion.get(
                "numero_accion",
                "",
            )
            or ""
        ),
        "NUMERO_INDICADOR": (
            observacion.get(
                "numero_indicador",
                "",
            )
            or ""
        ),
        "ESTADO_MEJORA": estado,
        "DATOS_MODIFICADOS": _serializar_datos(
            datos_modificados
        ),
    }

    fila = _construir_fila_segun_headers(
        registro
    )

    numero_fila = buscar_fila_por_id(
        SHEET_MEJORAS,
        "ID_MEJORA",
        id_mejora,
    )

    if numero_fila is None:
        append_row(
            SHEET_MEJORAS,
            fila,
        )

        accion = "creado"

    else:
        update_row(
            SHEET_MEJORAS,
            numero_fila,
            fila,
        )

        accion = "actualizado"

    return {
        "ok": True,
        "id_mejora": id_mejora,
        "accion": accion,
        "mensaje": (
            "El borrador de la observación fue "
            f"{accion} correctamente."
        ),
    }

def obtener_borradores_codigo(
    codigo_control: str,
) -> List[Dict]:
    """
    Obtiene todos los borradores asociados al PDF.
    """
    codigo_control = normalizar(
        codigo_control
    ).upper()

    if not codigo_control:
        return []

    registros = leer_hoja(
        SHEET_MEJORAS
    )

    return [
        dict(registro)
        for registro in registros
        if normalizar(
            registro.get(
                "CODIGO_CONTROL_ORIGEN",
                "",
            )
        ).upper() == codigo_control
    ]


def obtener_resumen_borrador(
    codigo_control: str,
    cantidad_observaciones_pdf: int,
) -> Dict:
    """
    Resume el estado de las mejoras registradas.
    """
    borradores = obtener_borradores_codigo(
        codigo_control
    )

    atendidas = sum(
        1
        for registro in borradores
        if normalizar(
            registro.get(
                "ESTADO_MEJORA",
                "",
            )
        ).upper() == "ATENDIDA"
    )

    pendientes_guardadas = sum(
        1
        for registro in borradores
        if normalizar(
            registro.get(
                "ESTADO_MEJORA",
                "",
            )
        ).upper() == "PENDIENTE"
    )

    total_pdf = int(
        cantidad_observaciones_pdf or 0
    )

    sin_guardar = max(
        total_pdf - len(borradores),
        0,
    )

    pendientes_totales = (
        pendientes_guardadas
        + sin_guardar
    )

    completo = bool(
        total_pdf > 0
        and atendidas == total_pdf
        and pendientes_totales == 0
    )

    return {
        "total": total_pdf,
        "guardadas": len(borradores),
        "atendidas": atendidas,
        "pendientes": pendientes_totales,
        "sin_guardar": sin_guardar,
        "completo": completo,
        "borradores": borradores,
    }
