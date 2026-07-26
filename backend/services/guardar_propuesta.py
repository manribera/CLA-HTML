import re
from typing import Dict, List

from backend.config import (
    SHEET_LINEAS,
    SHEET_ACCIONES,
    SHEET_INDICADORES,
    SHEET_HISTORIAL,
    SHEET_CONTROL_VERSIONES,
    YEAR,
)
from backend.services.sheets import (
    leer_hoja,
    append_rows,
)
from backend.services.utilidades import (
    normalizar,
    obtener_fecha_hora,
)


PREFIJO_LINEA = "LA"


def extraer_numero_id_linea(
    id_linea: str,
) -> int:
    texto = normalizar(id_linea)
    patron = rf"^{PREFIJO_LINEA}-{YEAR}-(\d+)$"

    coincidencia = re.match(
        patron,
        texto,
        flags=re.IGNORECASE,
    )

    if not coincidencia:
        return 0

    try:
        return int(
            coincidencia.group(1)
        )
    except (TypeError, ValueError):
        return 0


def obtener_mayor_consecutivo(
    registros: List[Dict],
) -> int:
    mayor = 0

    for registro in registros:
        numero = extraer_numero_id_linea(
            registro.get(
                "ID_LINEA",
                "",
            )
        )

        if numero > mayor:
            mayor = numero

    return mayor


def construir_id_linea(
    consecutivo: int,
) -> str:
    return (
        f"{PREFIJO_LINEA}-"
        f"{YEAR}-"
        f"{consecutivo:06d}"
    )


def generar_siguientes_ids_linea(
    cantidad: int,
) -> List[str]:
    if cantidad <= 0:
        return []

    registros = leer_hoja(
        SHEET_LINEAS
    )

    ultimo_consecutivo = obtener_mayor_consecutivo(
        registros
    )

    return [
        construir_id_linea(
            ultimo_consecutivo + incremento
        )
        for incremento in range(
            1,
            cantidad + 1,
        )
    ]


def generar_id_accion(
    id_linea: str,
    numero_accion: int,
) -> str:
    return (
        f"{normalizar(id_linea)}-"
        f"A{numero_accion:02d}"
    )


def generar_id_indicador(
    id_accion: str,
    numero_indicador: int,
) -> str:
    return (
        f"{normalizar(id_accion)}-"
        f"I{numero_indicador:02d}"
    )


def preparar_lineas(
    proyecto: Dict,
    usuario: Dict,
    datos_generales: Dict,
) -> List[List]:
    """
    Convierte las líneas leídas del Excel en filas
    listas para LINEAS_ACCION.

    No guarda todavía en Google Sheets.
    """
    lineas = proyecto.get(
        "lineas",
        [],
    )

    if not lineas:
        return []

    ids_linea = generar_siguientes_ids_linea(
        len(lineas)
    )

    fecha_creacion = obtener_fecha_hora()
    filas = []

    estado_inicial = normalizar(
        datos_generales.get(
            "ESTADO_INICIAL",
            "Propuesta de línea",
        )
    )

    if estado_inicial not in {
        "Propuesta de línea",
        "Validada sin observaciones",
    }:
        estado_inicial = (
            "Propuesta de línea"
        )

    # Estos valores deben definirse antes del for.
    tipo_validacion = normalizar(
        datos_generales.get(
            "TIPO_VALIDACION",
            "",
        )
    )

    fecha_validacion = normalizar(
        datos_generales.get(
            "FECHA_VALIDACION",
            "",
        )
    )

    if (
        estado_inicial
        == "Validada sin observaciones"
    ):
        tipo_validacion = (
            tipo_validacion
            or "VALIDADA_EN_SITIO"
        )

        fecha_validacion = (
            fecha_validacion
            or fecha_creacion
        )

    else:
        tipo_validacion = ""
        fecha_validacion = ""

    for indice, linea in enumerate(
        lineas
    ):
        id_linea = ids_linea[indice]

        linea[
            "ID_LINEA_TEMPORAL"
        ] = linea.get(
            "ID_LINEA",
            "",
        )

        linea["ID_LINEA"] = id_linea

        fila = [
            id_linea,
            normalizar(
                datos_generales.get(
                    "DELEGACION_POLICIAL",
                    "",
                )
            ),
            normalizar(
                datos_generales.get(
                    "DIRECCION_REGIONAL",
                    "",
                )
            ),
            normalizar(
                datos_generales.get(
                    "BLOQUE",
                    "",
                )
            ),
            normalizar(
                linea.get(
                    "PROBLEMATICA_PRIORIZADA",
                    "",
                )
            ),
            normalizar(
                linea.get(
                    "PROBLEMATICAS_RELACIONADAS",
                    "",
                )
            ),
            normalizar(
                linea.get(
                    "LINEA_ACCION",
                    "",
                )
            ),
            normalizar(
                usuario.get(
                    "NOMBRE",
                    "",
                )
            ),
            normalizar(
                usuario.get(
                    "CARGO",
                    "",
                )
            ),
            fecha_creacion,
            "V1",
            estado_inicial,
            "",
            "SI",
            tipo_validacion,
            fecha_validacion,
        ]

        filas.append(fila)

    return filas


