"""Entidades del dominio (Capítulo 1, sección 1.2).

Composición: ``Pedido`` guarda los objetos ``Cliente`` y ``Ruta``; en CSV
sólo se guardan sus claves. ``Cliente`` y ``Ruta`` son mutables para que el
gestor los actualice en su lugar y todos los pedidos vean el dato vigente.
``Pedido`` es inmutable: su estado sólo cambia con :meth:`transicionar`.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import date

from .estados import ESTADOS_FINALES, EstadoPedido, validar_transicion

# Columnas de pedidos.csv: los objetos relacionados se guardan por clave.
COLUMNAS_PEDIDO = (
    "folio", "clave_cliente", "producto", "cantidad", "origen", "destino",
    "fecha", "estado", "clave_ruta",
)


@dataclass
class Cliente:
    """Cliente del catálogo; ``activo=False`` equivale a baja lógica."""

    clave_cliente: str
    nombre: str
    ciudad: str
    telefono: str
    activo: bool = True


@dataclass
class Ruta:
    """Ruta de reparto; sólo las vigentes pueden asignarse a pedidos."""

    clave_ruta: str
    origen: str
    destino: str
    distancia_km: float
    tiempo_estimado: str
    transportista: str
    vigente: bool = True


@dataclass(frozen=True)
class Pedido:
    """Pedido de envío; ``ruta`` es ``None`` mientras no se asigne."""

    folio: str
    cliente: Cliente
    producto: str
    cantidad: int
    origen: str
    destino: str
    fecha: date
    estado: EstadoPedido = EstadoPedido.PENDIENTE
    ruta: Ruta | None = None

    def __post_init__(self) -> None:
        # Asegura un EstadoPedido aunque llegue como texto.
        object.__setattr__(
            self, "estado", EstadoPedido.normalizar(self.estado)
        )

    @property
    def clave_cliente(self) -> str:
        """Clave del cliente relacionado (la que se guarda en CSV)."""
        return self.cliente.clave_cliente

    @property
    def clave_ruta(self) -> str:
        """Clave de la ruta asignada, o '' si no tiene."""
        return self.ruta.clave_ruta if self.ruta else ""

    @property
    def es_final(self) -> bool:
        """``True`` si el pedido ya no admite cambios de estado."""
        return self.estado in ESTADOS_FINALES

    def transicionar(self, nuevo: EstadoPedido) -> Pedido:
        """Devuelve una copia en el estado ``nuevo`` si la tabla lo permite.

        Raises:
            TransicionInvalidaError: Si la transición está prohibida.
        """
        validar_transicion(self.estado, nuevo)
        return replace(self, estado=nuevo)

    def a_registro(self) -> dict[str, object]:
        """Datos planos con claves en lugar de objetos (CSV y edición)."""
        return {
            "folio": self.folio, "clave_cliente": self.clave_cliente,
            "producto": self.producto, "cantidad": self.cantidad,
            "origen": self.origen, "destino": self.destino,
            "fecha": self.fecha, "estado": self.estado,
            "clave_ruta": self.clave_ruta,
        }


@dataclass(frozen=True)
class RegistroAuditoria:
    """Evento del historial de un cliente, una ruta o un pedido.

    Attributes:
        entidad: ``cliente``, ``ruta`` o ``pedido``.
        clave_registro: Clave del registro afectado (clave o folio).
        accion: ``alta``, ``actualizacion``, ``baja`` o ``cambio_estado``.
    """

    marca_tiempo: str
    entidad: str
    clave_registro: str
    accion: str
    estado_anterior: str
    estado_nuevo: str
    detalle: str = ""


@dataclass(frozen=True)
class Rechazo:
    """Fila rechazada; ``numero_linea`` cuenta el encabezado como línea 1."""

    numero_linea: int
    folio: str
    motivo_rechazo: str
