import io
import re
import unicodedata
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from openpyxl import load_workbook
from openpyxl.cell.cell import MergedCell

from backend.services.utilidades import normalizar


TAMANO_MAXIMO_MB = 10
MAXIMO_HOJAS = 30
MAXIMO_FILAS_POR_HOJA = 1000
MAXIMO_COLUMNAS_POR_HOJA = 60
MAXIMO_FILAS_VACIAS_CONSECUTIVAS = 5


ALIAS_ENCABEZADOS = {
"problematica": {
    "problematica abordada",
    "problematicas abordadas",
    "problematica priorizada",
    "problematicas priorizadas",
    "problematica",
    "problematicas",
    "problema priorizado",
    "problemas priorizados",
    "problema",
    "problemas",
},
    "linea_accion": {
        "linea de accion",
        "lineas de accion",
        "linea accion",
        "propuesta de linea de accion",
        "objetivo estrategico",
        "linea",
    },
    "accion": {
        "accion estrategica",
        "acciones estrategicas",
        "acciones",
        "accion",
    },
    "indicador": {
        "indicador",
        "indicadores",
        "indicador smart",
    },
    "fuente_verificacion": {
        "evidencia de avance",
        "evidencias de avance",
        "evidencia",
        "documentacion de respaldo",
        "documento de respaldo",
        "fuente de verificacion",
        "fuentes de verificacion",
        "medio de verificacion",
        "medios de verificacion",
    },
    "meta": {
        "meta",
        "metas",
    },
    "lider": {
        "lider estrategico",
        "lider",
        "responsable",
        "responsable principal",
    },
    "cogestores": {
        "co gestores",
        "cogestores",
        "co gestor",
        "cogestor",
        "actores participantes",
    },
}


CAMPOS_TABLA_PRINCIPALES = {
    "accion",
    "indicador",
    "fuente_verificacion",
    "meta",
    "lider",
    "cogestores",
}


def normalizar_busqueda(valor: Any) -> str:
    texto = normalizar(valor).lower()
    texto = unicodedata.normalize("NFKD", texto)
    texto = "".join(
        caracter
        for caracter in texto
        if not unicodedata.combining(caracter)
    )
    texto = re.sub(r"[^a-z0-9]+", " ", texto)
    return re.sub(r"\s+", " ", texto).strip()


def clasificar_encabezado(valor: Any) -> Optional[str]:
    texto = normalizar_busqueda(valor)

    if not texto:
        return None

    for campo, alias in ALIAS_ENCABEZADOS.items():
        if texto in alias:
            return campo

    return None


def texto_celda(valor: Any) -> str:
    if valor is None:
        return ""

    return normalizar(valor)


def obtener_bytes_archivo(archivo) -> Tuple[bytes, str]:
    nombre = getattr(archivo, "name", "propuesta.xlsx")

    if isinstance(archivo, bytes):
        return archivo, nombre

    if isinstance(archivo, io.BytesIO):
        return archivo.getvalue(), nombre

    if isinstance(archivo, (str, Path)):
        ruta = Path(archivo)

        if not ruta.exists():
            raise ValueError("El archivo seleccionado no existe.")

        return ruta.read_bytes(), ruta.name

    if hasattr(archivo, "getvalue"):
        return archivo.getvalue(), nombre

    if hasattr(archivo, "read"):
        posicion = None

        try:
            posicion = archivo.tell()
        except Exception:
            pass

        contenido = archivo.read()

        if posicion is not None:
            try:
                archivo.seek(posicion)
            except Exception:
                pass

        return contenido, nombre

    raise ValueError("No fue posible interpretar el archivo recibido.")


def validar_archivo_basico(
    contenido: bytes,
    nombre_archivo: str,
) -> List[str]:
    errores = []

    if not contenido:
        errores.append("El archivo está vacío.")
        return errores

    extension = Path(nombre_archivo).suffix.lower()

    if extension != ".xlsx":
        errores.append("El archivo debe estar en formato .xlsx.")

    tamano_mb = len(contenido) / (1024 * 1024)

    if tamano_mb > TAMANO_MAXIMO_MB:
        errores.append(
            f"El archivo supera el tamaño máximo permitido "
            f"de {TAMANO_MAXIMO_MB} MB."
        )

    return errores


