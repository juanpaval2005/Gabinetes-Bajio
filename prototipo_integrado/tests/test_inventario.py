"""P1 — reglas RN-P1-01 a RN-P1-07 y descuento todo o nada."""
from __future__ import annotations

import pytest

from gabinetes_bajio import (
    InventarioInsuficienteError,
    OperacionNoPermitidaError,
    RegistroDuplicadoError,
    RegistroNoEncontradoError,
    ValidacionError,
)


def existencias(inventario):
    return {m.clave: m.existencia for m in inventario.listar()}


# --- Catálogo ---------------------------------------------------------------
def test_crear_material_registra_la_existencia_inicial(inventario):
    material = inventario.crear_material(" mp-sol-1 ", "Soldadura", "kg",
                                         10, existencia=25)
    assert (material.clave, material.existencia) == ("MP-SOL-1", 25)
    [movimiento] = inventario.movimientos("MP-SOL-1")
    assert (movimiento.tipo, movimiento.cantidad) == ("entrada", 25)


def test_crear_material_acumula_todos_los_motivos(inventario):
    with pytest.raises(ValidacionError) as error:
        inventario.crear_material("MP--X", "", "galon", -1)
    assert len(error.value.motivos) == 4


def test_clave_de_material_unica(inventario):
    with pytest.raises(RegistroDuplicadoError):
        inventario.crear_material("MP-LAM-20", "Otra lámina", "kg", 0)


def test_la_existencia_no_se_edita_directamente(inventario):
    """RN-P1-03: la existencia solo cambia con movimientos."""
    with pytest.raises(OperacionNoPermitidaError):
        inventario.actualizar("MP-PIN-7035", existencia=500)
    assert inventario.obtener("MP-PIN-7035").existencia == 80


def test_actualizar_campos_editables(inventario):
    material = inventario.actualizar("MP-PIN-7035", stock_minimo=60)
    assert material.stock_minimo == 60
    assert inventario.bajo_minimo() == []


def test_material_dado_de_baja_no_admite_movimientos(inventario):
    """RN-P1-06."""
    inventario.eliminar("MP-CAB-12")
    with pytest.raises(ValidacionError):
        inventario.registrar_entrada("MP-CAB-12", 10)


# --- Movimientos ------------------------------------------------------------
def test_entrada_y_retiro_registran_la_existencia_resultante(inventario):
    inventario.registrar_entrada("MP-CAB-12", 50, "compra")
    retiro = inventario.registrar_retiro("MP-CAB-12", 30)
    assert retiro.existencia_resultante == 320
    assert [m.tipo for m in inventario.movimientos("MP-CAB-12")] == [
        "entrada", "salida"
    ]


def test_retiro_mayor_a_la_existencia(inventario):
    """RN-P1-02 y RN-P1-04: la existencia nunca queda negativa."""
    with pytest.raises(InventarioInsuficienteError) as error:
        inventario.registrar_retiro("MP-PIN-7035", 81)
    assert error.value.faltantes == {"MP-PIN-7035": (81, 80)}
    assert inventario.obtener("MP-PIN-7035").existencia == 80
    assert inventario.movimientos() == []


@pytest.mark.parametrize("cantidad", [0, -5, "10", True])
def test_cantidad_invalida_en_entrada(inventario, cantidad):
    with pytest.raises(ValidacionError):
        inventario.registrar_entrada("MP-CAB-12", cantidad)


def test_ajuste_con_signo_y_motivo(inventario):
    ajuste = inventario.ajustar("MP-TOR-14", -40, "conteo físico")
    assert (ajuste.cantidad, ajuste.existencia_resultante) == (-40, 11_960)
    with pytest.raises(ValidacionError):
        inventario.ajustar("MP-TOR-14", 0, "conteo físico")
    with pytest.raises(ValidacionError):
        inventario.ajustar("MP-TOR-14", 5, "  ")
    with pytest.raises(InventarioInsuficienteError):
        inventario.ajustar("MP-TOR-14", -20_000, "conteo físico")


# --- Liberación de una orden: todo o nada -----------------------------------
def test_disponibilidad_del_caso_ped_0101(
    inventario, requerimientos_ped_0101
):
    assert inventario.verificar_disponibilidad(requerimientos_ped_0101) == {}


def test_descontar_el_caso_ped_0101(inventario, requerimientos_ped_0101):
    """Cuatro salidas; la pintura queda en 70 L, bajo su mínimo de 100 L."""
    salidas = inventario.descontar(requerimientos_ped_0101, "OP-0101")
    assert [(m.clave_material, m.cantidad) for m in salidas] == [
        ("MP-LAM-20", 120), ("MP-TOR-14", 320), ("MP-PIN-7035", 10),
        ("MP-CAB-12", 60),
    ]
    assert {m.id_orden for m in salidas} == {"OP-0101"}
    assert existencias(inventario) == {
        "MP-LAM-20": 330, "MP-TOR-14": 11_680, "MP-PIN-7035": 70,
        "MP-CAB-12": 240,
    }
    assert [m.clave for m in inventario.bajo_minimo()] == ["MP-PIN-7035"]


def test_descontar_no_aplica_nada_si_falta_un_material(
    inventario, requerimientos_ped_0101
):
    """RN-P3-05: con un faltante no hay descuento parcial."""
    antes = existencias(inventario)
    requerimientos = {**requerimientos_ped_0101, "MP-PIN-7035": 100}
    with pytest.raises(InventarioInsuficienteError) as error:
        inventario.descontar(requerimientos, "OP-0102")
    assert error.value.faltantes == {"MP-PIN-7035": (100, 80)}
    assert existencias(inventario) == antes
    assert inventario.movimientos() == []


def test_descontar_material_inexistente(inventario):
    with pytest.raises(RegistroNoEncontradoError):
        inventario.descontar({"MP-XXX": 1}, "OP-0103")


def test_reintegrar_devuelve_todo_una_sola_vez(
    inventario, requerimientos_ped_0101
):
    antes = existencias(inventario)
    inventario.descontar(requerimientos_ped_0101, "OP-0101")
    devoluciones = inventario.reintegrar("OP-0101")
    assert [m.tipo for m in devoluciones] == ["devolucion"] * 4
    assert existencias(inventario) == antes
    with pytest.raises(OperacionNoPermitidaError):
        inventario.reintegrar("OP-0101")


def test_reintegrar_una_orden_sin_salidas(inventario):
    with pytest.raises(RegistroNoEncontradoError):
        inventario.reintegrar("OP-9999")


def test_los_movimientos_usan_el_reloj_y_un_consecutivo(inventario):
    inventario.registrar_entrada("MP-CAB-12", 1)
    inventario.registrar_entrada("MP-CAB-12", 1)
    ids = [m.id_movimiento for m in inventario.movimientos()]
    assert ids == ["MOV-000001", "MOV-000002"]
    assert inventario.movimientos()[0].marca_tiempo.isoformat() == (
        "2026-10-20T08:00:00"
    )
