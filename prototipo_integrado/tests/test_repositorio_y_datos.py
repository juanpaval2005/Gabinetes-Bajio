"""Repositorio en memoria y coherencia de los datos del caso PED-0101."""
from __future__ import annotations

from dataclasses import replace

import pytest

from gabinetes_bajio import (
    RegistroDuplicadoError,
    RegistroNoEncontradoError,
    RepositorioMemoria,
    crear_repositorio_demo,
)
from gabinetes_bajio.modelos import (
    Cliente,
    Componente,
    Estacion,
    MateriaPrima,
    Pedido,
    Producto,
)


# --- Repositorio ------------------------------------------------------------
def test_agregar_y_obtener():
    repo = RepositorioMemoria()
    cliente = Cliente("CLI-001", "Prueba", "León", "4771234567")
    repo.agregar(cliente)
    assert repo.obtener(Cliente, "CLI-001") is cliente
    assert repo.listar(Cliente) == [cliente]


def test_agregar_rechaza_clave_duplicada():
    repo = RepositorioMemoria([Cliente("CLI-001", "A", "León", "1")])
    with pytest.raises(RegistroDuplicadoError):
        repo.agregar(Cliente("CLI-001", "B", "Celaya", "2"))


def test_guardar_reemplaza_y_exige_que_exista():
    original = Cliente("CLI-001", "A", "León", "1")
    repo = RepositorioMemoria([original])
    repo.guardar(replace(original, nombre="B"))
    assert repo.obtener(Cliente, "CLI-001").nombre == "B"
    with pytest.raises(RegistroNoEncontradoError):
        repo.guardar(Cliente("CLI-999", "X", "León", "1"))


def test_buscar_y_obtener_un_registro_inexistente():
    repo = RepositorioMemoria()
    assert repo.buscar(Cliente, "CLI-999") is None
    with pytest.raises(RegistroNoEncontradoError):
        repo.obtener(Cliente, "CLI-999")


def test_cada_repositorio_demo_es_independiente():
    uno, otro = crear_repositorio_demo(), crear_repositorio_demo()
    uno.guardar(replace(uno.obtener(Cliente, "CLI-010"), activo=False))
    assert otro.obtener(Cliente, "CLI-010").activo is True


# --- Datos del caso PED-0101 ------------------------------------------------
def test_lista_de_materiales_apunta_a_materiales_existentes(repo):
    for componente in repo.listar(Componente):
        assert repo.obtener(Producto, componente.clave_producto)
        assert repo.obtener(MateriaPrima, componente.clave_material).activo


def test_estaciones_del_capitulo_1(repo):
    estaciones = sorted(repo.listar(Estacion), key=lambda e: e.secuencia)
    assert [e.secuencia for e in estaciones] == [1, 2, 3, 4, 5, 6]
    assert sum(e.tiempo_estandar_min for e in estaciones) == 50
    assert max(estaciones, key=lambda e: e.tiempo_estandar_min).clave == (
        "EST-03"
    )
    assert [e.clave for e in estaciones if e.requiere_inspeccion] == [
        "EST-03", "EST-04", "EST-06"
    ]


def test_pedido_del_caso(repo):
    pedido = repo.obtener(Pedido, "PED-0101")
    assert (pedido.clave_cliente, pedido.clave_producto, pedido.cantidad) == (
        "CLI-010", "GAB-400", 20
    )
    assert pedido.estado == "pendiente" and pedido.clave_ruta == ""
