from typing import Dict, List, Optional

from backend.config import (
    SHEET_ACCIONES,
    SHEET_DESCARGAS,
    SHEET_INDICADORES,
    SHEET_LINEAS,
)
from backend.services.sheets import leer_hoja
from backend.services.utilidades import normalizar


# =====================================================
# UTILIDADES
# =====================================================

def _igual(
    valor_1,
    valor_2,
) -> bool:
    return (
        normalizar(valor_1).upper()
        == normalizar(valor_2).upper()
    )


def _primer_valor(
    registro: Dict,
    *columnas: str,
) -> str:
    """
    Devuelve el primer valor existente entre varias
    posibles columnas.

    Permite tolerar nombres diferentes, por ejemplo:
    DELEGACION o DELEGACION_POLICIAL.
    """
    for columna in columnas:
        valor = normalizar(
            registro.get(
                columna,
                "",
            )
        )

        if valor:
            return valor

    return ""


# =====================================================
# HISTORIAL DEL DOCUMENTO
# =====================================================

def buscar_documento_por_codigo(
    codigo_control: str,
) -> Optional[Dict]:
    """
    Busca en HISTORIAL_DESCARGAS el documento generado
    con el código de control indicado.
    """
    codigo_control = normalizar(
        codigo_control
    ).upper()

    if not codigo_control:
        return None

    registros = leer_hoja(
        SHEET_DESCARGAS
    )

    coincidencias = []

    for registro in registros:
        codigo_registro = _primer_valor(
            registro,
            "CODIGO_CONTROL",
            "CODIGO",
        ).upper()

        if codigo_registro == codigo_control:
            coincidencias.append(
                dict(registro)
            )

    if not coincidencias:
        return None

    # Se utiliza el último registro coincidente.
    return coincidencias[-1]


# =====================================================
# LÍNEAS
# =====================================================

def obtener_lineas_version(
    delegacion: str,
    version: str,
) -> List[Dict]:
    """
    Obtiene todas las líneas de una delegación y versión,
    respetando el mismo orden en que aparecen en Sheets.

    No filtra por VERSION_ACTIVA porque una propuesta
    histórica también puede requerir consulta.
    """
    registros = leer_hoja(
        SHEET_LINEAS
    )

    lineas = []

    for registro in registros:
        delegacion_registro = _primer_valor(
            registro,
            "DELEGACION_POLICIAL",
            "DELEGACION",
        )

        version_registro = _primer_valor(
            registro,
            "VERSION",
        ) or "V1"

        if (
            _igual(
                delegacion_registro,
                delegacion,
            )
            and _igual(
                version_registro,
                version,
            )
        ):
            lineas.append(
                dict(registro)
            )

    return lineas


# =====================================================
# ACCIONES
# =====================================================

def obtener_acciones_linea(
    id_linea: str,
    registros_acciones: Optional[List[Dict]] = None,
) -> List[Dict]:
    """
    Obtiene las acciones pertenecientes a una línea,
    respetando el orden de la hoja.
    """
    if registros_acciones is None:
        registros_acciones = leer_hoja(
            SHEET_ACCIONES
        )

    acciones = []

    for registro in registros_acciones:
        if _igual(
            registro.get(
                "ID_LINEA",
                "",
            ),
            id_linea,
        ):
            acciones.append(
                dict(registro)
            )

    return acciones


# =====================================================
# INDICADORES
# =====================================================

def obtener_indicadores_accion(
    id_accion: str,
    registros_indicadores: Optional[List[Dict]] = None,
) -> List[Dict]:
    """
    Obtiene los indicadores pertenecientes a una acción,
    respetando el orden de la hoja.
    """
    if registros_indicadores is None:
        registros_indicadores = leer_hoja(
            SHEET_INDICADORES
        )

    indicadores = []

    for registro in registros_indicadores:
        if _igual(
            registro.get(
                "ID_ACCION",
                "",
            ),
            id_accion,
        ):
            indicadores.append(
                dict(registro)
            )

    return indicadores


# =====================================================
# RECONSTRUCCIÓN COMPLETA
# =====================================================

