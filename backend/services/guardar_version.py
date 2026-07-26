import json
from typing import Dict, List, Tuple

from backend.config import (
    SHEET_LINEAS,
    SHEET_ACCIONES,
    SHEET_INDICADORES,
    SHEET_HISTORIAL,
    SHEET_CONTROL_VERSIONES,
    SHEET_MEJORAS,
)

from backend.services.guardar_propuesta import (
    generar_siguientes_ids_linea,
    generar_id_accion,
    generar_id_indicador,
)

from backend.services.sheets import (
    leer_hoja,
    leer_headers,
    append_rows,
    update_row,
)

from backend.services.utilidades import (
    normalizar,
    obtener_fecha_hora,
)


# =====================================================
# UTILIDADES GENERALES
# =====================================================

def _numero_version(
    version: str,
) -> int:
    texto = normalizar(
        version
    ).upper()

    if not texto.startswith("V"):
        return 1

    try:
        return int(
            texto[1:]
        )
    except (TypeError, ValueError):
        return 1


def _construir_fila_segun_headers(
    headers: List[str],
    datos: Dict,
) -> List:
    """
    Construye una fila respetando exactamente el orden
    real de los encabezados de Google Sheets.
    """
    return [
        datos.get(
            header,
            "",
        )
        for header in headers
    ]


def _obtener_indicadores_linea(
    linea: Dict,
) -> List[Dict]:
    """
    Acepta ambas estructuras:

    1. Indicadores planos en:
       linea["__INDICADORES__"]

    2. Indicadores dentro de cada acción:
       accion["__INDICADORES__"]
    """
    indicadores_planos = linea.get(
        "__INDICADORES__",
        [],
    )

    if indicadores_planos:
        return indicadores_planos

    indicadores = []

    for accion in linea.get(
        "__ACCIONES__",
        [],
    ):
        id_accion = normalizar(
            accion.get(
                "ID_ACCION",
                "",
            )
        )

        for indicador in accion.get(
            "__INDICADORES__",
            [],
        ):
            copia = dict(
                indicador
            )

            copia[
                "ID_ACCION"
            ] = normalizar(
                copia.get(
                    "ID_ACCION",
                    "",
                )
                or id_accion
            )

            copia[
                "ID_ACCION_TEMPORAL"
            ] = normalizar(
                copia.get(
                    "ID_ACCION_TEMPORAL",
                    "",
                )
                or id_accion
            )

            indicadores.append(
                copia
            )

    return indicadores


# =====================================================
# CONTROLAR Y DESACTIVAR VERSIONES
# =====================================================

def _obtener_delegacion_proyecto(
    proyecto: Dict,
) -> str:
    delegacion = normalizar(
        proyecto.get(
            "delegacion",
            "",
        )
    )

    if delegacion:
        return delegacion

    for linea in proyecto.get(
        "lineas",
        [],
    ):
        delegacion = normalizar(
            linea.get(
                "DELEGACION_POLICIAL",
                "",
            )
        )

        if delegacion:
            return delegacion

    raise ValueError(
        "No se pudo determinar la delegación de la propuesta."
    )


def _verificar_version_no_duplicada(
    delegacion: str,
    version_nueva: str,
):
    """
    Evita que un segundo clic o una ejecución repetida
    vuelva a crear la misma versión para la delegación.
    """
    registros = leer_hoja(
        SHEET_LINEAS
    )

    coincidencias = [
        registro
        for registro in registros
        if normalizar(
            registro.get(
                "DELEGACION_POLICIAL",
                "",
            )
        ) == normalizar(delegacion)
        and normalizar(
            registro.get(
                "VERSION",
                "",
            )
        ).upper() == normalizar(
            version_nueva
        ).upper()
    ]

    if coincidencias:
        raise ValueError(
            f"La versión {version_nueva} ya existe para "
            f"{delegacion}. No se creó una versión duplicada."
        )


