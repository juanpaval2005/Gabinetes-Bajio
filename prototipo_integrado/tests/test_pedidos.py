"""P2 — alta, rutas y máquina de estados ampliada con sus guardas."""
from __future__ import annotations

from dataclasses import replace

import pytest

from gabinetes_bajio import (
    EstadoPedido,
    OperacionNoPermitidaError,
    RegistroDuplicadoError,
    TransicionInvalidaError,
    ValidacionError,
)
from gabinetes_bajio.datos_demo import FECHA_CASO
from gabinetes_bajio.modelos import Cliente


def crear_pedido(pedidos, folio="PED-0200", cantidad=2, **cambios):
    datos = dict(folio=folio, clave_cliente="CLI-010",
                 clave_producto="GAB-400", cantidad=cantidad,
                 origen="Celaya", destino="Guanajuato", fecha=FECHA_CASO)
    return pedidos.crear(**{**datos, **cambios})


# --- Alta -------------------------------------------------------------------
def test_crear_pedido_limpia_y_queda_pendiente(pedidos):
    pedido = crear_pedido(pedidos, folio=" ped-0200 ",
                          origen="  Celaya ")
    assert (pedido.folio, pedido.origen) == ("PED-0200", "Celaya")
    assert pedido.estado == "pendiente"


def test_crear_pedido_acumula_todos_los_motivos(pedidos):
    with pytest.raises(ValidacionError) as error:
        crear_pedido(pedidos, clave_cliente="CLI-011",
                     clave_producto="GAB-999", cantidad=30_001,
                     destino="celaya")
    assert len(error.value.motivos) == 4


@pytest.mark.parametrize("cantidad", [0, 2.0, True, "5"])
def test_cantidad_entera_positiva(pedidos, cantidad):
    with pytest.raises(ValidacionError):
        crear_pedido(pedidos, cantidad=cantidad)


def test_folio_unico(pedidos):
    with pytest.raises(RegistroDuplicadoError):
        crear_pedido(pedidos, folio="PED-0101")


# --- Ruta -------------------------------------------------------------------
def test_asignar_ruta_vigente(pedidos):
    assert pedidos.asignar_ruta("PED-0101", "cel-gto").clave_ruta == (
        "CEL-GTO"
    )
    with pytest.raises(ValidacionError):
        pedidos.asignar_ruta("PED-0101", "LEO-QRO")


def test_no_se_cambia_la_ruta_de_un_pedido_cancelado(pedidos):
    pedidos.cancelar("PED-0101")
    with pytest.raises(OperacionNoPermitidaError):
        pedidos.asignar_ruta("PED-0101", "CEL-GTO")


# --- Transiciones (2.6.1) ---------------------------------------------------
def test_transicion_prohibida_con_su_justificacion(pedidos):
    with pytest.raises(TransicionInvalidaError, match="calidad"):
        pedidos.despachar("PED-0101")


def test_estado_final_no_se_reabre(pedidos):
    pedidos.cancelar("PED-0101")
    with pytest.raises(TransicionInvalidaError, match="estado final"):
        pedidos.cambiar_estado("PED-0101", "pendiente")


def test_estado_inexistente(pedidos):
    with pytest.raises(ValidacionError):
        pedidos.cambiar_estado("PED-0101", "perdido")


def test_iniciar_produccion_exige_orden_liberada(pedidos, ordenes):
    """RN-INT-02: una orden solo planeada no basta."""
    with pytest.raises(TransicionInvalidaError, match="orden liberada"):
        pedidos.iniciar_produccion("PED-0101")
    ordenes.crear("GAB-400", 20, "PED-0101", id_orden="OP-0101")
    with pytest.raises(TransicionInvalidaError):
        pedidos.iniciar_produccion("PED-0101")
    ordenes.liberar("OP-0101")
    assert pedidos.iniciar_produccion("PED-0101").estado == (
        EstadoPedido.EN_PRODUCCION
    )


def test_regresa_a_pendiente_si_su_orden_se_cancela(pedidos, ordenes):
    ordenes.crear("GAB-400", 20, "PED-0101", id_orden="OP-0101")
    ordenes.liberar("OP-0101")
    pedidos.iniciar_produccion("PED-0101")
    with pytest.raises(TransicionInvalidaError):
        pedidos.regresar_a_pendiente("PED-0101")
    ordenes.cancelar("OP-0101")
    assert pedidos.regresar_a_pendiente("PED-0101").estado == "pendiente"
    assert pedidos.ordenes_vinculadas("PED-0101") == []


def test_listo_para_envio_exige_ordenes_terminadas_y_suficientes(
    pedidos, ordenes, fabricar
):
    """RN-INT-03: dos órdenes de 1 unidad cubren un pedido de 2."""
    crear_pedido(pedidos)
    with pytest.raises(TransicionInvalidaError, match="no tiene órdenes"):
        pedidos.marcar_listo("PED-0200")
    for id_orden in ("OP-0201", "OP-0202"):
        ordenes.crear("GAB-400", 1, "PED-0200", id_orden=id_orden)
        ordenes.liberar(id_orden)
    pedidos.iniciar_produccion("PED-0200")
    fabricar("OP-0201", 1)
    ordenes.terminar("OP-0201")
    with pytest.raises(TransicionInvalidaError, match="sin terminar"):
        pedidos.marcar_listo("PED-0200")
    fabricar("OP-0202", 1)
    ordenes.terminar("OP-0202")
    assert pedidos.marcar_listo("PED-0200").estado == "listo_para_envio"


def test_unidades_terminadas_insuficientes(pedidos, ordenes, fabricar):
    crear_pedido(pedidos)
    ordenes.crear("GAB-400", 1, "PED-0200", id_orden="OP-0201")
    ordenes.liberar("OP-0201")
    fabricar("OP-0201", 1)
    ordenes.terminar("OP-0201")
    with pytest.raises(TransicionInvalidaError, match="1 unidades"):
        pedidos.marcar_listo("PED-0200")


def test_flujo_completo_hasta_la_entrega(repo, pedidos, ordenes, fabricar):
    """RN-P2-11: el reparto exige ruta vigente y cliente activo."""
    crear_pedido(pedidos)
    ordenes.crear("GAB-400", 2, "PED-0200", id_orden="OP-0200")
    ordenes.liberar("OP-0200")
    pedidos.iniciar_produccion("PED-0200")
    fabricar("OP-0200", 1)
    fabricar("OP-0200", 2)
    ordenes.terminar("OP-0200")
    pedidos.marcar_listo("PED-0200")
    with pytest.raises(TransicionInvalidaError, match="ruta"):
        pedidos.despachar("PED-0200")
    pedidos.asignar_ruta("PED-0200", "CEL-GTO")
    cliente = repo.obtener(Cliente, "CLI-010")
    repo.guardar(replace(cliente, activo=False))
    with pytest.raises(TransicionInvalidaError, match="cliente"):
        pedidos.despachar("PED-0200")
    repo.guardar(cliente)
    pedidos.despachar("PED-0200")
    assert pedidos.entregar("PED-0200").estado == "entregado"
    assert [p.folio for p in pedidos.listar("entregado")] == ["PED-0200"]
