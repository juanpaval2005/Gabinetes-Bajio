"""P3 — ciclo de la orden, secuencia de estaciones e inspecciones."""
from __future__ import annotations

from datetime import date, timedelta

import pytest

from gabinetes_bajio import (
    EstadoOrden,
    InventarioInsuficienteError,
    OperacionNoPermitidaError,
    SecuenciaInvalidaError,
    TransicionInvalidaError,
    UnidadNoConformeError,
    ValidacionError,
)
from gabinetes_bajio.modelos import Producto


@pytest.fixture
def op_0101(ordenes):
    """La orden del caso: 20 GAB-400 para PED-0101, todavía planeada."""
    return ordenes.crear("GAB-400", 20, "PED-0101", id_orden="OP-0101")


@pytest.fixture
def liberada(ordenes, op_0101):
    return ordenes.liberar("OP-0101")


# --- Alta (RN-P3-09 y RN-INT-01) --------------------------------------------
def test_crear_orden_del_caso(op_0101):
    assert op_0101.estado == EstadoOrden.PLANEADA
    assert (op_0101.id_pedido, op_0101.fecha_creacion) == (
        "PED-0101", date(2026, 10, 20)
    )


def test_consecutivo_de_ordenes(ordenes, op_0101):
    assert ordenes.crear("GAB-400", 5).id_orden == "OP-0002"
    assert ordenes.crear("GAB-400", 5).id_orden == "OP-0003"


def test_orden_de_producto_sin_lista_de_materiales(repo, ordenes):
    repo.agregar(Producto("GAB-600", "Gabinete", 600, 400, 250, "Gris"))
    with pytest.raises(ValidacionError, match="lista de materiales"):
        ordenes.crear("GAB-600", 5)


def test_pedido_incompatible(repo, ordenes, pedidos):
    """RN-INT-01: pedido existente, mismo producto y aún sin fabricar."""
    repo.agregar(Producto("GAB-600", "Gabinete", 600, 400, 250, "Gris"))
    with pytest.raises(ValidacionError, match="no existe"):
        ordenes.crear("GAB-400", 5, "PED-9999")
    with pytest.raises(ValidacionError, match="es de GAB-400"):
        ordenes.crear("GAB-600", 5, "PED-0101")
    pedidos.cancelar("PED-0101")
    with pytest.raises(ValidacionError) as error:
        ordenes.crear("GAB-400", 5, "PED-0101")
    assert "cancelado" in str(error.value)


def test_actualizar_solo_planeada(ordenes, op_0101):
    """RN-P3-07."""
    assert ordenes.actualizar("OP-0101", cantidad=25).cantidad == 25
    with pytest.raises(OperacionNoPermitidaError):
        ordenes.actualizar("OP-0101", estado="liberada")
    ordenes.liberar("OP-0101")
    with pytest.raises(OperacionNoPermitidaError):
        ordenes.actualizar("OP-0101", cantidad=10)


def test_vincular_y_desvincular(ordenes):
    orden = ordenes.crear("GAB-400", 20)
    assert ordenes.vincular_pedido(orden.id_orden, "ped-0101").id_pedido == (
        "PED-0101"
    )
    assert ordenes.listar(id_pedido="PED-0101") == [
        ordenes.obtener(orden.id_orden)
    ]
    assert ordenes.desvincular(orden.id_orden).id_pedido == ""


# --- Liberación (RN-P3-04 y RN-P3-05) ---------------------------------------
def test_liberar_descuenta_el_material(inventario, liberada):
    assert liberada.estado == EstadoOrden.LIBERADA
    assert liberada.fecha_liberacion == date(2026, 10, 20)
    assert {m.id_orden for m in inventario.movimientos()} == {"OP-0101"}
    assert [m.clave for m in inventario.bajo_minimo()] == ["MP-PIN-7035"]


def test_liberar_sin_material_deja_la_orden_planeada(inventario, ordenes):
    orden = ordenes.crear("GAB-400", 200)  # 1,200 kg de lámina; hay 450
    with pytest.raises(InventarioInsuficienteError) as error:
        ordenes.liberar(orden.id_orden)
    assert set(error.value.faltantes) == {
        "MP-LAM-20", "MP-PIN-7035", "MP-CAB-12"
    }
    assert ordenes.obtener(orden.id_orden).estado == EstadoOrden.PLANEADA
    assert inventario.movimientos() == []


def test_no_se_libera_dos_veces(ordenes, liberada):
    with pytest.raises(TransicionInvalidaError):
        ordenes.liberar("OP-0101")


# --- Secuencia (RN-P3-01 y RN-P3-02) ----------------------------------------
def test_orden_planeada_no_admite_pasos(op_0101, paso):
    with pytest.raises(OperacionNoPermitidaError):
        paso("OP-0101", 1, "EST-01")


def test_el_primer_paso_pone_la_orden_en_proceso(ordenes, liberada, paso):
    registro = paso("OP-0101", 1, "EST-01")
    assert registro.id_registro == "REG-000001"
    assert ordenes.obtener("OP-0101").estado == EstadoOrden.EN_PROCESO


