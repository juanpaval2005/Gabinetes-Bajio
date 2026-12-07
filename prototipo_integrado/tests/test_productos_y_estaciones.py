"""P3 — lista de materiales (RN-P3-09) y capacidad de la línea (RN-P3-10)."""
from __future__ import annotations

from dataclasses import replace

import pytest

from gabinetes_bajio import RegistroNoEncontradoError, ValidacionError
from gabinetes_bajio.modelos import Estacion, Producto


# --- Lista de materiales ----------------------------------------------------
def test_requerimientos_del_caso_ped_0101(productos, requerimientos_ped_0101):
    assert productos.requerimientos("gab-400", 20) == requerimientos_ped_0101


def test_requerimientos_con_decimales(productos):
    assert productos.requerimientos("GAB-400", 3)["MP-PIN-7035"] == 1.5


@pytest.mark.parametrize("cantidad", [0, -1, 2.5, True])
def test_requerimientos_con_cantidad_invalida(productos, cantidad):
    with pytest.raises(ValidacionError):
        productos.requerimientos("GAB-400", cantidad)


def test_producto_sin_lista_de_materiales_no_es_fabricable(repo, productos):
    """RN-P3-09."""
    repo.agregar(Producto("GAB-600", "Gabinete", 600, 400, 250, "Gris"))
    with pytest.raises(ValidacionError, match="lista de materiales"):
        productos.verificar_fabricable("GAB-600")


def test_producto_inactivo_no_es_fabricable(repo, productos):
    repo.guardar(replace(productos.obtener("GAB-400"), activo=False))
    with pytest.raises(ValidacionError, match="dado de baja"):
        productos.verificar_fabricable("GAB-400")


def test_producto_inexistente(productos):
    with pytest.raises(RegistroNoEncontradoError):
        productos.lista_materiales("GAB-999")


def test_agregar_y_actualizar_componente(productos):
    productos.agregar_componente("GAB-400", "MP-CAB-12", 4)
    productos.agregar_componente("GAB-400", "mp-cab-12", 3.5)
    cable = [c for c in productos.lista_materiales("GAB-400")
             if c.clave_material == "MP-CAB-12"]
    assert [c.cantidad_por_unidad for c in cable] == [3.5]


def test_componente_con_material_dado_de_baja(inventario, productos):
    """RN-P1-06: un material dado de baja no entra en listas nuevas."""
    inventario.crear_material("MP-BIS-1", "Bisagra", "pza", 0)
    inventario.eliminar("MP-BIS-1")
    with pytest.raises(ValidacionError, match="dado de baja"):
        productos.agregar_componente("GAB-400", "MP-BIS-1", 2)


def test_componente_invalido_acumula_motivos(productos):
    with pytest.raises(ValidacionError) as error:
        productos.agregar_componente("GAB-400", "MP-XXX", 0)
    assert len(error.value.motivos) == 2


# --- Secuencia --------------------------------------------------------------
def test_estaciones_en_orden_de_secuencia(estaciones):
    claves = [e.clave for e in estaciones.listar()]
    assert claves == [f"EST-0{n}" for n in range(1, 7)]
    assert estaciones.primera().clave == "EST-01"
    assert estaciones.siguiente("EST-01").clave == "EST-02"
    assert estaciones.siguiente("EST-06") is None


# --- Capacidad (Capítulo 1, 1.3.3) ------------------------------------------
def test_capacidad_de_la_linea(estaciones):
    assert estaciones.tiempo_flujo() == 50
    assert estaciones.tiempo_ciclo() == 12
    assert estaciones.cuello_botella_estandar().clave == "EST-03"
    assert estaciones.capacidad_teorica() == 5


def test_tiempo_estimado_de_ped_0101(estaciones):
    """20 unidades: 1,000 min de trabajo y 278 min transcurridos."""
    assert estaciones.tiempo_estimado(20) == (1000, 278)
    assert estaciones.tiempo_estimado(1) == (50, 50)
    with pytest.raises(ValidacionError):
        estaciones.tiempo_estimado(0)


def test_estacion_inactiva_sale_de_la_linea(repo, estaciones):
    repo.guardar(replace(estaciones.obtener("EST-05"), activa=False))
    assert estaciones.tiempo_flujo() == 41
    assert estaciones.siguiente("EST-04").clave == "EST-06"


def test_cuello_de_botella_cambia_con_los_tiempos(repo, estaciones):
    repo.guardar(replace(estaciones.obtener("EST-04"),
                         tiempo_estandar_min=15))
    assert estaciones.cuello_botella_estandar().clave == "EST-04"
    assert estaciones.capacidad_teorica() == 4


def test_linea_sin_estaciones(repo, estaciones):
    for estacion in repo.listar(Estacion):
        repo.guardar(replace(estacion, activa=False))
    with pytest.raises(ValidacionError):
        estaciones.tiempo_ciclo()
