
"""
Pruebas de aceptación CT-01 a CT-12.
Acta del Encargado de Pruebas — Rutas del Bajío.

Cada prueba se documentará y ejecutará
independientemente.
"""
from datetime import datetime
from rutas_bajio.gestores import GestorPedidos

import pytest

from rutas_bajio.gestores import GestorClientes


# CT-01: Alta de cliente registrada en auditoría.
def test_ct01_alta_cliente_registra_auditoria():
    gestor = GestorClientes()

    gestor.crear(
        clave_cliente="CLI-CT01",
        nombre="Cliente Prueba CT01",
        ciudad="León",
        telefono="4771234567",
    )

    cliente = gestor.obtener("CLI-CT01")
    auditoria = gestor.auditoria

    assert cliente.clave_cliente == "CLI-CT01"
    assert cliente.nombre == "Cliente Prueba CT01"
    assert cliente.ciudad == "León"
    assert cliente.telefono == "4771234567"
    assert cliente.activo is True

    assert any(
        registro.accion == "ALTA_CLIENTE"
        for registro in auditoria
    )


# CT-02: Modificación de cliente registrada en auditoría.
def test_ct02_modificacion_cliente_registra_auditoria():
    gestor = GestorClientes()

    gestor.crear(
        clave_cliente="CLI-CT02",
        nombre="Cliente Prueba CT02",
        ciudad="León",
        telefono="4771234567",
    )

    gestor.actualizar(
        "CLI-CT02",
        telefono="4777654321",
    )

    cliente = gestor.obtener("CLI-CT02")
    auditoria = gestor.auditoria

    assert cliente.telefono == "4777654321"

    assert any(
        registro.accion == "MODIFICACION_CLIENTE"
        for registro in auditoria
    )


# CT-03: Baja de cliente registrada en auditoría.
def test_ct03_baja_cliente_registra_auditoria():
    gestor = GestorClientes()

    gestor.crear(
        clave_cliente="CLI-CT03",
        nombre="Cliente Prueba CT03",
        ciudad="León",
        telefono="4771234577",
    )

    cliente = gestor.obtener("CLI-CT03")
    assert cliente.activo is True

    gestor.eliminar("CLI-CT03")

    cliente = gestor.obtener("CLI-CT03")
    auditoria = gestor.auditoria

    assert cliente.activo is False

    assert any(
        registro.accion == "BAJA_CLIENTE"
        for registro in auditoria
    )


# CT-04: Cambio de estado registrado en auditoría.
def test_ct04_cambio_estado_pedido_auditoria():
    from pathlib import Path
    from datetime import date
    from rutas_bajio import SistemaRutasBajio

    sistema = SistemaRutasBajio(
        directorio=Path("datos_prueba_ct04")
    )

    # 1. Crear el cliente necesario.
    sistema.clientes.crear(
        clave_cliente="CLI-CT04",
        nombre="Cliente Prueba CT04",
        ciudad="León",
        telefono="4771234567",
    )
    # Crear una ruta vigente para el pedido.
    sistema.rutas.crear(
        clave_ruta="LEO-MTY-CT04",
        origen="León",
        destino="Monterrey",
        distancia_km=450,
        tiempo_estimado="6 horas",
        transportista="Transportista CT04",
        vigente=True,
    )

    # 2. Crear el pedido con los campos correctos.
    sistema.pedidos.crear(
        {
            "folio": "PED-CT04",
            "clave_cliente": "CLI-CT04",
            "producto": "Tornillos",
            "cantidad": 10,
            "origen": "León",
            "destino": "Monterrey",
            "fecha": date.today(),
            "estado": "pendiente",
            "clave_ruta": "LEO-MTY-CT04",
        },
        fecha_registro=date.today(),
    )

    # 3. Comprobar el estado inicial.
    pedido = sistema.pedidos.obtener("PED-CT04")
    assert pedido.estado == "pendiente"

    # 4. Despachar el pedido.
    sistema.pedidos.despachar("PED-CT04")

    pedido = sistema.pedidos.obtener("PED-CT04")
    assert pedido.estado == "en_transito"

    # 5. Entregar el pedido.
    sistema.pedidos.entregar("PED-CT04")

    pedido = sistema.pedidos.obtener("PED-CT04")
    assert pedido.estado == "entregado"

    # 6. Verificar la auditoría.
    auditoria = sistema.pedidos.auditoria

    cambios_estado = [
        registro
        for registro in auditoria
        if registro.accion == "CAMBIO_ESTADO_PEDIDO"
    ]

    # 6. Verificar la auditoría de los cambios de estado.
    auditoria = sistema.pedidos.auditoria

    cambios_estado = [
        registro
        for registro in auditoria
        if registro.accion == "cambio_estado"
    ]

    assert len(cambios_estado) == 2

    assert cambios_estado[0].detalle == "salida a reparto autorizada"
    assert cambios_estado[1].detalle == "recepción confirmada"