def reconstruir_propuesta(
    delegacion: str,
    version: str,
) -> Dict:
    """
    Reconstruye la propuesta completa desde Google Sheets:

    - líneas;
    - acciones;
    - indicadores.

    El orden conservado es fundamental porque los campos
    antiguos del PDF utilizan posiciones como:

    obs_linea_1
    obs_accion_1_2
    obs_ind_1_2_1
    """
    lineas = obtener_lineas_version(
        delegacion,
        version,
    )

    if not lineas:
        raise ValueError(
            "No se encontraron líneas para la delegación "
            f"{delegacion} y la versión {version}."
        )

    registros_acciones = leer_hoja(
        SHEET_ACCIONES
    )

    registros_indicadores = leer_hoja(
        SHEET_INDICADORES
    )

    cantidad_acciones = 0
    cantidad_indicadores = 0

    lineas_completas = []

    for numero_linea, linea_original in enumerate(
        lineas,
        start=1,
    ):
        linea = dict(
            linea_original
        )

        id_linea = normalizar(
            linea.get(
                "ID_LINEA",
                "",
            )
        )

        acciones_originales = obtener_acciones_linea(
            id_linea,
            registros_acciones,
        )

        acciones_completas = []

        for numero_accion, accion_original in enumerate(
            acciones_originales,
            start=1,
        ):
            accion = dict(
                accion_original
            )

            id_accion = normalizar(
                accion.get(
                    "ID_ACCION",
                    "",
                )
            )

            indicadores_originales = (
                obtener_indicadores_accion(
                    id_accion,
                    registros_indicadores,
                )
            )

            indicadores_completos = []

            for numero_indicador, indicador_original in enumerate(
                indicadores_originales,
                start=1,
            ):
                indicador = dict(
                    indicador_original
                )

                indicador[
                    "__NUMERO_INDICADOR__"
                ] = numero_indicador

                indicadores_completos.append(
                    indicador
                )

            accion[
                "__NUMERO_ACCION__"
            ] = numero_accion

            accion[
                "__INDICADORES__"
            ] = indicadores_completos

            acciones_completas.append(
                accion
            )

            cantidad_indicadores += len(
                indicadores_completos
            )

        linea[
            "__NUMERO_LINEA__"
        ] = numero_linea

        linea[
            "__ACCIONES__"
        ] = acciones_completas

        lineas_completas.append(
            linea
        )

        cantidad_acciones += len(
            acciones_completas
        )

    primera_linea = lineas_completas[0]

    return {
        "delegacion": delegacion,
        "version": version,
        "region": _primer_valor(
            primera_linea,
            "DIRECCION_REGIONAL",
            "REGION",
        ),
        "bloque": _primer_valor(
            primera_linea,
            "BLOQUE",
        ),
        "lineas": lineas_completas,
        "resumen": {
            "lineas": len(
                lineas_completas
            ),
            "acciones": cantidad_acciones,
            "indicadores": cantidad_indicadores,
        },
    }


# =====================================================
# BÚSQUEDA PRINCIPAL
# =====================================================

def buscar_propuesta(
    codigo_control: str,
    delegacion_pdf: str = "",
    version_pdf: str = "",
) -> Dict:
    """
    Localiza el documento en HISTORIAL_DESCARGAS y
    reconstruye la propuesta correspondiente.

    La delegación y versión leídas del nombre del PDF
    funcionan como respaldo cuando el historial utiliza
    encabezados diferentes o tiene datos incompletos.
    """
    codigo_control = normalizar(
        codigo_control
    ).upper()

    if not codigo_control:
        raise ValueError(
            "El PDF no contiene un código de control válido."
        )

    documento = buscar_documento_por_codigo(
        codigo_control
    )

    if documento:
        delegacion = _primer_valor(
            documento,
            "DELEGACION_POLICIAL",
            "DELEGACION",
        )

        version = _primer_valor(
            documento,
            "VERSION",
        )
    else:
        delegacion = ""
        version = ""

    # Respaldo mediante los datos obtenidos del nombre.
    delegacion = (
        delegacion
        or normalizar(
            delegacion_pdf
        )
    )

    version = (
        version
        or normalizar(
            version_pdf
        )
        or "V1"
    )

    if not delegacion:
        raise ValueError(
            "No fue posible identificar la delegación "
            "correspondiente al PDF."
        )

    propuesta = reconstruir_propuesta(
        delegacion,
        version,
    )

    propuesta[
        "codigo_control_origen"
    ] = codigo_control

    propuesta[
        "documento_historial"
    ] = documento or {}

    propuesta[
        "encontrado_en_historial"
    ] = bool(documento)

    return propuesta