def abrir_libro(contenido: bytes):
    try:
        return load_workbook(
            filename=io.BytesIO(contenido),
            data_only=True,
            read_only=False,
        )
    except Exception as exc:
        raise ValueError(
            "El archivo no pudo abrirse. "
            "Verifique que sea un Excel válido y que no esté dañado."
        ) from exc


def obtener_valor_real_celda(ws, fila: int, columna: int):
    celda = ws.cell(row=fila, column=columna)

    if not isinstance(celda, MergedCell):
        return celda.value

    for rango in ws.merged_cells.ranges:
        if celda.coordinate in rango:
            return ws.cell(
                row=rango.min_row,
                column=rango.min_col,
            ).value

    return None


def hoja_tiene_contenido(ws) -> bool:
    max_fila = min(ws.max_row, MAXIMO_FILAS_POR_HOJA)
    max_columna = min(ws.max_column, MAXIMO_COLUMNAS_POR_HOJA)

    for fila in range(1, max_fila + 1):
        for columna in range(1, max_columna + 1):
            valor = obtener_valor_real_celda(ws, fila, columna)

            if texto_celda(valor):
                return True

    return False


def construir_matriz_hoja(ws) -> List[List[str]]:
    max_fila = min(ws.max_row, MAXIMO_FILAS_POR_HOJA)
    max_columna = min(ws.max_column, MAXIMO_COLUMNAS_POR_HOJA)

    matriz = []

    for fila in range(1, max_fila + 1):
        valores_fila = []

        for columna in range(1, max_columna + 1):
            valor = obtener_valor_real_celda(ws, fila, columna)
            valores_fila.append(texto_celda(valor))

        matriz.append(valores_fila)

    return matriz


def buscar_valor_asociado(
    matriz: List[List[str]],
    fila_encabezado: int,
    columna_encabezado: int,
) -> str:
    total_filas = len(matriz)
    total_columnas = max((len(fila) for fila in matriz), default=0)

    posiciones = []

    for desplazamiento in range(1, 6):
        posiciones.append(
            (fila_encabezado, columna_encabezado + desplazamiento)
        )

    for desplazamiento in range(1, 4):
        posiciones.append(
            (fila_encabezado + desplazamiento, columna_encabezado)
        )

    for desplazamiento_fila in range(1, 4):
        for desplazamiento_columna in range(1, 6):
            posiciones.append(
                (
                    fila_encabezado + desplazamiento_fila,
                    columna_encabezado + desplazamiento_columna,
                )
            )

    for fila, columna in posiciones:
        if fila >= total_filas:
            continue

        if columna >= total_columnas:
            continue

        if columna >= len(matriz[fila]):
            continue

        valor = texto_celda(matriz[fila][columna])

        if not valor:
            continue

        if clasificar_encabezado(valor):
            continue

        return valor

    return ""


def detectar_campos_generales(
    matriz: List[List[str]],
) -> Dict[str, str]:
    resultado = {
        "problematica": "",
        "linea_accion": "",
    }

    campos_permitidos = set(resultado.keys())

    for indice_fila, fila in enumerate(matriz):
        for indice_columna, valor in enumerate(fila):
            tipo = clasificar_encabezado(valor)

            if tipo not in campos_permitidos:
                continue

            if resultado[tipo]:
                continue

            valor_asociado = buscar_valor_asociado(
                matriz,
                indice_fila,
                indice_columna,
            )

            if valor_asociado:
                resultado[tipo] = valor_asociado

    return resultado


