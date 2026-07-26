import copy
import json
import re
from typing import Dict, List, Tuple

from backend.services.borrador_mejoras import (
    obtener_borradores_codigo,
)
from backend.services.utilidades import normalizar


# =====================================================
# UTILIDADES
# =====================================================

def calcular_version_siguiente(
    version_actual: str,
) -> str:
    """
    Convierte:

    V1 -> V2
    V2 -> V3
    V10 -> V11
    """
    version = normalizar(
        version_actual
    ).upper()

    coincidencia = re.fullmatch(
        r"V(\d+)",
        version,
    )

    if not coincidencia:
        return "V2"

    numero = int(
        coincidencia.group(1)
    )

    return f"V{numero + 1}"


def _leer_datos_modificados(
    valor,
) -> Dict:
    """
    Convierte DATOS_MODIFICADOS desde JSON
    a un diccionario de Python.
    """
    if isinstance(
        valor,
        dict,
    ):
        return dict(valor)

    texto = str(
        valor or ""
    ).strip()

    if not texto:
        return {}

    try:
        datos = json.loads(
            texto
        )

    except json.JSONDecodeError as exc:
        raise ValueError(
            "Uno de los borradores contiene "
            "DATOS_MODIFICADOS con formato inválido."
        ) from exc

    if not isinstance(
        datos,
        dict,
    ):
        raise ValueError(
            "DATOS_MODIFICADOS debe contener "
            "un objeto JSON."
        )

    return datos


def _es_atendida(
    borrador: Dict,
) -> bool:
    return normalizar(
        borrador.get(
            "ESTADO_MEJORA",
            "",
        )
    ).upper() == "ATENDIDA"


def _buscar_linea_por_id(
    lineas: List[Dict],
    id_linea: str,
) -> Dict | None:
    id_buscado = normalizar(
        id_linea
    )

    for linea in lineas:
        if normalizar(
            linea.get(
                "ID_LINEA",
                "",
            )
        ) == id_buscado:
            return linea

    return None


def _buscar_accion_por_id(
    lineas: List[Dict],
    id_accion: str,
) -> Tuple[Dict | None, Dict | None]:
    id_buscado = normalizar(
        id_accion
    )

    for linea in lineas:
        for accion in linea.get(
            "__ACCIONES__",
            [],
        ):
            if normalizar(
                accion.get(
                    "ID_ACCION",
                    "",
                )
            ) == id_buscado:
                return linea, accion

    return None, None


def _buscar_indicador_por_id(
    lineas: List[Dict],
    id_indicador: str,
) -> Tuple[
    Dict | None,
    Dict | None,
    Dict | None,
]:
    id_buscado = normalizar(
        id_indicador
    )

    for linea in lineas:
        for accion in linea.get(
            "__ACCIONES__",
            [],
        ):
            for indicador in accion.get(
                "__INDICADORES__",
                [],
            ):
                if normalizar(
                    indicador.get(
                        "ID_INDICADOR",
                        "",
                    )
                ) == id_buscado:
                    return (
                        linea,
                        accion,
                        indicador,
                    )

    return None, None, None


def _aplicar_campos_permitidos(
    registro: Dict,
    datos: Dict,
    campos_permitidos: set,
) -> List[str]:
    """
    Aplica únicamente campos permitidos y devuelve
    la lista de campos efectivamente procesados.
    """
    campos_aplicados = []

    for campo in campos_permitidos:
        if campo not in datos:
            continue

        registro[campo] = normalizar(
            datos.get(
                campo,
                "",
            )
        )

        campos_aplicados.append(
            campo
        )

    return campos_aplicados


# =====================================================
# APLICACIÓN POR TIPO DE ELEMENTO
# =====================================================