def preparar_acciones(
    proyecto: Dict,
) -> List[List]:
    filas = []

    for linea in proyecto.get(
        "lineas",
        [],
    ):
        id_linea = normalizar(
            linea.get(
                "ID_LINEA",
                "",
            )
        )

        acciones = linea.get(
            "__ACCIONES__",
            [],
        )

        mapa_ids_accion = {}

        for numero_accion, accion in enumerate(
            acciones,
            start=1,
        ):
            id_accion_temporal = normalizar(
                accion.get(
                    "ID_ACCION_TEMPORAL",
                    "",
                )
                or accion.get(
                    "ID_ACCION",
                    "",
                )
            )

            id_accion = generar_id_accion(
                id_linea,
                numero_accion,
            )

            accion[
                "ID_ACCION_TEMPORAL"
            ] = id_accion_temporal

            accion["ID_ACCION"] = id_accion

            if id_accion_temporal:
                mapa_ids_accion[
                    id_accion_temporal
                ] = id_accion

            filas.append(
                [
                    id_accion,
                    id_linea,
                    normalizar(
                        accion.get(
                            "ACCION_ESTRATEGICA",
                            "",
                        )
                    ),
                    normalizar(
                        accion.get(
                            "LIDER_ESTRATEGICO",
                            "",
                        )
                    ),
                    normalizar(
                        accion.get(
                            "COGESTORES",
                            "",
                        )
                    ),
                ]
            )

        linea[
            "__MAPA_IDS_ACCION__"
        ] = mapa_ids_accion

    return filas


def preparar_indicadores(
    proyecto: Dict,
) -> List[List]:
    filas = []

    for linea in proyecto.get(
        "lineas",
        [],
    ):
        mapa_ids = linea.get(
            "__MAPA_IDS_ACCION__",
            {},
        )

        indicadores = linea.get(
            "__INDICADORES__",
            [],
        )

        contador_por_accion = {}

        for indicador in indicadores:
            id_accion_temporal = normalizar(
                indicador.get(
                    "ID_ACCION_TEMPORAL",
                    "",
                )
                or indicador.get(
                    "ID_ACCION",
                    "",
                )
            )

            id_accion = mapa_ids.get(
                id_accion_temporal,
                "",
            )

            if not id_accion:
                continue

            indicador[
                "ID_ACCION_TEMPORAL"
            ] = id_accion_temporal

            contador_por_accion.setdefault(
                id_accion,
                0,
            )

            contador_por_accion[
                id_accion
            ] += 1

            numero_indicador = contador_por_accion[
                id_accion
            ]

            id_indicador = generar_id_indicador(
                id_accion,
                numero_indicador,
            )

            filas.append(
                [
                    id_indicador,
                    id_accion,
                    normalizar(
                        indicador.get(
                            "INDICADOR",
                            "",
                        )
                    ),
                    normalizar(
                        indicador.get(
                            "META",
                            "",
                        )
                    ),
                    normalizar(
                        indicador.get(
                            "FUENTE_VERIFICACION",
                            "",
                        )
                    ),
                ]
            )

    return filas


def preparar_historial_lineas(
    proyecto: Dict,
    usuario: Dict,
    datos_generales: Dict,
) -> List[List]:
    filas = []
    fecha_registro = obtener_fecha_hora()

    delegacion = normalizar(
        datos_generales.get(
            "DELEGACION_POLICIAL",
            "",
        )
    )

    archivo_origen = normalizar(
        proyecto.get(
            "archivo",
            "",
        )
    )

    tipo_cambio = normalizar(
        datos_generales.get(
            "TIPO_CAMBIO_INICIAL",
            "Creación inicial",
        )
    )

    estado = normalizar(
        datos_generales.get(
            "ESTADO_INICIAL",
            "Propuesta de línea",
        )
    )

    for linea in proyecto.get(
        "lineas",
        [],
    ):
        id_linea = normalizar(
            linea.get(
                "ID_LINEA",
                "",
            )
        )

        if not id_linea:
            continue

        filas.append(
            [
                f"HIST-{id_linea}-V1",
                fecha_registro,
                delegacion,
                id_linea,
                "V1",
                tipo_cambio,
                estado,
                normalizar(
                    usuario.get(
                        "NOMBRE",
                        "",
                    )
                ),
                normalizar(
                    usuario.get(
                        "CARGO",
                        "",
                    )
                ),
                archivo_origen,
            ]
        )

    return filas