def detectar_fila_encabezados_tabla(
    matriz: List[List[str]],
) -> Tuple[Optional[int], Dict[str, int]]:
    mejor_fila = None
    mejor_mapa = {}
    mejor_puntaje = 0

    for indice_fila, fila in enumerate(matriz):
        mapa = {}

        for indice_columna, valor in enumerate(fila):
            tipo = clasificar_encabezado(valor)

            if tipo in CAMPOS_TABLA_PRINCIPALES and tipo not in mapa:
                mapa[tipo] = indice_columna

        puntaje = len(mapa)

        tiene_base = (
            "accion" in mapa
            and "indicador" in mapa
            and puntaje >= 3
        )

        if tiene_base and puntaje > mejor_puntaje:
            mejor_fila = indice_fila
            mejor_mapa = mapa
            mejor_puntaje = puntaje

    return mejor_fila, mejor_mapa


def leer_valor_columna(
    fila: List[str],
    mapa_columnas: Dict[str, int],
    campo: str,
) -> str:
    columna = mapa_columnas.get(campo)

    if columna is None or columna >= len(fila):
        return ""

    return texto_celda(fila[columna])


def fila_contiene_nuevo_encabezado(
    fila: List[str],
) -> bool:
    reconocidos = {
        clasificar_encabezado(valor)
        for valor in fila
        if texto_celda(valor)
    }

    reconocidos.discard(None)

    return "accion" in reconocidos and "indicador" in reconocidos


def leer_filas_tabla(
    matriz: List[List[str]],
    fila_encabezados: int,
    mapa_columnas: Dict[str, int],
) -> List[Dict[str, str]]:
    registros = []
    filas_vacias = 0

    for indice_fila in range(fila_encabezados + 1, len(matriz)):
        fila = matriz[indice_fila]

        if fila_contiene_nuevo_encabezado(fila):
            continue

        registro = {
            "accion": leer_valor_columna(
                fila,
                mapa_columnas,
                "accion",
            ),
            "indicador": leer_valor_columna(
                fila,
                mapa_columnas,
                "indicador",
            ),
            "meta": leer_valor_columna(
                fila,
                mapa_columnas,
                "meta",
            ),
            "fuente_verificacion": leer_valor_columna(
                fila,
                mapa_columnas,
                "fuente_verificacion",
            ),
            "lider": leer_valor_columna(
                fila,
                mapa_columnas,
                "lider",
            ),
            "cogestores": leer_valor_columna(
                fila,
                mapa_columnas,
                "cogestores",
            ),
        }

        tiene_contenido = any(registro.values())

        if not tiene_contenido:
            filas_vacias += 1

            if filas_vacias >= MAXIMO_FILAS_VACIAS_CONSECUTIVAS:
                break

            continue

        filas_vacias = 0

        if not registro["accion"] and not registro["indicador"]:
            continue

        registro["_fila_excel"] = str(indice_fila + 1)
        registros.append(registro)

    return registros


def valor_unico_o_concatenado(
    valores: List[str],
) -> str:
    unicos = []

    for valor in valores:
        valor_limpio = texto_celda(valor)

        if valor_limpio and valor_limpio not in unicos:
            unicos.append(valor_limpio)

    return " | ".join(unicos)


def construir_acciones(
    registros: List[Dict[str, str]],
    numero_linea: int,
) -> Tuple[List[Dict], List[Dict]]:
    acciones = []
    indicadores = []
    indice_acciones = {}

    ultima_accion = ""

    for registro in registros:
        texto_accion = texto_celda(
            registro.get("accion", "")
        )

        if texto_accion:
            ultima_accion = texto_accion
        else:
            texto_accion = ultima_accion

        if not texto_accion:
            continue

        lider = texto_celda(
            registro.get("lider", "")
        )

        cogestores = texto_celda(
            registro.get("cogestores", "")
        )

        clave_accion = normalizar_busqueda(
            texto_accion
        )

        if clave_accion not in indice_acciones:
            numero_accion = len(acciones) + 1
            id_accion = (
                f"TMP_L{numero_linea}_A{numero_accion}"
            )

            acciones.append(
                {
                    "ID_ACCION": id_accion,
                    "ACCION_ESTRATEGICA": texto_accion,
                    "LIDER_ESTRATEGICO": lider,
                    "COGESTORES": cogestores,
                }
            )

            indice_acciones[clave_accion] = {
                "id_accion": id_accion,
                "indice": len(acciones) - 1,
            }

        datos_accion = indice_acciones[
            clave_accion
        ]

        indice_accion = datos_accion[
            "indice"
        ]

        if (
            not acciones[indice_accion][
                "LIDER_ESTRATEGICO"
            ]
            and lider
        ):
            acciones[indice_accion][
                "LIDER_ESTRATEGICO"
            ] = lider

        if (
            not acciones[indice_accion][
                "COGESTORES"
            ]
            and cogestores
        ):
            acciones[indice_accion][
                "COGESTORES"
            ] = cogestores

        texto_indicador = texto_celda(
            registro.get("indicador", "")
        )

        if texto_indicador:
            numero_indicador = len(indicadores) + 1

            indicadores.append(
                {
                    "ID_INDICADOR": (
                        f"TMP_L{numero_linea}_I{numero_indicador}"
                    ),
                    "ID_ACCION": datos_accion[
                        "id_accion"
                    ],
                    "INDICADOR": texto_indicador,
                    "META": texto_celda(
                        registro.get("meta", "")
                    ),
                    "FUENTE_VERIFICACION": texto_celda(
                        registro.get(
                            "fuente_verificacion",
                            "",
                        )
                    ),
                }
            )

    return acciones, indicadores

