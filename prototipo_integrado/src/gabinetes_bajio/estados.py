"""Máquinas de estado del pedido y de la orden (Capítulo 2, sección 2.6).

La regla es un dato: cada tabla dice a qué estados se puede pasar desde
cada estado. Lo que no está en la tabla está prohibido.
"""
from __future__ import annotations

from collections.abc import Mapping
from enum import Enum
from typing import TypeVar

from .excepciones import TransicionInvalidaError


class EstadoPedido(str, Enum):
    """Estados del pedido (P2, versión ampliada)."""

    PENDIENTE = "pendiente"
    EN_PRODUCCION = "en_produccion"
    LISTO_PARA_ENVIO = "listo_para_envio"
    EN_TRANSITO = "en_transito"
    ENTREGADO = "entregado"
    CANCELADO = "cancelado"


class EstadoOrden(str, Enum):
    """Estados de la orden de producción (P3)."""

    PLANEADA = "planeada"
    LIBERADA = "liberada"
    EN_PROCESO = "en_proceso"
    TERMINADA = "terminada"
    CANCELADA = "cancelada"


_P = EstadoPedido
_O = EstadoOrden

TRANSICIONES_PEDIDO: dict[EstadoPedido, frozenset[EstadoPedido]] = {
    _P.PENDIENTE: frozenset(
        {_P.EN_PRODUCCION, _P.LISTO_PARA_ENVIO, _P.CANCELADO}
    ),
    _P.EN_PRODUCCION: frozenset(
        {_P.LISTO_PARA_ENVIO, _P.PENDIENTE, _P.CANCELADO}
    ),
    _P.LISTO_PARA_ENVIO: frozenset({_P.EN_TRANSITO, _P.CANCELADO}),
    _P.EN_TRANSITO: frozenset({_P.ENTREGADO}),
    _P.ENTREGADO: frozenset(),
    _P.CANCELADO: frozenset(),
}

TRANSICIONES_ORDEN: dict[EstadoOrden, frozenset[EstadoOrden]] = {
    _O.PLANEADA: frozenset({_O.LIBERADA, _O.CANCELADA}),
    _O.LIBERADA: frozenset({_O.EN_PROCESO, _O.CANCELADA}),
    _O.EN_PROCESO: frozenset({_O.TERMINADA}),
    _O.TERMINADA: frozenset(),
    _O.CANCELADA: frozenset(),
}

# Justificación de las prohibiciones (Tablas 41 y 43 del Capítulo 2).
PROHIBICIONES_PEDIDO: dict[tuple[EstadoPedido, EstadoPedido], str] = {
    (_P.PENDIENTE, _P.EN_TRANSITO):
        "no existe producto terminado ni liberado por calidad",
    (_P.PENDIENTE, _P.ENTREGADO): "faltan la fabricación y el transporte",
    (_P.EN_PRODUCCION, _P.ENTREGADO): "faltan la fabricación y el transporte",
    (_P.EN_PRODUCCION, _P.EN_TRANSITO):
        "la producción está incompleta o sin aprobación de calidad",
    (_P.EN_TRANSITO, _P.CANCELADO):
        "afecta el seguimiento de la mercancía en reparto",
    (_P.LISTO_PARA_ENVIO, _P.PENDIENTE):
        "el pedido no regresa a una etapa anterior a la fabricación "
        "terminada",
    (_P.EN_TRANSITO, _P.PENDIENTE):
        "el pedido no regresa a una etapa anterior a la fabricación "
        "terminada",
}

PROHIBICIONES_ORDEN: dict[tuple[EstadoOrden, EstadoOrden], str] = {
    (_O.PLANEADA, _O.EN_PROCESO):
        "no se puede fabricar sin materiales validados y descontados",
    (_O.PLANEADA, _O.TERMINADA):
        "no se han fabricado ni inspeccionado las unidades",
    (_O.LIBERADA, _O.TERMINADA):
        "no se han fabricado ni inspeccionado las unidades",
    (_O.EN_PROCESO, _O.CANCELADA):
        "el material ya se transformó; la orden debe terminarse",
}

E = TypeVar("E", EstadoPedido, EstadoOrden)


def validar_transicion(
    actual: E,
    nuevo: E,
    tabla: Mapping[E, frozenset[E]],
    prohibiciones: Mapping[tuple[E, E], str],
) -> None:
    """Verifica que ``actual -> nuevo`` exista en ``tabla``.

    Raises:
        TransicionInvalidaError: Con la justificación de la prohibición.
    """
    if nuevo in tabla[actual]:
        return
    if not tabla[actual]:
        motivo = "es un estado final; se preserva el historial"
    else:
        motivo = prohibiciones.get(
            (actual, nuevo), "la transición no está en la tabla"
        )
    raise TransicionInvalidaError(actual.value, nuevo.value, motivo)
