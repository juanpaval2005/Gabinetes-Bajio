"""C-01 a C-04: máquina de estados del pedido y bloqueo de atajos."""
from __future__ import annotations

import dataclasses

import pytest

from rutas_bajio import (
    EstadoPedido,
    OperacionNoPermitidaError,
    TransicionInvalidaError,
)

FOLIO = "PED-0001"


def estado(sistema) -> EstadoPedido:
    """Estado actual de PED-0001 según el gestor."""
    return sistema.pedidos.obtener(FOLIO).estado


def test_c01_pendiente_pasa_a_en_transito(sistema, crear_pedido):
    """C-01: con cliente y ruta válidos, pendiente -> en_transito."""
    crear_pedido()
    sistema.pedidos.despachar(FOLIO)
    assert estado(sistema) is EstadoPedido.EN_TRANSITO


def test_c02_pendiente_no_pasa_directo_a_entregado(sistema, crear_pedido):
    """C-02: pendiente -> entregado lanza error y conserva el estado."""
    crear_pedido()
    with pytest.raises(TransicionInvalidaError):
        sistema.pedidos.entregar(FOLIO)
    assert estado(sistema) is EstadoPedido.PENDIENTE


def test_c03_en_transito_no_se_cancela(sistema, crear_pedido):
    """C-03: en_transito -> cancelado lanza error y conserva el estado."""
    crear_pedido()
    sistema.pedidos.despachar(FOLIO)
    with pytest.raises(TransicionInvalidaError):
        sistema.pedidos.cancelar(FOLIO)
    assert estado(sistema) is EstadoPedido.EN_TRANSITO


@pytest.mark.parametrize(
    ("pasos", "intento", "final"),
    [
        (("despachar", "entregar"), "pendiente", EstadoPedido.ENTREGADO),
        (("cancelar",), "en_transito", EstadoPedido.CANCELADO),
    ],
    ids=["entregado_no_se_reabre", "cancelado_no_se_reactiva"],
)
def test_c04_estados_finales_no_se_reabren(
    sistema, crear_pedido, pasos, intento, final
):
    """C-04: entregado y cancelado no admiten ninguna transición."""
    crear_pedido()
    for paso in pasos:
        getattr(sistema.pedidos, paso)(FOLIO)
    with pytest.raises(TransicionInvalidaError, match="estado final"):
        sistema.pedidos.cambiar_estado(FOLIO, intento)
    assert estado(sistema) is final


def test_en_transito_requiere_ruta_asignada(sistema, crear_pedido):
    """Guarda de C-01: sin ruta asignada no se autoriza la salida."""
    pedido = crear_pedido(clave_ruta="")
    assert pedido.ruta is None
    with pytest.raises(TransicionInvalidaError, match="ruta vigente"):
        sistema.pedidos.despachar(FOLIO)
    assert estado(sistema) is EstadoPedido.PENDIENTE


def test_en_transito_requiere_ruta_vigente_al_despachar(
    sistema, crear_pedido
):
    """Si la ruta se da de baja después del alta, no se puede despachar."""
    crear_pedido()
    sistema.rutas.eliminar("LEO-MTY")
    with pytest.raises(TransicionInvalidaError, match="ruta vigente"):
        sistema.pedidos.despachar(FOLIO)


def test_no_hay_atajos_para_cambiar_estado(sistema, crear_pedido):
    """Ni asignación directa ni actualizar() pueden saltarse la máquina."""
    pedido = crear_pedido()
    with pytest.raises(dataclasses.FrozenInstanceError):
        pedido.estado = EstadoPedido.ENTREGADO  # type: ignore[misc]
    with pytest.raises(OperacionNoPermitidaError):
        sistema.pedidos.actualizar(FOLIO, estado="entregado")
    assert estado(sistema) is EstadoPedido.PENDIENTE


def test_historial_registra_alta_y_cambios(sistema, crear_pedido):
    """Cada alta y cambio de estado queda en la auditoría, en orden."""
    crear_pedido()
    sistema.pedidos.despachar(FOLIO)
    sistema.pedidos.entregar(FOLIO)
    pasos = [
        (r.estado_anterior, r.estado_nuevo)
        for r in sistema.pedidos.historial(FOLIO)
    ]
    assert pasos == [
        ("", "pendiente"),
        ("pendiente", "en_transito"),
        ("en_transito", "entregado"),
    ]