# CT-05: Rechazo de clientes duplicados}.
def test_ct05_rechaza_clientes_duplicados():
    import pytest
    from rutas_bajio.gestores import GestorClientes
    from rutas_bajio.excepciones import RegistroDuplicadoError

    gestor = GestorClientes()

    # 1. Crear el cliente original.
    gestor.crear(
        clave_cliente="CLI-CT05",
        nombre="Cliente Original CT05",
        ciudad="León",
        telefono="4771234567",
    )

    # 2. Intentar crear otro cliente con la misma clave.
    with pytest.raises(RegistroDuplicadoError):
        gestor.crear(
            clave_cliente="CLI-CT05",
            nombre="Cliente Duplicado CT05",
            ciudad="Oaxaca",
            telefono="9511234567",
        )

    # 3. Verificar que el cliente original se conserve.
    cliente = gestor.obtener("CLI-CT05")

    assert cliente.nombre == "Cliente Original CT05"
    assert cliente.ciudad == "León"


# CT-06: Rechazo de cantidades negativas.
def test_ct06_rechaza_cantidad_negativa(tmp_path):
    from datetime import date
    from rutas_bajio import SistemaRutasBajio
    from rutas_bajio.excepciones import (
        ValidacionError,
        RegistroNoEncontradoError,
    )
    from rutas_bajio.validaciones import MOTIVOS

    sistema = SistemaRutasBajio(directorio=tmp_path)

    sistema.clientes.crear(
        clave_cliente="CLI-CT06",
        nombre="Cliente Prueba CT06",
        ciudad="León",
        telefono="4771234567",
    )

    with pytest.raises(ValidacionError) as error:
        sistema.pedidos.crear(
            {
                "folio": "PED-CT06",
                "clave_cliente": "CLI-CT06",
                "producto": "Tornillos",
                "cantidad": -5,
                "origen": "León",
                "destino": "Monterrey",
                "fecha": date.today(),
                "estado": "pendiente",
                "clave_ruta": "",
            },
            fecha_registro=date.today(),
        )

    assert MOTIVOS["cantidad"] in error.value.motivos

    with pytest.raises(RegistroNoEncontradoError):
        sistema.pedidos.obtener("PED-CT06")


# CT-07: Rechazo de pedidos con clientes inexistentes.
def test_ct07_rechaza_cliente_inexistente(tmp_path):
    from datetime import date
    from rutas_bajio import SistemaRutasBajio
    from rutas_bajio.excepciones import ValidacionError
    from rutas_bajio.validaciones import MOTIVOS

    sistema = SistemaRutasBajio(directorio=tmp_path)

    with pytest.raises(ValidacionError) as error:
        sistema.pedidos.crear(
            {
                "folio": "PED-CT07",
                "clave_cliente": "CLI-999",
                "producto": "Tornillos",
                "cantidad": 10,
                "origen": "León",
                "destino": "Monterrey",
                "fecha": date.today(),
                "estado": "pendiente",
                "clave_ruta": "",
            },
            fecha_registro=date.today(),
        )

    assert MOTIVOS["clave_cliente"] in error.value.motivos
    assert sistema.pedidos.listar() == []


# CT-08: Persistencia de auditoría.
def test_ct08_persistencia_auditoria(tmp_path):
    from rutas_bajio import SistemaRutasBajio

    sistema = SistemaRutasBajio(directorio=tmp_path)

    sistema.clientes.crear(
        clave_cliente="CLI-CT08",
        nombre="Cliente Prueba CT08",
        ciudad="León",
        telefono="4771234567",
    )

    sistema.guardar()

    recuperado = SistemaRutasBajio(directorio=tmp_path)
    recuperado.cargar()

    auditoria = recuperado.clientes.auditoria

    assert any(
        registro.accion == "ALTA_CLIENTE"
        for registro in auditoria
    )