def _desactivar_otras_lineas_activas(
    delegacion: str,
    ids_linea_nuevos: List[str],
):
    """
    Después de guardar correctamente la nueva versión,
    deja activas únicamente sus líneas y desactiva cualquier
    otra línea activa de la misma delegación.

    Esto corrige el problema de varias V1/V2/V3 activas
    simultáneamente.
    """
    registros = leer_hoja(
        SHEET_LINEAS
    )

    headers = leer_headers(
        SHEET_LINEAS
    )

    if not headers:
        raise ValueError(
            "LINEAS_ACCION no contiene encabezados."
        )

    if "VERSION_ACTIVA" not in headers:
        raise ValueError(
            "No existe la columna VERSION_ACTIVA "
            "en LINEAS_ACCION."
        )

    delegacion_buscada = normalizar(
        delegacion
    )

    ids_nuevos = {
        normalizar(id_linea)
        for id_linea in ids_linea_nuevos
        if normalizar(id_linea)
    }

    for numero_fila, registro in enumerate(
        registros,
        start=2,
    ):
        delegacion_fila = normalizar(
            registro.get(
                "DELEGACION_POLICIAL",
                "",
            )
        )

        if delegacion_fila != delegacion_buscada:
            continue

        id_linea = normalizar(
            registro.get(
                "ID_LINEA",
                "",
            )
        )

        version_activa = normalizar(
            registro.get(
                "VERSION_ACTIVA",
                "",
            )
        ).upper()

        debe_estar_activa = (
            id_linea in ids_nuevos
        )

        nuevo_estado = (
            "SI"
            if debe_estar_activa
            else "NO"
        )

        if version_activa == nuevo_estado:
            continue

        registro_actualizado = dict(
            registro
        )

        registro_actualizado[
            "VERSION_ACTIVA"
        ] = nuevo_estado

        fila_actualizada = (
            _construir_fila_segun_headers(
                headers,
                registro_actualizado,
            )
        )

        update_row(
            SHEET_LINEAS,
            numero_fila,
            fila_actualizada,
        )


# =====================================================
# PREPARAR NUEVAS LÍNEAS
# =====================================================

def _preparar_lineas_version(
    proyecto: Dict,
    usuario: Dict,
) -> Tuple[
    List[List],
    Dict[str, str],
]:
    lineas = proyecto.get(
        "lineas",
        [],
    )

    if not lineas:
        raise ValueError(
            "El proyecto no contiene líneas."
        )

    version_nueva = normalizar(
        proyecto.get(
            "version_nueva",
            "",
        )
    ).upper()

    if not version_nueva:
        raise ValueError(
            "No se indicó la nueva versión."
        )

    headers = leer_headers(
        SHEET_LINEAS
    )

    ids_nuevos = generar_siguientes_ids_linea(
        len(lineas)
    )

    fecha_creacion = obtener_fecha_hora()

    filas = []
    mapa_lineas = {}

    for indice, linea in enumerate(
        lineas
    ):
        id_linea_original = normalizar(
            linea.get(
                "ID_LINEA_ORIGINAL",
                "",
            )
            or linea.get(
                "ID_LINEA_TEMPORAL",
                "",
            )
            or linea.get(
                "ID_LINEA",
                "",
            )
        )

        if not id_linea_original:
            raise ValueError(
                "Una línea no contiene su "
                "ID_LINEA original."
            )

        id_linea_nueva = ids_nuevos[
            indice
        ]

        mapa_lineas[
            id_linea_original
        ] = id_linea_nueva

        datos = {
            "ID_LINEA": id_linea_nueva,
            "DELEGACION_POLICIAL": normalizar(
                linea.get(
                    "DELEGACION_POLICIAL",
                    "",
                )
                or proyecto.get(
                    "delegacion",
                    "",
                )
            ),
            "DIRECCION_REGIONAL": normalizar(
                linea.get(
                    "DIRECCION_REGIONAL",
                    "",
                )
                or proyecto.get(
                    "region",
                    "",
                )
            ),
            "BLOQUE": normalizar(
                linea.get(
                    "BLOQUE",
                    "",
                )
                or proyecto.get(
                    "bloque",
                    "",
                )
            ),
            "PROBLEMATICA_PRIORIZADA": normalizar(
                linea.get(
                    "PROBLEMATICA_PRIORIZADA",
                    "",
                )
            ),
            "PROBLEMATICAS_RELACIONADAS": normalizar(
                linea.get(
                    "PROBLEMATICAS_RELACIONADAS",
                    "",
                )
            ),
            "LINEA_ACCION": normalizar(
                linea.get(
                    "LINEA_ACCION",
                    "",
                )
            ),
            "CREADO_POR": normalizar(
                usuario.get(
                    "NOMBRE",
                    "",
                )
            ),
            "CARGO_CREADOR": normalizar(
                usuario.get(
                    "CARGO",
                    "",
                )
            ),
            "FECHA_CREACION": fecha_creacion,
            "VERSION": version_nueva,
            "ESTADO_CONSTRUCCION": (
                "Observaciones atendidas"
            ),
            "ID_LINEA_ORIGEN": id_linea_original,
            "VERSION_ACTIVA": "SI",
            "TIPO_VALIDACION": "",
            "FECHA_VALIDACION": "",
        }

        filas.append(
            _construir_fila_segun_headers(
                headers,
                datos,
            )
        )

    return filas, mapa_lineas


