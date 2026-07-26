from typing import Dict, List

from backend.config import (
    SHEET_LINEAS,
    SHEET_CONTROL_VERSIONES,
)

from backend.services.sheets import (
    leer_hoja,
    leer_headers,
    update_row,
)

from backend.services.utilidades import (
    normalizar,
    obtener_fecha_hora,
)


ESTADO_VALIDADO = "Validada sin observaciones"


def _construir_fila_segun_headers(
    headers: List[str],
    datos: Dict,
) -> List:
    """
    Construye una fila respetando el orden real
    de los encabezados de Google Sheets.
    """
    return [
        datos.get(
            header,
            "",
        )
        for header in headers
    ]


def _obtener_ids_linea(
    propuesta: Dict,
) -> set:
    """
    Obtiene los ID_LINEA de la propuesta localizada.
    """
    return {
        normalizar(
            linea.get(
                "ID_LINEA",
                "",
            )
        )
        for linea in propuesta.get(
            "lineas",
            [],
        )
        if normalizar(
            linea.get(
                "ID_LINEA",
                "",
            )
        )
    }


def _actualizar_lineas_validadas(
    propuesta: Dict,
    version: str,
    fecha_validacion: str,
) -> int:
    """
    Marca como validadas todas las líneas activas
    de la delegación y versión revisada.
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

    columnas_requeridas = {
        "DELEGACION_POLICIAL",
        "VERSION",
        "VERSION_ACTIVA",
        "ESTADO_CONSTRUCCION",
        "TIPO_VALIDACION",
        "FECHA_VALIDACION",
    }

    faltantes = columnas_requeridas - set(
        headers
    )

    if faltantes:
        raise ValueError(
            "Faltan columnas requeridas en LINEAS_ACCION: "
            + ", ".join(
                sorted(faltantes)
            )
        )

    delegacion_buscada = normalizar(
        propuesta.get(
            "delegacion",
            "",
        )
    )

    if not delegacion_buscada:
        lineas_propuesta = propuesta.get(
            "lineas",
            [],
        )

        if lineas_propuesta:
            delegacion_buscada = normalizar(
                lineas_propuesta[0].get(
                    "DELEGACION_POLICIAL",
                    "",
                )
            )

    if not delegacion_buscada:
        raise ValueError(
            "No fue posible identificar la delegación "
            "de la propuesta revisada."
        )

    version_buscada = normalizar(
        version
    ).upper()

    actualizadas = 0

    for numero_fila, registro in enumerate(
        registros,
        start=2,
    ):
        delegacion_registro = normalizar(
            registro.get(
                "DELEGACION_POLICIAL",
                "",
            )
        )

        version_registro = normalizar(
            registro.get(
                "VERSION",
                "",
            )
        ).upper()

        version_activa = normalizar(
            registro.get(
                "VERSION_ACTIVA",
                "",
            )
        ).upper()

        if delegacion_registro != delegacion_buscada:
            continue

        if version_registro != version_buscada:
            continue

        if version_activa != "SI":
            continue

        registro_actualizado = dict(
            registro
        )

        registro_actualizado[
            "ESTADO_CONSTRUCCION"
        ] = ESTADO_VALIDADO

        registro_actualizado[
            "TIPO_VALIDACION"
        ] = "REVISION_POSTERIOR"

        registro_actualizado[
            "FECHA_VALIDACION"
        ] = fecha_validacion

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

        actualizadas += 1

    if actualizadas == 0:
        raise ValueError(
            "No se encontraron líneas activas para validar. "
            f"Delegación: {delegacion_buscada}. "
            f"Versión: {version_buscada}."
        )

    return actualizadas


def _actualizar_control_versiones(
    propuesta: Dict,
    version: str,
    revisor: Dict,
    fecha_validacion: str,
) -> int:
    """
    Registra los datos de validación en
    CONTROL_VERSIONES_STL_APP.
    """
    registros = leer_hoja(
        SHEET_CONTROL_VERSIONES
    )

    headers = leer_headers(
        SHEET_CONTROL_VERSIONES
    )

    if not headers:
        raise ValueError(
            "CONTROL_VERSIONES no contiene encabezados."
        )

    delegacion = normalizar(
        propuesta.get(
            "delegacion",
            "",
        )
    )

    version_buscada = normalizar(
        version
    ).upper()

    instituciones = revisor.get(
        "instituciones",
        [],
    )

    institucion_texto = ", ".join(
        normalizar(
            institucion
        )
        for institucion in instituciones
        if normalizar(
            institucion
        )
    )

    actualizados = 0

    for numero_fila, registro in enumerate(
        registros,
        start=2,
    ):
        delegacion_registro = normalizar(
            registro.get(
                "DELEGACION_POLICIAL",
                "",
            )
            or registro.get(
                "DELEGACION",
                "",
            )
        )

        version_registro = normalizar(
            registro.get(
                "VERSION",
                "",
            )
        ).upper()

        if delegacion_registro != delegacion:
            continue

        if version_registro != version_buscada:
            continue

        registro_actualizado = dict(
            registro
        )

        registro_actualizado[
            "ESTADO"
        ] = ESTADO_VALIDADO

        registro_actualizado[
            "VALIDADO_POR"
        ] = normalizar(
            revisor.get(
                "nombre",
                "",
            )
        )

        registro_actualizado[
            "CARGO_VALIDADOR"
        ] = normalizar(
            revisor.get(
                "cargo",
                "",
            )
        )

        registro_actualizado[
            "INSTITUCION_VALIDADORA"
        ] = institucion_texto

        registro_actualizado[
            "FECHA_VALIDACION"
        ] = fecha_validacion

        fila_actualizada = (
            _construir_fila_segun_headers(
                headers,
                registro_actualizado,
            )
        )

        update_row(
            SHEET_CONTROL_VERSIONES,
            numero_fila,
            fila_actualizada,
        )

        actualizados += 1

    if actualizados == 0:
        raise ValueError(
            "No se encontró el registro de control "
            "correspondiente a la delegación y versión."
        )

    return actualizados


def validar_propuesta_revision(
    *,
    propuesta: Dict,
    codigo_control: str,
    version: str,
    revisor: Dict,
    usuario: Dict,
) -> Dict:
    """
    Cierra una revisión posterior aprobada sin observaciones.

    No crea una nueva versión.
    No modifica acciones ni indicadores.
    No asigna VALIDADA_EN_SITIO.
    """
    if not propuesta:
        raise ValueError(
            "No se recibió la propuesta."
        )

    codigo_control = normalizar(
        codigo_control
    ).upper()

    version = normalizar(
        version
    ).upper()

    if not codigo_control:
        raise ValueError(
            "No se recibió el código de control."
        )

    if not version:
        raise ValueError(
            "No se recibió la versión revisada."
        )

    nombre_revisor = normalizar(
        revisor.get(
            "nombre",
            "",
        )
    )

    cargo_revisor = normalizar(
        revisor.get(
            "cargo",
            "",
        )
    )

    instituciones = revisor.get(
        "instituciones",
        [],
    )

    fecha_validacion = normalizar(
        revisor.get(
            "fecha",
            "",
        )
    )

    if not nombre_revisor:
        raise ValueError(
            "El PDF no contiene el nombre "
            "de quien realizó la validación."
        )

    if not cargo_revisor:
        raise ValueError(
            "El PDF no contiene el cargo "
            "de quien realizó la validación."
        )

    if not instituciones:
        raise ValueError(
            "El PDF no contiene la institución "
            "que realizó la validación."
        )

    if not fecha_validacion:
        fecha_validacion = obtener_fecha_hora()

    lineas_actualizadas = (
        _actualizar_lineas_validadas(
            propuesta,
            version,
            fecha_validacion,
        )
    )

    controles_actualizados = (
        _actualizar_control_versiones(
            propuesta,
            version,
            revisor,
            fecha_validacion,
        )
    )

    return {
        "ok": True,
        "codigo_control": codigo_control,
        "version": version,
        "estado": ESTADO_VALIDADO,
        "fecha_validacion": fecha_validacion,
        "validado_por": nombre_revisor,
        "lineas_actualizadas": lineas_actualizadas,
        "controles_actualizados": controles_actualizados,
        "registrado_por": normalizar(
            usuario.get(
                "NOMBRE",
                "",
            )
        ),
    }
