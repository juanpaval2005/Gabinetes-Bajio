"""Integración P1 → P2 → P3 a través de la fachada (2.5.4)."""
from __future__ import annotations

import pytest

from gabinetes_bajio import (
    EstadoOrden,
    EstadoPedido,
    IntegracionError,
    InventarioInsuficienteError,
    OperacionNoPermitidaError,
    TransicionInvalidaError,
)
from gabinetes_bajio.datos_demo import FECHA_CASO
from gabinetes_bajio.demo import ejecutar_demo


@pytest.fixture
def pedido_chico(sistema):
    """Pedido de 2 piezas para recorrer el flujo con pocas unidades."""
    return sistema.pedidos.crear("PED-0200", "CLI-010", "GAB-400", 2,
                                 "Celaya", "Guanajuato", FECHA_CASO)


def test_generar_orden_por_lo_que_falta(sistema):
    orden = sistema.generar_orden_para_pedido("PED-0101", "OP-0101")
    assert (orden.cantidad, orden.id_pedido) == (20, "PED-0101")
    with pytest.raises(OperacionNoPermitidaError):
        sistema.generar_orden_para_pedido("PED-0101")
    sistema.cancelar_orden("OP-0101")
    assert sistema.generar_orden_para_pedido("PED-0101").cantidad == 20


def test_liberar_pone_el_pedido_en_produccion_con_alerta(sistema):
    """RN-INT-02 y RN-INT-06: la alerta no bloquea la liberación."""
    sistema.generar_orden_para_pedido("PED-0101", "OP-0101")
    resultado = sistema.liberar_orden("OP-0101")
    assert resultado.orden.estado == EstadoOrden.LIBERADA
    assert resultado.pedido.estado == EstadoPedido.EN_PRODUCCION
    assert [m.clave for m in resultado.alertas] == ["MP-PIN-7035"]


def test_sin_material_nada_cambia(sistema):
    """RN-INT-04: ni la orden, ni el pedido, ni el inventario."""
    sistema.pedidos.crear("PED-0300", "CLI-010", "GAB-400", 200,
                          "Celaya", "Guanajuato", FECHA_CASO)
    sistema.generar_orden_para_pedido("PED-0300", "OP-0300")
    with pytest.raises(InventarioInsuficienteError):
        sistema.liberar_orden("OP-0300")
    assert sistema.ordenes.obtener("OP-0300").estado == "planeada"
    assert sistema.pedidos.obtener("PED-0300").estado == "pendiente"
    assert sistema.inventario.movimientos() == []


def test_pedido_cancelado_por_fuera_bloquea_la_liberacion(sistema):
    """RN-INT-04: si P2 no admite el cambio, P1 no descuenta."""
    sistema.generar_orden_para_pedido("PED-0101", "OP-0101")
    sistema.pedidos.cancelar("PED-0101")  # sin pasar por la fachada
    with pytest.raises(IntegracionError):
        sistema.liberar_orden("OP-0101")
    assert sistema.inventario.movimientos() == []


def test_terminar_deja_el_pedido_listo(sistema, pedido_chico, fabricar):
    """RN-INT-03."""
    sistema.generar_orden_para_pedido("PED-0200", "OP-0200")
    sistema.liberar_orden("OP-0200")
    fabricar("OP-0200", 1)
    fabricar("OP-0200", 2)
    resultado = sistema.terminar_orden("OP-0200")
    assert resultado.pedido.estado == EstadoPedido.LISTO_PARA_ENVIO


def test_con_otra_orden_pendiente_el_pedido_sigue(sistema, pedido_chico,
                                                  fabricar):
    sistema.ordenes.crear("GAB-400", 1, "PED-0200", id_orden="OP-0201")
    sistema.generar_orden_para_pedido("PED-0200", "OP-0202")
    sistema.liberar_orden("OP-0201")
    fabricar("OP-0201", 1)
    resultado = sistema.terminar_orden("OP-0201")
    assert resultado.pedido.estado == EstadoPedido.EN_PRODUCCION


def test_cancelar_orden_liberada_regresa_el_pedido(sistema):
    sistema.generar_orden_para_pedido("PED-0101", "OP-0101")
    sistema.liberar_orden("OP-0101")
    resultado = sistema.cancelar_orden("OP-0101")
    assert resultado.pedido.estado == EstadoPedido.PENDIENTE
    assert sistema.inventario.obtener("MP-PIN-7035").existencia == 80


def test_cancelar_pedido_resuelve_sus_ordenes(sistema, paso):
    """RN-INT-05: la orden en proceso sigue como producción para stock."""
    sistema.ordenes.crear("GAB-400", 10, "PED-0101", id_orden="OP-0101")
    sistema.ordenes.crear("GAB-400", 10, "PED-0101", id_orden="OP-0102")
    sistema.liberar_orden("OP-0101")
    paso("OP-0101", 1, "EST-01")
    pedido, ordenes = sistema.cancelar_pedido("PED-0101")
    assert pedido.estado == EstadoPedido.CANCELADO
    assert [(o.id_orden, o.estado, o.id_pedido) for o in ordenes] == [
        ("OP-0101", EstadoOrden.EN_PROCESO, ""),
        ("OP-0102", EstadoOrden.CANCELADA, "PED-0101"),
    ]


def test_despachar_valida_antes_de_asignar_la_ruta(sistema):
    with pytest.raises(TransicionInvalidaError):
        sistema.despachar("PED-0101", "CEL-GTO")
    assert sistema.pedidos.obtener("PED-0101").clave_ruta == ""


def test_demo_del_caso_ped_0101():
    """Flujo completo: 20 unidades, un reproceso y entrega en 278 min."""
    lineas: list[str] = []
    sistema = ejecutar_demo(lineas.append)
    assert sistema.pedidos.obtener("PED-0101").estado == "entregado"
    orden = sistema.ordenes.obtener("OP-0101")
    assert (orden.estado, orden.cantidad_terminada) == ("terminada", 20)
    texto = "\n".join(lineas)
    assert "Alerta: MP-PIN-7035 quedó en 70 L" in texto
    assert "la última salió a los 278 min (estimado 278)" in texto
    assert "Unidad 7 rechazada en EST-04" in texto