# =====================================================
# PREPARAR NUEVAS ACCIONES
# =====================================================

def _preparar_acciones_version(
    proyecto: Dict,
    mapa_lineas: Dict[str, str],
) -> Tuple[
    List[List],
    Dict[str, str],
]:
    headers = leer_headers(
        SHEET_ACCIONES
    )

    filas = []
    mapa_acciones = {}

    for linea in proyecto.get(
        "lineas",
        [],
    ):
        id_linea_original = normalizar(
            linea.get(
                "ID_LINEA_ORIGINAL",
                "",
            )
            or linea.get(
                "ID_LINEA_TEMPORAL",
                "",
            )
            or linea.get(
                "ID_LINEA",
                "",
            )
        )

        id_linea_nueva = mapa_lineas.get(
            id_linea_original,
            "",
        )

        if not id_linea_nueva:
            raise ValueError(
                "No se encontró el nuevo ID "
                f"para la línea {id_linea_original}."
            )

        acciones = linea.get(
            "__ACCIONES__",
            [],
        )

        for numero_accion, accion in enumerate(
            acciones,
            start=1,
        ):
            id_accion_original = normalizar(
                accion.get(
                    "ID_ACCION_ORIGINAL",
                    "",
                )
                or accion.get(
                    "ID_ACCION_TEMPORAL",
                    "",
                )
                or accion.get(
                    "ID_ACCION",
                    "",
                )
            )

            if not id_accion_original:
                raise ValueError(
                    "Una acción no contiene "
                    "su identificador original."
                )

            id_accion_nueva = generar_id_accion(
                id_linea_nueva,
                numero_accion,
            )

            mapa_acciones[
                id_accion_original
            ] = id_accion_nueva

            datos = {
                "ID_ACCION": id_accion_nueva,
                "ID_LINEA": id_linea_nueva,
                "ACCION_ESTRATEGICA": normalizar(
                    accion.get(
                        "ACCION_ESTRATEGICA",
                        "",
                    )
                ),
                "LIDER_ESTRATEGICO": normalizar(
                    accion.get(
                        "LIDER_ESTRATEGICO",
                        "",
                    )
                ),
                "COGESTORES": normalizar(
                    accion.get(
                        "COGESTORES",
                        "",
                    )
                ),
            }

            filas.append(
                _construir_fila_segun_headers(
                    headers,
                    datos,
                )
            )

    return filas, mapa_acciones


