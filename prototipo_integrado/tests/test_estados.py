"""Máquinas de estado del pedido y de la orden (Tablas 40 a 43)."""
from __future__ import annotations

import pytest

from gabinetes_bajio import EstadoOrden, EstadoPedido, TransicionInvalidaError
from gabinetes_bajio.estados import (
    PROHIBICIONES_ORDEN,
    PROHIBICIONES_PEDIDO,
    TRANSICIONES_ORDEN,
    TRANSICIONES_PEDIDO,
    validar_transicion,
)

P, O = EstadoPedido, EstadoOrden


def pedido(actual, nuevo):
    validar_transicion(actual, nuevo, TRANSICIONES_PEDIDO,
                       PROHIBICIONES_PEDIDO)


def orden(actual, nuevo):
    validar_transicion(actual, nuevo, TRANSICIONES_ORDEN, PROHIBICIONES_ORDEN)


@pytest.mark.parametrize("actual, nuevo", [
    (P.PENDIENTE, P.EN_PRODUCCION),
    (P.PENDIENTE, P.LISTO_PARA_ENVIO),
    (P.PENDIENTE, P.CANCELADO),
    (P.EN_PRODUCCION, P.LISTO_PARA_ENVIO),
    (P.EN_PRODUCCION, P.PENDIENTE),
    (P.EN_PRODUCCION, P.CANCELADO),
    (P.LISTO_PARA_ENVIO, P.EN_TRANSITO),
    (P.LISTO_PARA_ENVIO, P.CANCELADO),
    (P.EN_TRANSITO, P.ENTREGADO),
])
def test_transiciones_permitidas_del_pedido(actual, nuevo):
    pedido(actual, nuevo)  # no lanza


@pytest.mark.parametrize("actual, nuevo, motivo", [
    (P.PENDIENTE, P.EN_TRANSITO, "producto terminado"),
    (P.PENDIENTE, P.ENTREGADO, "fabricación y el transporte"),
    (P.EN_PRODUCCION, P.EN_TRANSITO, "producción está incompleta"),
    (P.EN_TRANSITO, P.CANCELADO, "seguimiento de la mercancía"),
    (P.LISTO_PARA_ENVIO, P.PENDIENTE, "no regresa"),
    (P.ENTREGADO, P.CANCELADO, "estado final"),
    (P.CANCELADO, P.PENDIENTE, "estado final"),
])
def test_transiciones_prohibidas_del_pedido(actual, nuevo, motivo):
    with pytest.raises(TransicionInvalidaError) as error:
        pedido(actual, nuevo)
    assert (error.value.actual, error.value.solicitado) == (
        actual.value, nuevo.value
    )
    assert motivo in error.value.motivo


@pytest.mark.parametrize("actual, nuevo", [
    (O.PLANEADA, O.LIBERADA),
    (O.PLANEADA, O.CANCELADA),
    (O.LIBERADA, O.EN_PROCESO),
    (O.LIBERADA, O.CANCELADA),
    (O.EN_PROCESO, O.TERMINADA),
])
def test_transiciones_permitidas_de_la_orden(actual, nuevo):
    orden(actual, nuevo)


@pytest.mark.parametrize("actual, nuevo, motivo", [
    (O.PLANEADA, O.EN_PROCESO, "sin materiales"),
    (O.PLANEADA, O.TERMINADA, "no se han fabricado"),
    (O.LIBERADA, O.TERMINADA, "no se han fabricado"),
    (O.EN_PROCESO, O.CANCELADA, "ya se transformó"),
    (O.TERMINADA, O.EN_PROCESO, "estado final"),
])
def test_transiciones_prohibidas_de_la_orden(actual, nuevo, motivo):
    with pytest.raises(TransicionInvalidaError) as error:
        orden(actual, nuevo)
    assert motivo in error.value.motivo


def test_los_estados_se_comparan_con_su_texto():
    """El texto del CSV y el enum son intercambiables al comparar."""
    assert P.EN_PRODUCCION == "en_produccion"
    assert O.LIBERADA == "liberada"
