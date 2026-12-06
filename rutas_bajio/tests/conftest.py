"""Fixtures compartidas: sistema con catálogo mínimo y datos válidos."""
from __future__ import annotations

from collections.abc import Callable
from datetime import date
from pathlib import Path

import pytest

from rutas_bajio import Pedido, SistemaRutasBajio

ENCABEZADO = (
    "folio,clave_cliente,producto,cantidad,origen,destino,fecha,estado,"
    "clave_ruta"
)


@pytest.fixture
def fecha_registro() -> date:
    """Fecha fija del lote: las pruebas no dependen del día de ejecución."""
    return date(2026, 11, 1)


@pytest.fixture
def sistema(tmp_path: Path) -> SistemaRutasBajio:
    """CLI-001 activo, CLI-002 inactivo; LEO-MTY vigente, AGS-SLP no."""
    sistema = SistemaRutasBajio(tmp_path)
    clientes, rutas = sistema.clientes, sistema.rutas
    clientes.crear("CLI-001", "Abarrotes El Bajío", "León", "477 123 4567")
    clientes.crear(
        "CLI-002", "Ferretería Cerrada", "Celaya", "461-765-4321",
        activo=False,
    )
    rutas.crear("LEO-MTY", "León", "Monterrey", 650, "8 h", "Fletes Norte")
    rutas.crear(
        "AGS-SLP", "Aguascalientes", "San Luis Potosí", 170, "2 h",
        "Fletes Centro", vigente=False,
    )
    return sistema


@pytest.fixture
def datos_pedido() -> dict[str, str]:
    """Fila válida de pedido, como llegaría de un CSV."""
    return {
        "folio": "PED-0001", "clave_cliente": "CLI-001",
        "producto": "Tornillos", "cantidad": "100", "origen": "León",
        "destino": "Monterrey", "fecha": "2026-11-20", "estado": "",
        "clave_ruta": "LEO-MTY",
    }


@pytest.fixture
def crear_pedido(
    sistema: SistemaRutasBajio,
    datos_pedido: dict[str, str],
    fecha_registro: date,
) -> Callable[..., Pedido]:
    """Fábrica: crea PED-0001 con los cambios indicados."""
    def _crear(**cambios: str) -> Pedido:
        return sistema.pedidos.crear(
            {**datos_pedido, **cambios}, fecha_registro=fecha_registro
        )
    return _crear


@pytest.fixture
def escribir_lote(tmp_path: Path) -> Callable[..., Path]:
    """Fábrica: escribe lote.csv con encabezado y las filas dadas."""
    def _escribir(*filas: str, encabezado: str = ENCABEZADO) -> Path:
        ruta = tmp_path / "lote.csv"
        ruta.write_text("\n".join((encabezado, *filas)) + "\n", "utf-8")
        return ruta
    return _escribir