# =====================================================
# PREPARAR NUEVOS INDICADORES
# =====================================================

def _preparar_indicadores_version(
    proyecto: Dict,
    mapa_acciones: Dict[str, str],
) -> List[List]:
    headers = leer_headers(
        SHEET_INDICADORES
    )

    filas = []

    contador_por_accion = {}

    for linea in proyecto.get(
        "lineas",
        [],
    ):
        indicadores = _obtener_indicadores_linea(
            linea
        )

        for indicador in indicadores:
            id_accion_original = normalizar(
                indicador.get(
                    "ID_ACCION_ORIGINAL",
                    "",
                )
                or indicador.get(
                    "ID_ACCION_TEMPORAL",
                    "",
                )
                or indicador.get(
                    "ID_ACCION",
                    "",
                )
            )

            id_accion_nueva = mapa_acciones.get(
                id_accion_original,
                "",
            )

            if not id_accion_nueva:
                raise ValueError(
                    "No se pudo relacionar un indicador "
                    "con su nueva acción. "
                    f"Acción original: {id_accion_original}"
                )

            contador_por_accion.setdefault(
                id_accion_nueva,
                0,
            )

            contador_por_accion[
                id_accion_nueva
            ] += 1

            numero_indicador = (
                contador_por_accion[
                    id_accion_nueva
                ]
            )

            id_indicador_nuevo = (
                generar_id_indicador(
                    id_accion_nueva,
                    numero_indicador,
                )
            )

            datos = {
                "ID_INDICADOR": id_indicador_nuevo,
                "ID_ACCION": id_accion_nueva,
                "INDICADOR": normalizar(
                    indicador.get(
                        "INDICADOR",
                        "",
                    )
                ),
                "META": normalizar(
                    indicador.get(
                        "META",
                        "",
                    )
                ),
                "FUENTE_VERIFICACION": normalizar(
                    indicador.get(
                        "FUENTE_VERIFICACION",
                        "",
                    )
                ),
            }

            filas.append(
                _construir_fila_segun_headers(
                    headers,
                    datos,
                )
            )

    return filas


# =====================================================
# HISTORIAL
# =====================================================

def _preparar_historial_version(
    proyecto: Dict,
    usuario: Dict,
    mapa_lineas: Dict[str, str],
) -> List[List]:
    headers = leer_headers(
        SHEET_HISTORIAL
    )

    fecha = obtener_fecha_hora()

    version_nueva = normalizar(
        proyecto.get(
            "version_nueva",
            "",
        )
    ).upper()

    filas = []

    for linea in proyecto.get(
        "lineas",
        [],
    ):
        id_linea_original = normalizar(
            linea.get(
                "ID_LINEA_ORIGINAL",
                "",
            )
            or linea.get(
                "ID_LINEA",
                "",
            )
        )

        id_linea_nueva = mapa_lineas.get(
            id_linea_original,
            "",
        )

        datos = {
            "ID_HISTORIAL": (
                f"HIST-{id_linea_nueva}-"
                f"{version_nueva}"
            ),
            "FECHA_REGISTRO": fecha,
            "DELEGACION": normalizar(
                linea.get(
                    "DELEGACION_POLICIAL",
                    "",
                )
                or proyecto.get(
                    "delegacion",
                    "",
                )
            ),
            "ID_LINEA": id_linea_nueva,
            "VERSION": version_nueva,
            "TIPO_CAMBIO": "Nueva versión por observaciones atendidas",
            "ESTADO": "Observaciones atendidas",
            "USUARIO": normalizar(
                usuario.get(
                    "NOMBRE",
                    "",
                )
            ),
            "CARGO": normalizar(
                usuario.get(
                    "CARGO",
                    "",
                )
            ),
            "ARCHIVO_ORIGEN": normalizar(
                proyecto.get(
                    "archivo",
                    "",
                )
            ),
        }

        filas.append(
            _construir_fila_segun_headers(
                headers,
                datos,
            )
        )

    return filas


