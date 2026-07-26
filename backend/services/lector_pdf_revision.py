import io
import re
from typing import Dict, List

import fitz


# =====================================================
# PATRONES DE CAMPOS DEL PDF
# =====================================================

PATRON_OBS_LINEA = re.compile(
    r"^obs_linea_(\d+)$"
)

PATRON_OBS_ACCION = re.compile(
    r"^obs_accion_(\d+)_(\d+)$"
)

PATRON_OBS_INDICADOR = re.compile(
    r"^obs_ind_(\d+)_(\d+)_(\d+)$"
)

PATRON_CODIGO_CONTROL = re.compile(
    r"(CLA-[A-Z0-9]{10})",
    re.IGNORECASE,
)

PATRON_VERSION = re.compile(
    r"_(V\d+)_",
    re.IGNORECASE,
)


# =====================================================
# UTILIDADES
# =====================================================

def _normalizar_valor_pdf(valor) -> str:
    if valor is None:
        return ""

    texto = str(valor).strip()

    if texto.lower() in {
        "off",
        "false",
        "none",
        "0",
    }:
        return ""

    return texto


def _checkbox_marcado(valor) -> bool:
    texto = str(
        valor or ""
    ).strip().lower()

    return texto not in {
        "",
        "off",
        "false",
        "none",
        "0",
    }


def _obtener_contenido_pdf(
    archivo_pdf,
) -> bytes:
    """
    Convierte el archivo recibido en bytes.

    Compatible con:
    - UploadedFile de Streamlit.
    - bytes.
    - bytearray.
    - io.BytesIO.
    """

    if isinstance(
        archivo_pdf,
        (
            bytes,
            bytearray,
        ),
    ):
        return bytes(
            archivo_pdf
        )

    if isinstance(
        archivo_pdf,
        io.BytesIO,
    ):
        return archivo_pdf.getvalue()

    if hasattr(
        archivo_pdf,
        "getvalue",
    ):
        return archivo_pdf.getvalue()

    raise TypeError(
        "El archivo PDF recibido no tiene "
        "un formato compatible."
    )


# =====================================================
# LECTURA DE CAMPOS ACROFORM
# =====================================================

def extraer_campos_pdf(
    archivo_pdf,
) -> Dict[str, str]:
    """
    Extrae todos los campos AcroForm del PDF.
    """

    contenido = _obtener_contenido_pdf(
        archivo_pdf
    )

    if not contenido:
        raise ValueError(
            "El archivo PDF está vacío."
        )

    documento = fitz.open(
        stream=contenido,
        filetype="pdf",
    )

    campos = {}

    try:
        for pagina in documento:
            widget = pagina.first_widget

            while widget:
                nombre = str(
                    widget.field_name or ""
                ).strip()

                valor = _normalizar_valor_pdf(
                    widget.field_value
                )

                if nombre:
                    campos[nombre] = valor

                widget = widget.next

    finally:
        documento.close()

    return campos


# =====================================================
# OBSERVACIONES
# =====================================================

def extraer_observaciones(
    campos: Dict[str, str],
) -> List[Dict]:
    observaciones = []

    for nombre_campo, valor in campos.items():
        observacion = str(
            valor or ""
        ).strip()

        if not observacion:
            continue

        coincidencia_linea = (
            PATRON_OBS_LINEA.match(
                nombre_campo
            )
        )

        if coincidencia_linea:
            observaciones.append(
                {
                    "campo_pdf": nombre_campo,
                    "tipo_elemento": "LINEA",
                    "numero_linea": int(
                        coincidencia_linea.group(
                            1
                        )
                    ),
                    "numero_accion": None,
                    "numero_indicador": None,
                    "observacion": observacion,
                }
            )

            continue

        coincidencia_accion = (
            PATRON_OBS_ACCION.match(
                nombre_campo
            )
        )

        if coincidencia_accion:
            observaciones.append(
                {
                    "campo_pdf": nombre_campo,
                    "tipo_elemento": "ACCION",
                    "numero_linea": int(
                        coincidencia_accion.group(
                            1
                        )
                    ),
                    "numero_accion": int(
                        coincidencia_accion.group(
                            2
                        )
                    ),
                    "numero_indicador": None,
                    "observacion": observacion,
                }
            )

            continue

        coincidencia_indicador = (
            PATRON_OBS_INDICADOR.match(
                nombre_campo
            )
        )

        if coincidencia_indicador:
            observaciones.append(
                {
                    "campo_pdf": nombre_campo,
                    "tipo_elemento": "INDICADOR",
                    "numero_linea": int(
                        coincidencia_indicador.group(
                            1
                        )
                    ),
                    "numero_accion": int(
                        coincidencia_indicador.group(
                            2
                        )
                    ),
                    "numero_indicador": int(
                        coincidencia_indicador.group(
                            3
                        )
                    ),
                    "observacion": observacion,
                }
            )

    observaciones.sort(
        key=lambda item: (
            item.get(
                "numero_linea"
            )
            or 0,
            item.get(
                "numero_accion"
            )
            or 0,
            item.get(
                "numero_indicador"
            )
            or 0,
        )
    )

    return observaciones