# CT-09: Persistencia de modificaciones en auditoría.
def test_ct09_persistencia_modificacion_auditoria(tmp_path):
    from rutas_bajio import SistemaRutasBajio

    sistema = SistemaRutasBajio(directorio=tmp_path)

    sistema.clientes.crear(
        clave_cliente="CLI-CT09",
        nombre="Cliente Prueba CT09",
        ciudad="León",
        telefono="4771234567",
    )

    sistema.clientes.actualizar(
        "CLI-CT09",
        telefono="4777654321",
    )

    sistema.guardar()

    recuperado = SistemaRutasBajio(directorio=tmp_path)
    recuperado.cargar()

    cliente = recuperado.clientes.obtener("CLI-CT09")
    auditoria = recuperado.clientes.auditoria

    assert cliente.telefono == "4777654321"

    assert any(
        registro.accion == "MODIFICACION_CLIENTE"
        for registro in auditoria
    )


# CT-10: Relación entre pedido y cliente.
def test_ct10_relacion_pedido_cliente(tmp_path):
    from datetime import date
    from rutas_bajio import SistemaRutasBajio

    sistema = SistemaRutasBajio(directorio=tmp_path)

    sistema.clientes.crear(
        clave_cliente="CLI-CT10",
        nombre="Cliente Prueba CT10",
        ciudad="León",
        telefono="4771234567",
    )

    sistema.pedidos.crear(
        {
            "folio": "PED-CT10",
            "clave_cliente": "CLI-CT10",
            "producto": "Tornillos",
            "cantidad": 10,
            "origen": "León",
            "destino": "Monterrey",
            "fecha": date.today(),
            "estado": "pendiente",
            "clave_ruta": "",
        },
        fecha_registro=date.today(),
    )

    pedido = sistema.pedidos.obtener("PED-CT10")

    assert pedido is not None
    assert pedido.cliente.clave_cliente == "CLI-CT10"


# CT-11: Pedido pendiente sin ruta asignada.
def test_ct11_pedido_pendiente_sin_ruta(tmp_path):
    from datetime import date
    from rutas_bajio import SistemaRutasBajio

    sistema = SistemaRutasBajio(directorio=tmp_path)

    sistema.clientes.crear(
        clave_cliente="CLI-CT11",
        nombre="Cliente Prueba CT11",
        ciudad="León",
        telefono="4771234567",
    )

    sistema.pedidos.crear(
        {
            "folio": "PED-CT11",
            "clave_cliente": "CLI-CT11",
            "producto": "Tornillos",
            "cantidad": 10,
            "origen": "León",
            "destino": "Monterrey",
            "fecha": date.today(),
            "estado": "pendiente",
            "clave_ruta": "",
        },
        fecha_registro=date.today(),
    )

    pedido = sistema.pedidos.obtener("PED-CT11")

    assert pedido.estado == "pendiente"
    assert pedido.ruta is None


# CT-12: Rechazo de cantidad cero.
def test_ct12_rechaza_cantidad_cero(tmp_path):
    from datetime import date
    from rutas_bajio import SistemaRutasBajio
    from rutas_bajio.excepciones import (
        ValidacionError,
        RegistroNoEncontradoError,
    )
    from rutas_bajio.validaciones import MOTIVOS

    sistema = SistemaRutasBajio(directorio=tmp_path)

    sistema.clientes.crear(
        clave_cliente="CLI-CT12",
        nombre="Cliente Prueba CT12",
        ciudad="León",
        telefono="4771234567",
    )

    with pytest.raises(ValidacionError) as error:
        sistema.pedidos.crear(
            {
                "folio": "PED-CT12",
                "clave_cliente": "CLI-CT12",
                "producto": "Tornillos",
                "cantidad": 0,
                "origen": "León",
                "destino": "Monterrey",
                "fecha": date.today(),
                "estado": "pendiente",
                "clave_ruta": "",
            },
            fecha_registro=date.today(),
        )

    assert MOTIVOS["cantidad"] in error.value.motivos

    with pytest.raises(RegistroNoEncontradoError):
        sistema.pedidos.obtener("PED-CT12")
