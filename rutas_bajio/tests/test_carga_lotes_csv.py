"""C-07: carga por lote, rechazo por fila y problemas de archivo."""
from __future__ import annotations

import csv

import pytest

from rutas_bajio import ArchivoInvalidoError
from rutas_bajio.validaciones import MOTIVOS

FILA_OK = "PED-0001,CLI-001,Tornillos,10,León,Monterrey,2026-11-20,,LEO-MTY"


def test_c07_fila_invalida_no_detiene_el_lote(
    sistema, escribir_lote, fecha_registro
):
    """C-07: 2 filas válidas + 1 inválida -> 2 aceptadas, 1 en el reporte."""
    ruta = escribir_lote(
        FILA_OK,
        "PED#0002,CLI-001,Tuercas,0,León,Monterrey,2026-11-20,,LEO-MTY",
        "PED-0003,CLI-001,Pijas,5,León,Monterrey,2026-11-21,,LEO-MTY",
    )
    resultado = sistema.cargar_lote(ruta, fecha_registro=fecha_registro)

    assert resultado.aceptados == ["PED-0001", "PED-0003"]
    [rechazo] = resultado.rechazos
    assert (rechazo.numero_linea, rechazo.folio) == (3, "PED#0002")
    assert MOTIVOS["folio"] in rechazo.motivo_rechazo
    assert MOTIVOS["cantidad"] in rechazo.motivo_rechazo
    with sistema.ruta_reporte.open(encoding="utf-8-sig", newline="") as f:
        assert list(csv.DictReader(f)) == [
            {"numero_linea": "3", "folio": "PED#0002",
             "motivo_rechazo": rechazo.motivo_rechazo}
        ]


@pytest.mark.parametrize(
    ("cliente", "ruta", "motivo"),
    [
        ("CLI-999", "LEO-MTY", MOTIVOS["clave_cliente"]),
        ("CLI-002", "LEO-MTY", MOTIVOS["clave_cliente"]),
        ("CLI-001", "XXX-YYY", MOTIVOS["clave_ruta"]),
        ("CLI-001", "AGS-SLP", MOTIVOS["clave_ruta"]),
    ],
    ids=["cliente_inexistente", "cliente_inactivo", "ruta_inexistente",
         "ruta_no_vigente"],
)
def test_rechaza_llaves_foraneas_invalidas(
    sistema, escribir_lote, fecha_registro, cliente, ruta, motivo
):
    """FK: cliente inexistente/inactivo o ruta inexistente/no vigente."""
    archivo = escribir_lote(
        f"PED-0001,{cliente},Tornillos,10,León,Monterrey,2026-11-20,,{ruta}"
    )
    resultado = sistema.cargar_lote(archivo, fecha_registro=fecha_registro)
    assert resultado.aceptados == []
    assert resultado.rechazos[0].motivo_rechazo == motivo


def test_pedido_cargado_enlaza_objetos_del_catalogo(
    sistema, escribir_lote, fecha_registro
):
    """Composición: el pedido guarda los mismos objetos Cliente y Ruta."""
    sistema.cargar_lote(escribir_lote(FILA_OK), fecha_registro=fecha_registro)
    pedido = sistema.pedidos.obtener("PED-0001")
    assert pedido.cliente is sistema.clientes.obtener("CLI-001")
    assert pedido.ruta is sistema.rutas.obtener("LEO-MTY")


def test_columna_faltante_detiene_el_lote(
    sistema, escribir_lote, fecha_registro
):
    """Problema de archivo: sin 'clave_ruta' no se procesa ninguna fila."""
    ruta = escribir_lote(
        "PED-0001,CLI-001,Tornillos,10,León,Monterrey,2026-11-20",
        encabezado=(
            "folio,clave_cliente,producto,cantidad,origen,destino,fecha"
        ),
    )
    with pytest.raises(ArchivoInvalidoError, match="clave_ruta"):
        sistema.cargar_lote(ruta, fecha_registro=fecha_registro)
    assert sistema.pedidos.listar() == []
    assert not sistema.ruta_reporte.exists()


def test_folio_duplicado_en_archivo_detiene_el_lote(
    sistema, escribir_lote, fecha_registro
):
    """Problema de archivo: folio repetido (tras limpieza) en el mismo CSV."""
    ruta = escribir_lote(FILA_OK, FILA_OK.replace("PED-0001", " ped-0001 "))
    with pytest.raises(ArchivoInvalidoError, match="duplicado"):
        sistema.cargar_lote(ruta, fecha_registro=fecha_registro)
    assert sistema.pedidos.listar() == []