# =====================================================
# IDENTIFICACIÓN DESDE EL NOMBRE DEL ARCHIVO
# =====================================================

def extraer_codigo_control_nombre(
    nombre_archivo: str,
) -> str:
    """
    Extrae el código de control desde el nombre.

    Ejemplo:
    CLA-DB0B0857ED
    """

    nombre = str(
        nombre_archivo or ""
    ).strip()

    coincidencia = (
        PATRON_CODIGO_CONTROL.search(
            nombre
        )
    )

    if not coincidencia:
        return ""

    return coincidencia.group(
        1
    ).upper()


def extraer_version_nombre(
    nombre_archivo: str,
) -> str:
    """
    Extrae la versión desde el nombre.

    Ejemplo:
    V1, V2 o V3.
    """

    nombre = str(
        nombre_archivo or ""
    ).strip()

    coincidencia = (
        PATRON_VERSION.search(
            nombre
        )
    )

    if not coincidencia:
        return ""

    return coincidencia.group(
        1
    ).upper()


def extraer_delegacion_nombre(
    nombre_archivo: str,
) -> str:
    """
    Extrae el texto ubicado antes de la versión.

    Ejemplo:
    D92-Matina_V1_...

    Devuelve:
    D92-Matina
    """

    nombre = str(
        nombre_archivo or ""
    ).strip()

    coincidencia = re.search(
        r"^(.*?)_V\d+_",
        nombre,
        flags=re.IGNORECASE,
    )

    if not coincidencia:
        return ""

    return coincidencia.group(
        1
    ).strip()


def extraer_identidad_documento(
    archivo_pdf,
) -> Dict:
    nombre_archivo = str(
        getattr(
            archivo_pdf,
            "name",
            "",
        )
        or ""
    ).strip()

    return {
        "nombre_archivo": nombre_archivo,
        "codigo_control": (
            extraer_codigo_control_nombre(
                nombre_archivo
            )
        ),
        "delegacion": (
            extraer_delegacion_nombre(
                nombre_archivo
            )
        ),
        "version": (
            extraer_version_nombre(
                nombre_archivo
            )
        ),
    }


# =====================================================
# FUNCIÓN PRINCIPAL
# =====================================================

def leer_campos_pdf_revision(
    archivo_pdf,
) -> Dict:
    """
    Lee el PDF editable de revisión generado por SIGESS.
    """

    campos = extraer_campos_pdf(
        archivo_pdf
    )

    identidad_documento = (
        extraer_identidad_documento(
            archivo_pdf
        )
    )

    resultado_revision = ""

    if _checkbox_marcado(
        campos.get(
            "chk_aprobado",
            "",
        )
    ):
        resultado_revision = (
            "Aprobado sin observaciones"
        )

    elif _checkbox_marcado(
        campos.get(
            "chk_devuelto",
            "",
        )
    ):
        resultado_revision = (
            "Devuelto con observaciones"
        )

    instituciones = []

    if _checkbox_marcado(
        campos.get(
            "chk_fuerza_publica",
            "",
        )
    ):
        instituciones.append(
            "Fuerza Pública"
        )

    if _checkbox_marcado(
        campos.get(
            "chk_municipalidad",
            "",
        )
    ):
        instituciones.append(
            "Municipalidad"
        )

    if _checkbox_marcado(
        campos.get(
            "chk_direccion_regional",
            "",
        )
    ):
        instituciones.append(
            "Dirección Regional"
        )

    observaciones = extraer_observaciones(
        campos
    )

    return {
        "documento": identidad_documento,
        "revisor": {
            "nombre": campos.get(
                "rev_nombre",
                "",
            ),
            "cargo": campos.get(
                "rev_cargo",
                "",
            ),
            "fecha": campos.get(
                "rev_fecha",
                "",
            ),
            "instituciones": instituciones,
            "firma": campos.get(
                "rev_firma",
                "",
            ),
        },
        "resultado_revision": resultado_revision,
        "observaciones": observaciones,
        "cantidad_observaciones": len(
            observaciones
        ),
        "campos_pdf": campos,
    }