def test_no_se_salta_una_estacion(liberada, paso):
    paso("OP-0101", 1, "EST-01")
    with pytest.raises(SecuenciaInvalidaError) as error:
        paso("OP-0101", 1, "EST-03")
    assert (error.value.esperada, error.value.solicitada) == (
        "EST-02", "EST-03"
    )


def test_sin_inspeccion_aprobada_no_avanza(liberada, paso):
    for clave in ("EST-01", "EST-02", "EST-03"):
        paso("OP-0101", 1, clave)
    with pytest.raises(UnidadNoConformeError):
        paso("OP-0101", 1, "EST-04")


def test_rechazo_se_reprocesa_en_la_misma_estacion(ordenes, liberada, paso):
    """RN-P3-03."""
    for clave in ("EST-01", "EST-02", "EST-03"):
        paso("OP-0101", 1, clave)
    ordenes.registrar_inspeccion("OP-0101", 1, "EST-03", "rechazado",
                                 "soldadura porosa")
    with pytest.raises(SecuenciaInvalidaError):
        paso("OP-0101", 1, "EST-04")
    paso("OP-0101", 1, "EST-03")
    ordenes.registrar_inspeccion("OP-0101", 1, "EST-03", "aprobado")
    paso("OP-0101", 1, "EST-04")
    avance = ordenes.avance("OP-0101")
    assert (avance["aprobadas"], avance["rechazadas"]) == (1, 1)


def test_unidades_independientes(liberada, paso):
    paso("OP-0101", 1, "EST-01")
    paso("OP-0101", 2, "EST-01")
    paso("OP-0101", 1, "EST-02")


# --- Validaciones del paso y de la inspección -------------------------------
def test_fin_anterior_al_inicio(ordenes, liberada, reloj):
    """RN-P3-11."""
    inicio = reloj()
    with pytest.raises(ValidacionError):
        ordenes.registrar_paso("OP-0101", 1, "EST-01", inicio,
                               inicio - timedelta(minutes=1))


@pytest.mark.parametrize("unidad", [0, 21, 1.0])
def test_unidad_fuera_de_rango(liberada, paso, unidad):
    with pytest.raises(ValidacionError):
        paso("OP-0101", unidad, "EST-01")


def test_inspecciones_invalidas(ordenes, liberada, paso):
    paso("OP-0101", 1, "EST-01")
    with pytest.raises(ValidacionError, match="no lleva inspección"):
        ordenes.registrar_inspeccion("OP-0101", 1, "EST-01", "aprobado")
    paso("OP-0101", 1, "EST-02")
    paso("OP-0101", 1, "EST-03")
    with pytest.raises(ValidacionError, match="observaciones"):
        ordenes.registrar_inspeccion("OP-0101", 1, "EST-03", "rechazado")
    with pytest.raises(ValidacionError, match="resultado"):
        ordenes.registrar_inspeccion("OP-0101", 1, "EST-03", "regular")
    with pytest.raises(ValidacionError, match="por inspeccionar"):
        ordenes.registrar_inspeccion("OP-0101", 1, "EST-04", "aprobado")
    ordenes.registrar_inspeccion("OP-0101", 1, "EST-03", "aprobado")
    with pytest.raises(ValidacionError, match="por inspeccionar"):
        ordenes.registrar_inspeccion("OP-0101", 1, "EST-03", "aprobado")


# --- Terminación y cancelación ----------------------------------------------
def test_terminar_exige_todas_las_unidades(ordenes, fabricar, paso):
    """RN-P3-06: aprobadas en EST-06 = cantidad."""
    orden = ordenes.crear("GAB-400", 2)
    ordenes.liberar(orden.id_orden)
    fabricar(orden.id_orden, 1)
    with pytest.raises(TransicionInvalidaError, match="1 de 2"):
        ordenes.terminar(orden.id_orden)
    with pytest.raises(SecuenciaInvalidaError):
        paso(orden.id_orden, 1, "EST-06")  # la unidad 1 ya terminó
    fabricar(orden.id_orden, 2)
    terminada = ordenes.terminar(orden.id_orden)
    assert (terminada.estado, terminada.cantidad_terminada) == (
        EstadoOrden.TERMINADA, 2
    )
    assert ordenes.avance(orden.id_orden)["por_estacion"] == {
        f"EST-0{n}": 2 for n in range(1, 7)
    }


def test_no_se_termina_sin_haber_empezado(ordenes, liberada):
    with pytest.raises(TransicionInvalidaError, match="inspeccionado"):
        ordenes.terminar("OP-0101")


def test_cancelar_liberada_reintegra_el_material(inventario, ordenes,
                                                 liberada):
    antes = 450
    assert inventario.obtener("MP-LAM-20").existencia == antes - 120
    assert ordenes.cancelar("OP-0101").estado == EstadoOrden.CANCELADA
    assert inventario.obtener("MP-LAM-20").existencia == antes


def test_cancelar_planeada_no_mueve_inventario(inventario, ordenes, op_0101):
    ordenes.cancelar("OP-0101")
    assert inventario.movimientos() == []


def test_en_proceso_no_se_cancela(ordenes, liberada, paso):
    paso("OP-0101", 1, "EST-01")
    with pytest.raises(TransicionInvalidaError, match="transformó"):
        ordenes.cancelar("OP-0101")
