"""Máquina de estados del pedido: única fuente de transiciones permitidas."""
from __future__ import annotations

from enum import Enum

from .excepciones import TransicionInvalidaError, ValidacionError


class EstadoPedido(str, Enum):
    """Estados del pedido; el valor es el texto que se guarda en CSV."""

    PENDIENTE = "pendiente"
    EN_TRANSITO = "en_transito"
    ENTREGADO = "entregado"
    CANCELADO = "cancelado"

    @classmethod
    def normalizar(cls, valor: EstadoPedido | str) -> EstadoPedido:
        """Convierte texto libre en estado (' En Transito' -> EN_TRANSITO).

        Raises:
            ValidacionError: Si el texto no corresponde a ningún estado.
        """
        if isinstance(valor, cls):
            return valor
        texto = "_".join(str(valor).strip().lower().replace("-", " ").split())
        try:
            return cls(texto)
        except ValueError:
            validos = ", ".join(estado.value for estado in cls)
            raise ValidacionError(
                f"estado inválido: '{valor}'; use {validos}."
            ) from None


ESTADO_INICIAL = EstadoPedido.PENDIENTE
ESTADOS_FINALES = frozenset({EstadoPedido.ENTREGADO, EstadoPedido.CANCELADO})
# Estados que exigen ruta asignada (salida a reparto ya autorizada).
REQUIEREN_RUTA = frozenset({EstadoPedido.EN_TRANSITO, EstadoPedido.ENTREGADO})

# Tabla 1: estado actual -> estados a los que puede pasar.
TRANSICIONES: dict[EstadoPedido, frozenset[EstadoPedido]] = {
    EstadoPedido.PENDIENTE: frozenset(
        {EstadoPedido.EN_TRANSITO, EstadoPedido.CANCELADO}
    ),
    EstadoPedido.EN_TRANSITO: frozenset({EstadoPedido.ENTREGADO}),
    EstadoPedido.ENTREGADO: frozenset(),
    EstadoPedido.CANCELADO: frozenset(),
}

# Justificación de las prohibiciones desde estados no finales.
MOTIVOS_PROHIBICION: dict[tuple[EstadoPedido, EstadoPedido], str] = {
    (EstadoPedido.PENDIENTE, EstadoPedido.ENTREGADO):
        "debe existir salida a reparto y ruta asignada",
    (EstadoPedido.EN_TRANSITO, EstadoPedido.CANCELADO):
        "afecta el seguimiento de la mercancía en reparto",
    (EstadoPedido.EN_TRANSITO, EstadoPedido.PENDIENTE):
        "un pedido en reparto no regresa a pendiente",
}


def validar_transicion(actual: EstadoPedido, nuevo: EstadoPedido) -> None:
    """Verifica que ``actual -> nuevo`` exista en ``TRANSICIONES``.

    Raises:
        TransicionInvalidaError: Con la justificación de la prohibición.
    """
    if nuevo in TRANSICIONES[actual]:
        return
    if actual in ESTADOS_FINALES:
        motivo = "es un estado final; no puede reabrirse ni reactivarse"
    elif actual is nuevo:
        motivo = "el pedido ya se encuentra en ese estado"
    else:
        motivo = MOTIVOS_PROHIBICION.get(
            (actual, nuevo), "transición no autorizada"
        )
    raise TransicionInvalidaError(actual.value, nuevo.value, motivo)
