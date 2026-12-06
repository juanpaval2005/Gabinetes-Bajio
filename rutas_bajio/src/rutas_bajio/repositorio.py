"""Persistencia en archivos CSV locales (sin base de datos).

Los CSV guardan sólo claves: ``pedidos.csv`` lleva ``clave_cliente`` y
``clave_ruta``, no copias de los objetos (evita datos repetidos).
"""
from __future__ import annotations

import csv
import os
from collections.abc import Callable, Iterable, Mapping
from dataclasses import fields
from datetime import date
from enum import Enum
from pathlib import Path
from typing import TypeVar

from .estados import EstadoPedido
from .excepciones import ArchivoInvalidoError, ValidacionError
from .modelos import COLUMNAS_PEDIDO, Cliente, Pedido, RegistroAuditoria, Ruta
from .validaciones import convertir_booleano

T = TypeVar("T", Cliente, Ruta, RegistroAuditoria)
Conversores = Mapping[str, Callable[[str], object]]

ARCHIVOS: dict[type, str] = {
    Cliente: "clientes.csv",
    Ruta: "rutas.csv",
    Pedido: "pedidos.csv",
    RegistroAuditoria: "auditoria.csv",
}

# Texto -> tipo según la anotación del campo (con ``from __future__ import
# annotations`` la anotación llega como cadena: 'int', 'date', ...).
_DESDE_TEXTO: dict[str, Callable[[str], object]] = {
    "str": str,
    "int": int,
    "float": float,
    "bool": lambda texto: convertir_booleano(texto, "booleano"),
    "date": date.fromisoformat,
    "EstadoPedido": EstadoPedido.normalizar,
}

_CONVERSORES_PEDIDO: dict[str, Callable[[str], object]] = {
    "folio": str, "clave_cliente": str, "producto": str, "cantidad": int,
    "origen": str, "destino": str, "fecha": date.fromisoformat,
    "estado": EstadoPedido.normalizar, "clave_ruta": str,
}


def _a_texto(valor: object) -> str:
    """Valor del modelo -> texto CSV (bool 'si'/'no', fecha ISO, enum)."""
    if isinstance(valor, bool):
        return "si" if valor else "no"
    if isinstance(valor, Enum):
        return str(valor.value)
    if isinstance(valor, date):
        return valor.isoformat()
    return str(valor)


class RepositorioCSV:
    """Lee y escribe cada entidad en su CSV dentro de ``directorio``."""

    def __init__(self, directorio: str | Path) -> None:
        self.directorio = Path(directorio)
        self.directorio.mkdir(parents=True, exist_ok=True)

    def ruta(self, tipo: type) -> Path:
        """Ruta del CSV que guarda la entidad ``tipo``."""
        return self.directorio / ARCHIVOS[tipo]

    # --- Lectura ------------------------------------------------------------
    def leer(self, tipo: type[T]) -> list[T]:
        """Clientes, rutas o auditoría guardados; [] si no hay archivo.

        Raises:
            ArchivoInvalidoError: Faltan columnas o hay un valor corrupto.
        """
        conversores = {c.name: _DESDE_TEXTO[str(c.type)] for c in fields(tipo)}
        return [
            tipo(**valores)
            for _, valores in self._leer_filas(self.ruta(tipo), conversores)
        ]

    def leer_pedidos(self) -> list[tuple[int, dict[str, object]]]:
        """Filas tipadas de ``pedidos.csv`` con su número de línea.

        Las claves se enlazan con los objetos en ``GestorPedidos.restaurar``.

        Raises:
            ArchivoInvalidoError: Faltan columnas o hay un valor corrupto.
        """
        return self._leer_filas(self.ruta(Pedido), _CONVERSORES_PEDIDO)

    @staticmethod
    def _leer_filas(
        ruta: Path, conversores: Conversores
    ) -> list[tuple[int, dict[str, object]]]:
        """Lee y convierte cada columna; un valor corrupto invalida todo."""
        if not ruta.exists():
            return []
        with ruta.open(encoding="utf-8-sig", newline="") as archivo:
            lector = csv.DictReader(archivo)
            presentes = lector.fieldnames or []
            faltantes = [c for c in conversores if c not in presentes]
            if faltantes:
                raise ArchivoInvalidoError(
                    ruta.name, "faltan columnas: " + ", ".join(faltantes)
                )
            filas: list[tuple[int, dict[str, object]]] = []
            for fila in lector:
                try:
                    filas.append((lector.line_num, {
                        columna: convertir(fila[columna] or "")
                        for columna, convertir in conversores.items()
                    }))
                except (ValueError, ValidacionError) as error:
                    raise ArchivoInvalidoError(
                        ruta.name, f"línea {lector.line_num}: {error}"
                    ) from error
        return filas

    # --- Escritura ----------------------------------------------------------
    def escribir(self, tipo: type[T], registros: Iterable[T]) -> Path:
        """Reescribe el CSV de clientes, rutas o auditoría."""
        columnas = [c.name for c in fields(tipo)]
        filas = ({c: getattr(r, c) for c in columnas} for r in registros)
        return self._escribir_filas(self.ruta(tipo), columnas, filas)

    def escribir_pedidos(self, pedidos: Iterable[Pedido]) -> Path:
        """Reescribe ``pedidos.csv`` guardando claves en lugar de objetos."""
        return self._escribir_filas(
            self.ruta(Pedido), COLUMNAS_PEDIDO,
            (pedido.a_registro() for pedido in pedidos),
        )

    @staticmethod
    def _escribir_filas(
        ruta: Path,
        columnas: Iterable[str],
        filas: Iterable[Mapping[str, object]],
    ) -> Path:
        """Escritura atómica: archivo temporal + ``os.replace``."""
        columnas = list(columnas)
        temporal = ruta.with_suffix(".tmp")
        with temporal.open("w", encoding="utf-8-sig", newline="") as archivo:
            escritor = csv.writer(archivo)
            escritor.writerow(columnas)
            escritor.writerows(
                [_a_texto(fila[c]) for c in columnas] for fila in filas
            )
        os.replace(temporal, ruta)  # nunca deja un CSV a medio escribir
        return ruta