# =====================================================
# CONTROL DE VERSIONES
# =====================================================

def _preparar_control_version(
    proyecto: Dict,
    usuario: Dict,
    mapa_lineas: Dict[str, str],
) -> List[List]:
    headers = leer_headers(
        SHEET_CONTROL_VERSIONES
    )

    fecha = obtener_fecha_hora()

    version_nueva = normalizar(
        proyecto.get(
            "version_nueva",
            "",
        )
    ).upper()

    filas = []

    for linea in proyecto.get(
        "lineas",
        [],
    ):
        id_linea_original = normalizar(
            linea.get(
                "ID_LINEA_ORIGINAL",
                "",
            )
            or linea.get(
                "ID_LINEA",
                "",
            )
        )

        id_linea_nueva = mapa_lineas.get(
            id_linea_original,
            "",
        )

        datos = {
            "ID_REGISTRO": (
                f"CTRL-{id_linea_nueva}-"
                f"{version_nueva}"
            ),
            "FECHA_VERSION": fecha,
            "DELEGACION": normalizar(
                linea.get(
                    "DELEGACION_POLICIAL",
                    "",
                )
                or proyecto.get(
                    "delegacion",
                    "",
                )
            ),
            "VERSION": version_nueva,
            "TIPO_DOCUMENTO": (
                "Propuesta corregida para versión final"
            ),
            "ESTADO": "Observaciones atendidas",
            "USUARIO": normalizar(
                usuario.get(
                    "NOMBRE",
                    "",
                )
            ),
            "CARGO": normalizar(
                usuario.get(
                    "CARGO",
                    "",
                )
            ),
            "VALIDADO_POR": "",
            "CARGO_VALIDADOR": "",
            "INSTITUCION_VALIDADORA": "",
            "FECHA_VALIDACION": "",
        }

        filas.append(
            _construir_fila_segun_headers(
                headers,
                datos,
            )
        )

    return filas


# =====================================================
# ACTUALIZAR MEJORAS_LINEAS
# =====================================================

def _actualizar_mejoras_aplicadas(
    codigo_control: str,
    version_nueva: str,
    mapa_lineas: Dict[str, str],
):
    registros = leer_hoja(
        SHEET_MEJORAS
    )

    headers = leer_headers(
        SHEET_MEJORAS
    )

    codigo_buscado = normalizar(
        codigo_control
    ).upper()

    for numero_fila, registro in enumerate(
        registros,
        start=2,
    ):
        codigo_registro = normalizar(
            registro.get(
                "CODIGO_CONTROL_ORIGEN",
                "",
            )
        ).upper()

        estado = normalizar(
            registro.get(
                "ESTADO_MEJORA",
                "",
            )
        ).upper()

        if codigo_registro != codigo_buscado:
            continue

        if estado != "ATENDIDA":
            continue

        id_linea_original = normalizar(
            registro.get(
                "ID_LINEA_ORIGEN",
                "",
            )
        )

        id_linea_nueva = mapa_lineas.get(
            id_linea_original,
            "",
        )

        registro_actualizado = dict(
            registro
        )

        registro_actualizado[
            "ID_LINEA_NUEVA"
        ] = id_linea_nueva

        registro_actualizado[
            "VERSION_NUEVA"
        ] = version_nueva

        fila_actualizada = (
            _construir_fila_segun_headers(
                headers,
                registro_actualizado,
            )
        )

        update_row(
            SHEET_MEJORAS,
            numero_fila,
            fila_actualizada,
        )


# =====================================================
# FUNCIÓN PRINCIPAL
# =====================================================