def preparar_control_versiones(
    proyecto: Dict,
    usuario: Dict,
    datos_generales: Dict,
) -> List[List]:
    filas = []
    fecha_version = obtener_fecha_hora()

    delegacion = normalizar(
        datos_generales.get(
            "DELEGACION_POLICIAL",
            "",
        )
    )

    estado = normalizar(
        datos_generales.get(
            "ESTADO_INICIAL",
            "Propuesta de línea",
        )
    )

    tipo_documento = normalizar(
        datos_generales.get(
            "TIPO_DOCUMENTO_INICIAL",
            "Propuesta para revisión",
        )
    )

    for linea in proyecto.get(
        "lineas",
        [],
    ):
        id_linea = normalizar(
            linea.get(
                "ID_LINEA",
                "",
            )
        )

        if not id_linea:
            continue

        filas.append(
            [
                f"CTRL-{id_linea}-V1",
                fecha_version,
                delegacion,
                "V1",
                tipo_documento,
                estado,
                normalizar(
                    usuario.get(
                        "NOMBRE",
                        "",
                    )
                ),
                normalizar(
                    usuario.get(
                        "CARGO",
                        "",
                    )
                ),
            ]
        )

    return filas


def guardar_proyecto(
    proyecto: Dict,
    usuario: Dict,
    datos_generales: Dict,
) -> Dict:
    if not proyecto:
        raise ValueError(
            "No existe una propuesta analizada para guardar."
        )

    if not proyecto.get("ok"):
        raise ValueError(
            "La propuesta contiene errores y no puede guardarse."
        )

    lineas = proyecto.get(
        "lineas",
        [],
    )

    if not lineas:
        raise ValueError(
            "La propuesta no contiene líneas de acción."
        )

    delegacion = normalizar(
        datos_generales.get(
            "DELEGACION_POLICIAL",
            "",
        )
    )

    region = normalizar(
        datos_generales.get(
            "DIRECCION_REGIONAL",
            "",
        )
    )

    bloque = normalizar(
        datos_generales.get(
            "BLOQUE",
            "",
        )
    )

    estado_inicial = normalizar(
        datos_generales.get(
            "ESTADO_INICIAL",
            "",
        )
    )

    if not delegacion:
        raise ValueError(
            "Debe indicar la delegación policial."
        )

    if not region:
        raise ValueError(
            "Debe indicar la dirección regional."
        )

    if bloque not in {
        "A",
        "B",
    }:
        raise ValueError(
            "El bloque debe ser A o B."
        )

    if estado_inicial not in {
        "Propuesta de línea",
        "Validada sin observaciones",
    }:
        raise ValueError(
            "La condición inicial de la propuesta no es válida."
        )

    filas_lineas = preparar_lineas(
        proyecto,
        usuario,
        datos_generales,
    )

    filas_acciones = preparar_acciones(
        proyecto
    )

    filas_indicadores = preparar_indicadores(
        proyecto
    )

    filas_historial = preparar_historial_lineas(
        proyecto,
        usuario,
        datos_generales,
    )

    filas_control_versiones = preparar_control_versiones(
        proyecto,
        usuario,
        datos_generales,
    )

    if not filas_lineas:
        raise ValueError(
            "No se generaron filas para LINEAS_ACCION."
        )

    if not filas_acciones:
        raise ValueError(
            "No se generaron filas para ACCIONES_ESTRATEGICAS."
        )

    if not filas_indicadores:
        raise ValueError(
            "No se generaron filas para INDICADORES_METAS."
        )

    if not filas_historial:
        raise ValueError(
            "No se generaron filas para HISTORIAL_LINEAS."
        )

    if not filas_control_versiones:
        raise ValueError(
            "No se generaron filas para CONTROL_VERSIONES_STL_APP."
        )

    append_rows(
        SHEET_LINEAS,
        filas_lineas,
    )

    append_rows(
        SHEET_ACCIONES,
        filas_acciones,
    )

    append_rows(
        SHEET_INDICADORES,
        filas_indicadores,
    )

    append_rows(
        SHEET_HISTORIAL,
        filas_historial,
    )

    append_rows(
        SHEET_CONTROL_VERSIONES,
        filas_control_versiones,
    )

    return {
        "ok": True,
        "delegacion": delegacion,
        "region": region,
        "bloque": bloque,
        "estado_inicial": estado_inicial,
        "lineas_guardadas": len(
            filas_lineas
        ),
        "acciones_guardadas": len(
            filas_acciones
        ),
        "indicadores_guardados": len(
            filas_indicadores
        ),
        "historial_guardado": len(
            filas_historial
        ),
        "control_versiones_guardado": len(
            filas_control_versiones
        ),
        "ids_linea": [
            fila[0]
            for fila in filas_lineas
        ],
    }
