"""Fixtures compartidas: repositorio con el caso PED-0101 y reloj fijo."""
from __future__ import annotations

from datetime import datetime

import pytest

from gabinetes_bajio import (
    GestorInventario,
    RepositorioMemoria,
    crear_repositorio_demo,
)


@pytest.fixture
def repo() -> RepositorioMemoria:
    """Datos del caso; cada prueba recibe una copia nueva."""
    return crear_repositorio_demo()


@pytest.fixture
def reloj():
    """Hora fija: las pruebas no dependen del momento de ejecución."""
    return lambda: datetime(2026, 10, 20, 8, 0)


@pytest.fixture
def inventario(repo, reloj) -> GestorInventario:
    return GestorInventario(repo, reloj)


@pytest.fixture
def requerimientos_ped_0101() -> dict[str, float]:
    """Lista de materiales de GAB-400 para 20 unidades (Capítulo 1)."""
    return {
        "MP-LAM-20": 120, "MP-TOR-14": 320, "MP-PIN-7035": 10,
        "MP-CAB-12": 60,
    }
