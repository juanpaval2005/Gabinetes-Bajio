"""C-05 y C-06: limpieza y normalización de datos de entrada."""
from __future__ import annotations

from datetime import date

import pytest

from rutas_bajio import EstadoPedido, ValidacionError
from rutas_bajio.validaciones import MOTIVOS

FILA_OK = "PED-0001,CLI-001,Tornillos,10,León,Monterrey,2026-11-20,,LEO-MTY"


def test_c05_limpia_espacios_en_texto(sistema, escribir_lote, fecha_registro):
    """C-05: espacios extremos/repetidos se eliminan; claves en mayúsculas."""
    ruta = escribir_lote(
        " ped-0001 , cli-001 ,  Tornillos   de acero ,10,  león ,"
        "monterrey ,2026-11-20,, leo-mty "
    )
    resultado = sistema.cargar_lote(ruta, fecha_registro=fecha_registro)
    pedido = sistema.pedidos.obtener("PED-0001")
    assert resultado.aceptados == ["PED-0001"]
    assert (pedido.producto, pedido.origen, pedido.destino) == (
        "Tornillos de acero", "León", "Monterrey"
    )
    assert (pedido.clave_cliente, pedido.clave_ruta) == ("CLI-001", "LEO-MTY")


def test_c06_estado_vacio_queda_pendiente(
    sistema, escribir_lote, fecha_registro
):
    """C-06: estado vacío -> pendiente."""
    sistema.cargar_lote(escribir_lote(FILA_OK), fecha_registro=fecha_registro)
    assert sistema.pedidos.obtener("PED-0001").estado is EstadoPedido.PENDIENTE


def test_convierte_cantidad_fecha_y_estado(
    sistema, escribir_lote, fecha_registro
):
    """'1,200' -> 1200; '20/11/2026' -> date; 'En Transito' -> en_transito."""
    ruta = escribir_lote(
        'PED-0001,CLI-001,Tornillos,"1,200",León,Monterrey,20/11/2026,'
        "En Transito,LEO-MTY"
    )
    sistema.cargar_lote(ruta, fecha_registro=fecha_registro)
    pedido = sistema.pedidos.obtener("PED-0001")
    assert (pedido.cantidad, pedido.fecha, pedido.estado) == (
        1200, date(2026, 11, 20), EstadoPedido.EN_TRANSITO
    )


@pytest.mark.parametrize(
    ("folio", "valido"),
    [("PED-0001", True), ("PED0001", True), ("PED#0001", False),
     ("PED--0001", False), ("-PED0001", False), ("PED 0001", False)],
)
def test_guion_es_el_unico_caracter_especial(
    sistema, crear_pedido, folio, valido
):
    """Decisión de diseño: '-' permitido sólo entre letras o dígitos."""
    if valido:
        assert crear_pedido(folio=folio).folio == folio
    else:
        with pytest.raises(ValidacionError, match="folio inválido"):
            crear_pedido(folio=folio)


def test_limpia_datos_de_catalogo(sistema):
    """Teléfono a 10 dígitos, distancia sin 'km' ni comas, ciudad en título."""
    cliente = sistema.clientes.crear(
        " cli-003 ", "Mueblería Norte", " san luis potosí ", "(444) 123-4567"
    )
    ruta = sistema.rutas.crear(
        "qro-gdl", "Querétaro", "Guadalajara", "1,350.456 km", "4 h",
        " Transportes Bajío "
    )
    assert (cliente.clave_cliente, cliente.ciudad, cliente.telefono) == (
        "CLI-003", "San Luis Potosí", "4441234567"
    )
    assert (ruta.clave_ruta, ruta.distancia_km, ruta.transportista) == (
        "QRO-GDL", 1350.46, "Transportes Bajío"
    )


def test_rechaza_datos_de_catalogo_invalidos(sistema):
    """Todos los motivos se acumulan en un solo ValidacionError."""
    with pytest.raises(ValidacionError) as error:
        sistema.rutas.crear("LEO-QRO", "León", "León", "0", "", "")
    motivos = error.value.motivos
    assert MOTIVOS["distancia_km"] in motivos
    assert MOTIVOS["mismo_lugar"] in motivos
    assert len(motivos) == 4  # distancia, tiempo, transportista, lugares