def validar_linea_detectada(
    nombre_hoja: str,
    linea: Dict,
) -> Tuple[List[str], List[str]]:
    errores = []
    advertencias = []

    prefijo = f"Hoja '{nombre_hoja}'"

    if not linea.get("PROBLEMATICA_PRIORIZADA"):
        errores.append(
            f"{prefijo}: no se encontró la problemática priorizada."
        )

    if not linea.get("LINEA_ACCION"):
        errores.append(
            f"{prefijo}: no se encontró la línea de acción."
        )

    acciones = linea.get("__ACCIONES__", [])
    indicadores = linea.get("__INDICADORES__", [])

    if not acciones:
        errores.append(
            f"{prefijo}: no se encontraron acciones estratégicas."
        )

    if not indicadores:
        errores.append(
            f"{prefijo}: no se encontraron indicadores."
        )

    for accion in acciones:
        identificador = accion.get(
            "ID_ACCION",
            "",
        )

        if not accion.get(
            "LIDER_ESTRATEGICO"
        ):
            advertencias.append(
                f"{prefijo}: la acción {identificador} "
                f"no tiene líder estratégico."
            )

        if not accion.get("COGESTORES"):
            advertencias.append(
                f"{prefijo}: la acción {identificador} "
                f"no tiene co-gestores."
            )

    for indicador in indicadores:
        identificador = indicador.get("ID_INDICADOR", "")

        if not indicador.get("META"):
            advertencias.append(
                f"{prefijo}: el indicador {identificador} "
                f"no tiene meta."
            )

        if not indicador.get("FUENTE_VERIFICACION"):
            advertencias.append(
                f"{prefijo}: el indicador {identificador} "
                f"no tiene evidencia de avance."
            )

    return errores, advertencias


def analizar_hoja(
    ws,
    numero_linea: int,
) -> Dict:
    matriz = construir_matriz_hoja(ws)
    campos_generales = detectar_campos_generales(matriz)

    fila_encabezados, mapa_columnas = detectar_fila_encabezados_tabla(
        matriz
    )

    registros = []

    if fila_encabezados is not None:
        registros = leer_filas_tabla(
            matriz,
            fila_encabezados,
            mapa_columnas,
        )

    acciones, indicadores = construir_acciones(
        registros,
        numero_linea,
    )

    linea = {
        "ID_LINEA": f"TMP_L{numero_linea}",
        "HOJA_ORIGEN": ws.title,
        "PROBLEMATICA_PRIORIZADA": campos_generales.get(
            "problematica",
            "",
        ),
        "PROBLEMATICAS_RELACIONADAS": "",
        "LINEA_ACCION": campos_generales.get(
            "linea_accion",
            "",
        ),
        "__ACCIONES__": acciones,
        "__INDICADORES__": indicadores,
    }

    errores, advertencias = validar_linea_detectada(
        ws.title,
        linea,
    )

    return {
        "linea": linea,
        "errores": errores,
        "advertencias": advertencias,
        "fila_encabezados": (
            fila_encabezados + 1
            if fila_encabezados is not None
            else None
        ),
        "columnas_detectadas": list(
            mapa_columnas.keys()
        ),
    }