def _aplicar_mejora_linea(
    lineas: List[Dict],
    borrador: Dict,
    datos: Dict,
) -> Dict:
    id_elemento = normalizar(
        borrador.get(
            "ID_ELEMENTO_ORIGEN",
            "",
        )
    )

    linea = _buscar_linea_por_id(
        lineas,
        id_elemento,
    )

    if not linea:
        return {
            "ok": False,
            "tipo": "LINEA",
            "id_elemento": id_elemento,
            "mensaje": (
                "No se encontró la línea original."
            ),
        }

    campos = _aplicar_campos_permitidos(
        linea,
        datos,
        {
            "PROBLEMATICA_PRIORIZADA",
            "LINEA_ACCION",
        },
    )

    return {
        "ok": True,
        "tipo": "LINEA",
        "id_elemento": id_elemento,
        "campos": campos,
    }


def _aplicar_mejora_accion(
    lineas: List[Dict],
    borrador: Dict,
    datos: Dict,
) -> Dict:
    id_elemento = normalizar(
        borrador.get(
            "ID_ELEMENTO_ORIGEN",
            "",
        )
    )

    _, accion = _buscar_accion_por_id(
        lineas,
        id_elemento,
    )

    if not accion:
        return {
            "ok": False,
            "tipo": "ACCION",
            "id_elemento": id_elemento,
            "mensaje": (
                "No se encontró la acción original."
            ),
        }

    campos = _aplicar_campos_permitidos(
        accion,
        datos,
        {
            "ACCION_ESTRATEGICA",
            "LIDER_ESTRATEGICO",
            "COGESTORES",
        },
    )

    return {
        "ok": True,
        "tipo": "ACCION",
        "id_elemento": id_elemento,
        "campos": campos,
    }


def _aplicar_mejora_indicador(
    lineas: List[Dict],
    borrador: Dict,
    datos: Dict,
) -> Dict:
    id_elemento = normalizar(
        borrador.get(
            "ID_ELEMENTO_ORIGEN",
            "",
        )
    )

    _, _, indicador = (
        _buscar_indicador_por_id(
            lineas,
            id_elemento,
        )
    )

    if not indicador:
        return {
            "ok": False,
            "tipo": "INDICADOR",
            "id_elemento": id_elemento,
            "mensaje": (
                "No se encontró el indicador original."
            ),
        }

    campos = _aplicar_campos_permitidos(
        indicador,
        datos,
        {
            "INDICADOR",
            "META",
            "FUENTE_VERIFICACION",
        },
    )

    return {
        "ok": True,
        "tipo": "INDICADOR",
        "id_elemento": id_elemento,
        "campos": campos,
    }


# =====================================================
# COMPATIBILIDAD CON EL GUARDADO
# =====================================================

def _preparar_estructura_para_version(
    propuesta: Dict,
) -> Dict:
    """
    Prepara una copia completa de la propuesta para que
    posteriormente pueda convertirse en V2/V3.

    Conserva los identificadores originales como referencia.
    """
    proyecto = copy.deepcopy(
        propuesta
    )

    for linea in proyecto.get(
        "lineas",
        [],
    ):
        id_linea_original = normalizar(
            linea.get(
                "ID_LINEA",
                "",
            )
        )

        linea[
            "ID_LINEA_ORIGINAL"
        ] = id_linea_original

        linea[
            "ID_LINEA_TEMPORAL"
        ] = id_linea_original

        indicadores_linea = []

        for accion in linea.get(
            "__ACCIONES__",
            [],
        ):
            id_accion_original = normalizar(
                accion.get(
                    "ID_ACCION",
                    "",
                )
            )

            accion[
                "ID_ACCION_ORIGINAL"
            ] = id_accion_original

            accion[
                "ID_ACCION_TEMPORAL"
            ] = id_accion_original

            for indicador in accion.get(
                "__INDICADORES__",
                [],
            ):
                id_indicador_original = normalizar(
                    indicador.get(
                        "ID_INDICADOR",
                        "",
                    )
                )

                indicador[
                    "ID_INDICADOR_ORIGINAL"
                ] = id_indicador_original

                indicador[
                    "ID_ACCION_TEMPORAL"
                ] = id_accion_original

                indicadores_linea.append(
                    indicador
                )

        # guardar_propuesta.py trabaja con una lista
        # plana de indicadores dentro de cada línea.
        linea[
            "__INDICADORES__"
        ] = indicadores_linea

    proyecto[
        "ok"
    ] = True

    return proyecto


