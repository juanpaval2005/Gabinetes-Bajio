"""C-08: persistencia en CSV y reconstrucción de relaciones al recargar."""
from __future__ import annotations

import pytest

from rutas_bajio import (
    ArchivoInvalidoError,
    SistemaRutasBajio,
    TransicionInvalidaError,
)

ENCABEZADO_PEDIDOS = (
    "folio,clave_cliente,producto,cantidad,origen,destino,fecha,estado,"
    "clave_ruta\n"
)


def test_c08_pedidos_se_conservan_al_recargar(
    sistema, crear_pedido, tmp_path
):
    """C-08: al reabrir, pedidos, catálogos e historial son iguales."""
    crear_pedido()
    sistema.pedidos.despachar("PED-0001")
    sistema.guardar()

    recargado = SistemaRutasBajio.abrir(tmp_path)

    assert recargado.pedidos.obtener("PED-0001") == sistema.pedidos.obtener(
        "PED-0001"
    )
    assert recargado.clientes.listar() == sistema.clientes.listar()
    assert recargado.rutas.listar() == sistema.rutas.listar()
    assert recargado.pedidos.historial(
        "PED-0001"
    ) == sistema.pedidos.historial("PED-0001")



def test_auditoria_separa_clientes_y_pedidos(
    sistema, crear_pedido, tmp_path
):
    """auditoria.csv identifica cada evento por entidad y clave_registro."""
    crear_pedido()
    sistema.clientes.actualizar("CLI-001", telefono="477 999 0000")
    sistema.guardar()

    recargado = SistemaRutasBajio.abrir(tmp_path)

    assert recargado.clientes.auditoria == sistema.clientes.auditoria
    assert [
        (r.entidad, r.clave_registro, r.accion)
        for r in recargado.clientes.auditoria
    ] == [
        ("cliente", "CLI-001", "alta"),
        ("cliente", "CLI-002", "alta"),
        ("cliente", "CLI-001", "actualizacion"),
    ]
    assert {r.entidad for r in recargado.pedidos.historial("PED-0001")} == {
        "pedido"
    }


def test_auditoria_de_rutas_se_conserva(sistema, tmp_path):
    """Alta, actualización y baja de rutas quedan en auditoria.csv."""
    sistema.rutas.actualizar("AGS-SLP", vigente=True)
    sistema.rutas.eliminar("LEO-MTY")
    sistema.guardar()

    recargado = SistemaRutasBajio.abrir(tmp_path)

    assert recargado.rutas.auditoria == sistema.rutas.auditoria
    assert [
        (r.entidad, r.clave_registro, r.accion)
        for r in recargado.rutas.auditoria
    ] == [
        ("ruta", "LEO-MTY", "alta"),
        ("ruta", "AGS-SLP", "alta"),
        ("ruta", "AGS-SLP", "actualizacion"),
        ("ruta", "LEO-MTY", "baja"),
    ]

def test_csv_guarda_claves_y_recarga_objetos(sistema, crear_pedido, tmp_path):
    """pedidos.csv guarda claves; al recargar se enlazan los objetos."""
    crear_pedido()
    sistema.guardar()
    contenido = (tmp_path / "pedidos.csv").read_text("utf-8-sig")
    assert "CLI-001" in contenido and "Abarrotes" not in contenido

    recargado = SistemaRutasBajio.abrir(tmp_path)
    pedido = recargado.pedidos.obtener("PED-0001")
    assert pedido.cliente is recargado.clientes.obtener("CLI-001")
    assert pedido.ruta is recargado.rutas.obtener("LEO-MTY")


def test_cambio_en_catalogo_se_ve_en_el_pedido(sistema, crear_pedido):
    """Composición: editar el cliente actualiza lo que ve el pedido."""
    pedido = crear_pedido()
    sistema.clientes.actualizar("CLI-001", telefono="477 999 0000")
    assert pedido.cliente.telefono == "4779990000"


def test_pedido_con_cliente_inexistente_se_rechaza_al_recargar(tmp_path):
    """Capítulo 1, 1.3: sin cliente en el catálogo, el pedido se rechaza."""
    (tmp_path / "pedidos.csv").write_text(
        ENCABEZADO_PEDIDOS
        + "PED-0001,CLI-999,Tornillos,10,León,Monterrey,2026-11-20,"
        "pendiente,\n",
        "utf-8",
    )
    sistema = SistemaRutasBajio.abrir(tmp_path)
    assert sistema.pedidos.listar() == []
    assert [(r.numero_linea, r.folio) for r in sistema.rechazos_carga] == [
        (2, "PED-0001")
    ]


def test_reglas_siguen_vigentes_tras_recargar(sistema, crear_pedido, tmp_path):
    """Un pedido entregado y recargado sigue sin poder reabrirse."""
    crear_pedido()
    sistema.pedidos.despachar("PED-0001")
    sistema.pedidos.entregar("PED-0001")
    sistema.guardar()

    recargado = SistemaRutasBajio.abrir(tmp_path)
    with pytest.raises(TransicionInvalidaError):
        recargado.pedidos.cambiar_estado("PED-0001", "pendiente")


def test_csv_guardado_corrupto_se_reporta(tmp_path):
    """Un valor no convertible en pedidos.csv lanza ArchivoInvalidoError."""
    (tmp_path / "pedidos.csv").write_text(
        ENCABEZADO_PEDIDOS
        + "PED-0001,CLI-001,Tornillos,diez,León,Monterrey,2026-11-20,"
        "pendiente,LEO-MTY\n",
        "utf-8",
    )
    with pytest.raises(ArchivoInvalidoError, match="línea 2"):
        SistemaRutasBajio.abrir(tmp_path)