def analizar_excel(archivo) -> Dict:
    resultado = {
        "ok": False,
        "archivo": "",
        "informacion": [],
        "advertencias": [],
        "errores": [],
        "resumen": {
            "hojas_totales": 0,
            "hojas_analizadas": 0,
            "hojas_ignoradas": 0,
            "lineas": 0,
            "acciones": 0,
            "indicadores": 0,
        },
        "lineas": [],
    }

    try:
        contenido, nombre_archivo = obtener_bytes_archivo(
            archivo
        )

        resultado["archivo"] = nombre_archivo

        errores_archivo = validar_archivo_basico(
            contenido,
            nombre_archivo,
        )

        if errores_archivo:
            resultado["errores"].extend(errores_archivo)
            return resultado

        wb = abrir_libro(contenido)

        resultado["resumen"]["hojas_totales"] = len(
            wb.worksheets
        )

        if len(wb.worksheets) > MAXIMO_HOJAS:
            resultado["errores"].append(
                f"El libro contiene más de {MAXIMO_HOJAS} hojas."
            )
            return resultado

        numero_linea = 0

        for ws in wb.worksheets:
            if ws.max_row > MAXIMO_FILAS_POR_HOJA:
                resultado["advertencias"].append(
                    f"Hoja '{ws.title}': se analizaron "
                    f"únicamente las primeras "
                    f"{MAXIMO_FILAS_POR_HOJA} filas."
                )

            if ws.max_column > MAXIMO_COLUMNAS_POR_HOJA:
                resultado["advertencias"].append(
                    f"Hoja '{ws.title}': se analizaron "
                    f"únicamente las primeras "
                    f"{MAXIMO_COLUMNAS_POR_HOJA} columnas."
                )

            if not hoja_tiene_contenido(ws):
                resultado["resumen"]["hojas_ignoradas"] += 1
                resultado["informacion"].append(
                    f"Hoja '{ws.title}' ignorada porque está vacía."
                )
                continue

            numero_linea += 1

            lectura_hoja = analizar_hoja(
                ws,
                numero_linea,
            )

            linea = lectura_hoja["linea"]

            tiene_estructura = any(
                [
                    linea.get("PROBLEMATICA_PRIORIZADA"),
                    linea.get("LINEA_ACCION"),
                    linea.get("__ACCIONES__"),
                    linea.get("__INDICADORES__"),
                ]
            )

            if not tiene_estructura:
                numero_linea -= 1
                resultado["resumen"]["hojas_ignoradas"] += 1
                resultado["advertencias"].append(
                    f"Hoja '{ws.title}' ignorada: "
                    f"no se reconoció una estructura "
                    f"de línea de acción."
                )
                continue

            resultado["lineas"].append(linea)
            resultado["errores"].extend(
                lectura_hoja["errores"]
            )
            resultado["advertencias"].extend(
                lectura_hoja["advertencias"]
            )

            resultado["resumen"]["hojas_analizadas"] += 1
            resultado["resumen"]["acciones"] += len(
                linea.get("__ACCIONES__", [])
            )
            resultado["resumen"]["indicadores"] += len(
                linea.get("__INDICADORES__", [])
            )

        resultado["resumen"]["lineas"] = len(
            resultado["lineas"]
        )

        if not resultado["lineas"]:
            resultado["errores"].append(
                "No se encontró ninguna línea de acción "
                "válida en el archivo."
            )

        resultado["ok"] = (
            len(resultado["errores"]) == 0
            and len(resultado["lineas"]) > 0
        )

        if resultado["ok"]:
            resultado["informacion"].append(
                "El archivo fue leído correctamente."
            )

        return resultado

    except Exception as exc:
        resultado["errores"].append(
            f"No se pudo analizar el archivo: "
            f"{type(exc).__name__} - {str(exc)}"
        )

        return resultado