def guardar_nueva_version(
    proyecto: Dict,
    usuario: Dict,
) -> Dict:
    """
    Guarda una nueva versión completa de la propuesta.

    Recibe el resultado producido por:

        aplicar_mejoras_a_propuesta()

    Ejecuta:

    - creación de nuevos ID_LINEA;
    - creación de nuevos ID_ACCION;
    - creación de nuevos ID_INDICADOR;
    - guardado de la nueva versión;
    - desactivación de la versión original;
    - registro de historial;
    - registro de control de versiones;
    - actualización de MEJORAS_LINEAS.
    """
    if not proyecto:
        raise ValueError(
            "No se recibió el proyecto actualizado."
        )

    if not proyecto.get(
        "ok"
    ):
        raise ValueError(
            "El proyecto actualizado no es válido."
        )

    version_origen = normalizar(
        proyecto.get(
            "version_origen",
            "",
        )
    ).upper()

    version_nueva = normalizar(
        proyecto.get(
            "version_nueva",
            "",
        )
    ).upper()

    codigo_control = normalizar(
        proyecto.get(
            "codigo_control_origen",
            "",
        )
    ).upper()

    if not version_origen:
        raise ValueError(
            "No se indicó la versión de origen."
        )

    if not version_nueva:
        raise ValueError(
            "No se indicó la nueva versión."
        )

    if (
        _numero_version(
            version_nueva
        )
        != _numero_version(
            version_origen
        ) + 1
    ):
        raise ValueError(
            "La nueva versión no es consecutiva "
            "con respecto a la versión de origen."
        )

    if not codigo_control:
        raise ValueError(
            "No se indicó el código de control."
        )

    delegacion = _obtener_delegacion_proyecto(
        proyecto
    )

    _verificar_version_no_duplicada(
        delegacion,
        version_nueva,
    )

    lineas = proyecto.get(
        "lineas",
        [],
    )

    if not lineas:
        raise ValueError(
            "El proyecto no contiene líneas."
        )

    ids_originales = []

    for linea in lineas:
        id_original = normalizar(
            linea.get(
                "ID_LINEA_ORIGINAL",
                "",
            )
            or linea.get(
                "ID_LINEA_TEMPORAL",
                "",
            )
            or linea.get(
                "ID_LINEA",
                "",
            )
        )

        if not id_original:
            raise ValueError(
                "No se pudo identificar una "
                "línea de la versión original."
            )

        ids_originales.append(
            id_original
        )

    filas_lineas, mapa_lineas = (
        _preparar_lineas_version(
            proyecto,
            usuario,
        )
    )

    filas_acciones, mapa_acciones = (
        _preparar_acciones_version(
            proyecto,
            mapa_lineas,
        )
    )

    filas_indicadores = (
        _preparar_indicadores_version(
            proyecto,
            mapa_acciones,
        )
    )

    filas_historial = (
        _preparar_historial_version(
            proyecto,
            usuario,
            mapa_lineas,
        )
    )

    filas_control = (
        _preparar_control_version(
            proyecto,
            usuario,
            mapa_lineas,
        )
    )

    if not filas_lineas:
        raise ValueError(
            "No se generaron las líneas de la nueva versión."
        )

    if not filas_acciones:
        raise ValueError(
            "No se generaron las acciones de la nueva versión."
        )

    if not filas_indicadores:
        raise ValueError(
            "No se generaron los indicadores "
            "de la nueva versión."
        )

    # Primero se guarda completamente la nueva versión.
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
        filas_control,
    )

    # Después de guardar correctamente la nueva versión,
    # se deja activa únicamente esta versión para la delegación.
    _desactivar_otras_lineas_activas(
        delegacion,
        list(
            mapa_lineas.values()
        ),
    )

    _actualizar_mejoras_aplicadas(
        codigo_control,
        version_nueva,
        mapa_lineas,
    )

    return {
        "ok": True,
        "version_origen": version_origen,
        "version_nueva": version_nueva,
        "codigo_control": codigo_control,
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
        "control_guardado": len(
            filas_control
        ),
        "mapa_lineas": mapa_lineas,
        "ids_linea_nuevos": list(
            mapa_lineas.values()
        ),
    }