# =====================================================
# FUNCIÓN PRINCIPAL
# =====================================================

def aplicar_mejoras_a_propuesta(
    propuesta_original: Dict,
    codigo_control: str,
    version_origen: str,
) -> Dict:
    """
    Aplica en memoria los borradores ATENDIDOS de
    MEJORAS_LINEAS sobre una copia de la propuesta.

    No escribe en Google Sheets.
    No modifica la versión original.
    No crea aún la nueva versión.
    """
    if not propuesta_original:
        raise ValueError(
            "No se recibió la propuesta original."
        )

    codigo_control = normalizar(
        codigo_control
    ).upper()

    if not codigo_control:
        raise ValueError(
            "No se recibió el código de control."
        )

    borradores = obtener_borradores_codigo(
        codigo_control
    )

    if not borradores:
        raise ValueError(
            "No existen borradores asociados "
            "al código de control."
        )

    borradores_atendidos = [
        borrador
        for borrador in borradores
        if _es_atendida(
            borrador
        )
    ]

    if not borradores_atendidos:
        raise ValueError(
            "No existen mejoras atendidas para aplicar."
        )

    proyecto = _preparar_estructura_para_version(
        propuesta_original
    )

    lineas = proyecto.get(
        "lineas",
        [],
    )

    resultados = []

    for borrador in borradores_atendidos:
        tipo = normalizar(
            borrador.get(
                "TIPO_ELEMENTO",
                "",
            )
        ).upper()

        datos = _leer_datos_modificados(
            borrador.get(
                "DATOS_MODIFICADOS",
                "",
            )
        )

        if tipo == "LINEA":
            resultado = _aplicar_mejora_linea(
                lineas,
                borrador,
                datos,
            )

        elif tipo == "ACCION":
            resultado = _aplicar_mejora_accion(
                lineas,
                borrador,
                datos,
            )

        elif tipo == "INDICADOR":
            resultado = _aplicar_mejora_indicador(
                lineas,
                borrador,
                datos,
            )

        else:
            resultado = {
                "ok": False,
                "tipo": tipo,
                "id_elemento": normalizar(
                    borrador.get(
                        "ID_ELEMENTO_ORIGEN",
                        "",
                    )
                ),
                "mensaje": (
                    "Tipo de elemento no reconocido."
                ),
            }

        resultado[
            "id_mejora"
        ] = normalizar(
            borrador.get(
                "ID_MEJORA",
                "",
            )
        )

        resultados.append(
            resultado
        )

    errores = [
        resultado
        for resultado in resultados
        if not resultado.get(
            "ok"
        )
    ]

    if errores:
        detalle = "\n".join(
            (
                f"- {error.get('tipo', '')}: "
                f"{error.get('id_elemento', '')} — "
                f"{error.get('mensaje', '')}"
            )
            for error in errores
        )

        raise ValueError(
            "No fue posible aplicar todas las mejoras:\n"
            f"{detalle}"
        )

    version_nueva = calcular_version_siguiente(
        version_origen
    )

    proyecto[
        "version_origen"
    ] = normalizar(
        version_origen
    ).upper()

    proyecto[
        "version_nueva"
    ] = version_nueva

    proyecto[
        "codigo_control_origen"
    ] = codigo_control

    proyecto[
        "resultado_mejoras"
    ] = resultados

    proyecto[
        "cantidad_mejoras_aplicadas"
    ] = len(
        resultados
    )

    return proyecto
