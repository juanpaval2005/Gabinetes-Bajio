"""Datos de prueba del caso PED-0101 (Capítulo 1 y Capítulo 2, 2.2).

Son datos fijos para demostrar el flujo sin base de datos. Las
existencias se cargan como saldos iniciales; a partir de ahí solo
cambian mediante movimientos del :class:`GestorInventario`.

Los stocks mínimos de lámina, tornillos y cable, el teléfono del cliente
y los datos de las rutas no vienen del caso: son valores de ejemplo.
"""
from __future__ import annotations

from datetime import date

from .modelos import (
    Cliente,
    Componente,
    Estacion,
    MateriaPrima,
    Pedido,
    Producto,
    Ruta,
)
from .repositorio import Entidad, RepositorioMemoria

FECHA_CASO = date(2026, 10, 19)


def registros_demo() -> list[Entidad]:
    """Catálogos, inventario y el pedido PED-0101 en estado pendiente."""
    return [
        # P2: clientes y rutas
        Cliente("CLI-010", "Constructora Guanajuato S.A.", "Celaya",
                "4611234567"),
        Cliente("CLI-011", "Tableros del Centro", "León", "4777654321",
                activo=False),
        Ruta("CEL-GTO", "Celaya", "Guanajuato", 105.0, "2 h",
             "Fletes del Bajío"),
        Ruta("LEO-QRO", "León", "Querétaro", 190.0, "3 h",
             "Transportes Centro", vigente=False),
        # P3: producto, lista de materiales y estaciones
        Producto("GAB-400", "Gabinete eléctrico", 400, 300, 200,
                 "Gris RAL 7035"),
        Componente("GAB-400", "MP-LAM-20", 6),
        Componente("GAB-400", "MP-TOR-14", 16),
        Componente("GAB-400", "MP-PIN-7035", 0.5),
        Componente("GAB-400", "MP-CAB-12", 3),
        Estacion("EST-01", "Corte de lámina", 1, 6, False),
        Estacion("EST-02", "Doblez", 2, 8, False),
        Estacion("EST-03", "Soldadura y armado", 3, 12, True),
        Estacion("EST-04", "Pintura electrostática", 4, 10, True),
        Estacion("EST-05", "Ensamble eléctrico", 5, 9, False),
        Estacion("EST-06", "Inspección final y empaque", 6, 5, True),
        # P1: materias primas (existencia, stock mínimo)
        MateriaPrima("MP-LAM-20", "Lámina de acero calibre 20", "kg",
                     450, 100),
        MateriaPrima("MP-TOR-14", 'Tornillo hexagonal de 1/4"', "pza",
                     12_000, 2_000),
        MateriaPrima("MP-PIN-7035", "Pintura gris RAL 7035", "L", 80, 100),
        MateriaPrima("MP-CAB-12", "Cable calibre 12 AWG", "m", 300, 50),
        # P2: el pedido del caso, todavía sin ruta
        Pedido("PED-0101", "CLI-010", "GAB-400", 20, "Celaya",
               "Guanajuato", FECHA_CASO),
    ]


def crear_repositorio_demo() -> RepositorioMemoria:
    """Repositorio nuevo con los datos del caso (independiente en cada uso)."""
    return RepositorioMemoria(registros_demo())
