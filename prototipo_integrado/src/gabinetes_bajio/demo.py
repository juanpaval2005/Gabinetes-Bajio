"""Demostración del flujo completo con el caso PED-0101.

Recorre el pedido desde que llega hasta que se entrega: capacidad,
orden de producción, descuento de material con su alerta, las 20
unidades por las seis estaciones (con un rechazo y su reproceso),
cierre de la orden y envío. Se ejecuta con ``python -m gabinetes_bajio``.
"""
from __future__ import annotations

from collections.abc import Callable
from datetime import datetime, timedelta

from .excepciones import GabinetesBajioError
from .sistema import SistemaGabinetesBajio

INICIO = datetime(2026, 10, 20, 8, 0)
FOLIO, ID_ORDEN, RUTA = "PED-0101", "OP-0101", "CEL-GTO"
RECHAZOS = {(7, "EST-04"): "escurrimiento en la pintura"}

Escribir = Callable[[str], None]


def ejecutar_demo(escribir: Escribir = print) -> SistemaGabinetesBajio:
    """Corre el caso completo y devuelve el sistema en su estado final."""
    sistema = SistemaGabinetesBajio(reloj=lambda: INICIO)
    estaciones = sistema.estaciones
    pedido = sistema.pedidos.obtener(FOLIO)

    _titulo(escribir, "1. Pedido y capacidad de la línea")
    escribir(f"{pedido.folio}: {pedido.cantidad} × {pedido.clave_producto}"
             f" para {pedido.clave_cliente} ({pedido.origen} → "
             f"{pedido.destino}), estado {pedido.estado.value}")
    cuello = estaciones.cuello_botella_estandar()
    escribir(f"Cuello de botella: {cuello.clave} {cuello.actividad} "
             f"({estaciones.tiempo_ciclo():g} min); capacidad "
             f"{estaciones.capacidad_teorica():g} unidades/h")
    trabajo, transcurrido = estaciones.tiempo_estimado(pedido.cantidad)
    escribir(f"Tiempo estimado: {trabajo:g} min de trabajo y "
             f"{transcurrido:g} min transcurridos")

    _titulo(escribir, "2. Una transición prohibida")
    try:
        sistema.despachar(FOLIO, RUTA)
    except GabinetesBajioError as error:
        escribir(f"Rechazado ({type(error).__name__}): {error}")

    _titulo(escribir, "3. Orden de producción y liberación")
    sistema.generar_orden_para_pedido(FOLIO, id_orden=ID_ORDEN)
    resultado = sistema.liberar_orden(ID_ORDEN)
    for mov in sistema.inventario.movimientos():
        escribir(f"Salida {mov.clave_material}: {mov.cantidad:g} → "
                 f"quedan {mov.existencia_resultante:g}")
    for material in resultado.alertas:
        escribir(f"Alerta: {material.clave} quedó en "
                 f"{material.existencia:g} {material.unidad}, bajo su "
                 f"mínimo de {material.stock_minimo:g}")
    escribir(f"{ID_ORDEN} {resultado.orden.estado.value}; {FOLIO} "
             f"{_estado(resultado.pedido)}")

    _titulo(escribir, "4. Producción por estaciones")
    fin = _producir(sistema, ID_ORDEN, escribir)
    minutos = (fin - INICIO).total_seconds() / 60
    avance = sistema.ordenes.avance(ID_ORDEN)
    escribir(f"Inspecciones: {avance['aprobadas']} aprobadas y "
             f"{avance['rechazadas']} rechazada(s)")
    escribir(f"Unidades terminadas: {avance['terminadas']} de "
             f"{avance['cantidad']}; la última salió a los {minutos:g} "
             f"min (estimado {transcurrido:g})")
    if minutos == transcurrido:
        escribir("El reproceso no retrasó la entrega: EST-04 no es el "
                 "cuello de botella y recupera el tiempo en las "
                 "siguientes unidades")

    _titulo(escribir, "5. Cierre de la orden y envío")
    resultado = sistema.terminar_orden(ID_ORDEN)
    escribir(f"{ID_ORDEN} {resultado.orden.estado.value}; {FOLIO} "
             f"{_estado(resultado.pedido)}")
    pedido = sistema.despachar(FOLIO, RUTA)
    escribir(f"{FOLIO} {pedido.estado.value} por la ruta {RUTA}")
    pedido = sistema.pedidos.entregar(FOLIO)
    escribir(f"{FOLIO} {pedido.estado.value}")
    return sistema


def _producir(
    sistema: SistemaGabinetesBajio, id_orden: str, escribir: Escribir
) -> datetime:
    """Simula la línea en serie y registra cada paso e inspección.

    Una unidad entra a una estación cuando terminó la anterior y la
    estación quedó libre. Devuelve la hora en que sale la última unidad.
    """
    linea = sistema.estaciones.listar()
    libre = {e.clave: INICIO for e in linea}
    pendientes = dict(RECHAZOS)
    cantidad = sistema.ordenes.obtener(id_orden).cantidad
    listo = INICIO
    for unidad in range(1, cantidad + 1):
        listo = INICIO
        for estacion in linea:
            aprobada = False
            while not aprobada:
                inicio = max(listo, libre[estacion.clave])
                listo = inicio + timedelta(
                    minutes=estacion.tiempo_estandar_min
                )
                sistema.ordenes.registrar_paso(id_orden, unidad,
                                               estacion.clave, inicio, listo)
                libre[estacion.clave] = listo
                aprobada = True
                if not estacion.requiere_inspeccion:
                    continue
                motivo = pendientes.pop((unidad, estacion.clave), "")
                sistema.ordenes.registrar_inspeccion(
                    id_orden, unidad, estacion.clave,
                    "rechazado" if motivo else "aprobado", motivo,
                )
                if motivo:
                    escribir(f"Unidad {unidad} rechazada en "
                             f"{estacion.clave} ({motivo}); se reprocesa")
                    aprobada = False
    return listo


def _titulo(escribir: Escribir, texto: str) -> None:
    escribir("")
    escribir(texto)
    escribir("-" * len(texto))


def _estado(pedido: object) -> str:
    return getattr(getattr(pedido, "estado", None), "value", "sin pedido")
