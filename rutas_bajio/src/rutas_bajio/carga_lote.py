"""Carga masiva de pedidos desde CSV, con reporte de rechazos.

Dos niveles de error:
* Problema de ARCHIVO -> ``ArchivoInvalidoError``: se revisa antes de
  procesar; detiene el lote y no se carga ninguna fila.
* Problema de FILA -> se registra un ``Rechazo`` y el lote continúa.
"""
from __future__ import annotations

import csv
from collections.abc import Iterable
from dataclasses import asdict, dataclass, field
from datetime import date
from pathlib import Path

from .excepciones import (
    ArchivoInvalidoError,
    RegistroDuplicadoError,
    ValidacionError,
)
from .gestores import GestorPedidos
from .modelos import Rechazo
from .validaciones import MOTIVOS, limpiar_clave, limpiar_texto

# 'estado' es opcional: si la columna o el valor faltan -> pendiente.
COLUMNAS_OBLIGATORIAS = (
    "folio", "clave_cliente", "producto", "cantidad",
    "origen", "destino", "fecha", "clave_ruta",
)
COLUMNAS_REPORTE = ("numero_linea", "folio", "motivo_rechazo")

Fila = tuple[int, list[str]]  # (número de línea física, valores crudos)


@dataclass
class ResultadoLote:
    """Resumen del lote: folios aceptados y filas rechazadas."""

    aceptados: list[str] = field(default_factory=list)
    rechazos: list[Rechazo] = field(default_factory=list)

    @property
    def total_filas(self) -> int:
        """Filas de datos procesadas (sin contar filas vacías)."""
        return len(self.aceptados) + len(self.rechazos)


class CargadorLote:
    """Procesa un CSV de pedidos con las mismas reglas del alta manual."""

    def __init__(self, pedidos: GestorPedidos) -> None:
        self._pedidos = pedidos

    def cargar(
        self, ruta_csv: str | Path, *, fecha_registro: date | None = None
    ) -> ResultadoLote:
        """Valida el archivo completo y después cada fila por separado.

        Args:
            ruta_csv: Archivo de entrada (UTF-8, con encabezado).
            fecha_registro: Fecha del lote; ``fecha`` no puede ser anterior.

        Raises:
            ArchivoInvalidoError: No existe, no es CSV UTF-8, falta una
                columna obligatoria o hay folios duplicados en el archivo.
        """
        ruta = Path(ruta_csv)
        columnas, filas = _leer_csv(ruta)
        _revisar_folios_duplicados(ruta, columnas, filas)
        fecha = fecha_registro or date.today()  # misma fecha para todo el lote
        resultado = ResultadoLote()
        for numero_linea, valores in filas:
            datos = dict(zip(columnas, valores))
            try:
                if len(valores) != len(columnas):
                    raise ValidacionError(MOTIVOS["columnas"])
                pedido = self._pedidos.crear(
                    datos, fecha_registro=fecha, origen="carga_lote"
                )
            except (ValidacionError, RegistroDuplicadoError) as error:
                resultado.rechazos.append(
                    Rechazo(
                        numero_linea,
                        limpiar_clave(datos.get("folio")),
                        str(error),
                    )
                )
            else:
                resultado.aceptados.append(pedido.folio)
        return resultado


def escribir_reporte(rechazos: Iterable[Rechazo], ruta: str | Path) -> Path:
    """Escribe el reporte de rechazos (sólo encabezado si no hay)."""
    destino = Path(ruta)
    with destino.open("w", encoding="utf-8-sig", newline="") as archivo:
        escritor = csv.DictWriter(archivo, fieldnames=COLUMNAS_REPORTE)
        escritor.writeheader()
        escritor.writerows(asdict(rechazo) for rechazo in rechazos)
    return destino


def _leer_csv(ruta: Path) -> tuple[list[str], list[Fila]]:
    """Lee encabezado (limpio, en minúsculas) y filas no vacías.

    Raises:
        ArchivoInvalidoError: Problemas que impiden procesar el archivo.
    """
    if not ruta.is_file():
        raise ArchivoInvalidoError(ruta.name, "no existe")
    try:
        with ruta.open(encoding="utf-8-sig", newline="") as archivo:
            lector = csv.reader(archivo)
            encabezado = next(lector, [])
            filas = [
                (lector.line_num, valores)
                for valores in lector
                if any(valor.strip() for valor in valores)  # omite vacías
            ]
    except (UnicodeDecodeError, csv.Error) as error:
        raise ArchivoInvalidoError(
            ruta.name, f"no se pudo leer como CSV UTF-8 ({error})"
        ) from error
    columnas = [limpiar_texto(c).lower() for c in encabezado]
    faltantes = [c for c in COLUMNAS_OBLIGATORIAS if c not in columnas]
    if faltantes:
        raise ArchivoInvalidoError(
            ruta.name, "faltan columnas obligatorias: " + ", ".join(faltantes)
        )
    return columnas, filas


def _revisar_folios_duplicados(
    ruta: Path, columnas: list[str], filas: list[Fila]
) -> None:
    """Un folio repetido indica archivo mal generado: detiene el lote."""
    indice = columnas.index("folio")
    primera_linea: dict[str, int] = {}
    for numero_linea, valores in filas:
        folio = limpiar_clave(valores[indice]) if indice < len(valores) else ""
        if not folio:
            continue
        if folio in primera_linea:
            raise ArchivoInvalidoError(
                ruta.name,
                f"folio '{folio}' duplicado en las líneas "
                f"{primera_linea[folio]} y {numero_linea}",
            )
        primera_linea[folio] = numero_linea
