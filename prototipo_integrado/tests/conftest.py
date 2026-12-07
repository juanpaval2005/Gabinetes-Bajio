"""Fixtures compartidas: repositorio con el caso PED-0101 y reloj fijo."""
from __future__ import annotations

from datetime import datetime, timedelta

import pytest

from gabinetes_bajio import (
    GestorEstaciones,
    GestorInventario,
    GestorOrdenes,
    GestorPedidos,
    GestorProductos,
    RepositorioMemoria,
    SistemaGabinetesBajio,
    crear_repositorio_demo,
)

INICIO_TURNO = datetime(2026, 10, 20, 8, 0)


@pytest.fixture
def repo() -> RepositorioMemoria:
    """Datos del caso; cada prueba recibe una copia nueva."""
    return crear_repositorio_demo()


@pytest.fixture
def reloj():
    """Hora fija: las pruebas no dependen del momento de ejecución."""
    return lambda: INICIO_TURNO


@pytest.fixture
def inventario(repo, reloj) -> GestorInventario:
    return GestorInventario(repo, reloj)


@pytest.fixture
def productos(repo) -> GestorProductos:
    return GestorProductos(repo)


@pytest.fixture
def estaciones(repo) -> GestorEstaciones:
    return GestorEstaciones(repo)


@pytest.fixture
def pedidos(repo) -> GestorPedidos:
    return GestorPedidos(repo)


@pytest.fixture
def ordenes(repo, inventario, productos, estaciones, reloj) -> GestorOrdenes:
    return GestorOrdenes(repo, inventario, productos, estaciones, reloj)


@pytest.fixture
def sistema(repo, reloj) -> SistemaGabinetesBajio:
    return SistemaGabinetesBajio(repo, reloj)


@pytest.fixture
def requerimientos_ped_0101() -> dict[str, float]:
    """Lista de materiales de GAB-400 para 20 unidades (Capítulo 1)."""
    return {
        "MP-LAM-20": 120, "MP-TOR-14": 320, "MP-PIN-7035": 10,
        "MP-CAB-12": 60,
    }


@pytest.fixture
def paso(ordenes, estaciones):
    """Registra una operación con la duración estándar de la estación."""
    def registrar(id_orden, unidad, clave, inicio=INICIO_TURNO):
        minutos = estaciones.obtener(clave).tiempo_estandar_min
        fin = inicio + timedelta(minutes=minutos)
        return ordenes.registrar_paso(id_orden, unidad, clave, inicio, fin)
    return registrar


@pytest.fixture
def fabricar(ordenes, estaciones, paso):
    """Lleva una unidad por las seis estaciones con inspección aprobada."""
    def recorrer(id_orden, unidad):
        for estacion in estaciones.listar():
            paso(id_orden, unidad, estacion.clave)
            if estacion.requiere_inspeccion:
                ordenes.registrar_inspeccion(id_orden, unidad,
                                             estacion.clave, "aprobado")
    return recorrer
