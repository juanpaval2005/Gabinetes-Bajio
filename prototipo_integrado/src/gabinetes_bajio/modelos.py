"""Entidades del modelo integrado (Capítulo 2, secciones 2.2 y 2.3).

Todas son inmutables (``frozen``): solo los gestores crean versiones
nuevas con ``dataclasses.replace`` y las guardan en el repositorio. Las
relaciones entre entidades se guardan por clave, como en los CSV.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime

from .estados import EstadoOrden, EstadoPedido

UNIDADES = frozenset({"kg", "pza", "L", "m"})


# --- P1: Inventario ---------------------------------------------------------
@dataclass(frozen=True)
class MateriaPrima:
    """Material del inventario; ``activo=False`` equivale a baja lógica."""

    clave_material: str
    nombre: str
    unidad: str
    existencia: float
    stock_minimo: float
    activo: bool = True

    @property
    def clave(self) -> str:
        return self.clave_material

    @property
    def bajo_minimo(self) -> bool:
        """``True`` si la existencia está por debajo del stock mínimo."""
        return self.existencia < self.stock_minimo


@dataclass(frozen=True)
class Movimiento:
    """Cambio de existencia: entrada, salida, ajuste o devolucion.

    ``cantidad`` es positiva, salvo en los ajustes, donde lleva signo.
    """

    id_movimiento: str
    marca_tiempo: datetime
    clave_material: str
    tipo: str
    cantidad: float
    existencia_resultante: float
    id_orden: str = ""
    detalle: str = ""

    @property
    def clave(self) -> str:
        return self.id_movimiento


# --- P2: Pedidos y logística ------------------------------------------------
@dataclass(frozen=True)
class Cliente:
    """Cliente del catálogo; ``activo=False`` equivale a baja lógica."""

    clave_cliente: str
    nombre: str
    ciudad: str
    telefono: str
    activo: bool = True

    @property
    def clave(self) -> str:
        return self.clave_cliente


@dataclass(frozen=True)
class Ruta:
    """Ruta de reparto; solo las vigentes se asignan a pedidos."""

    clave_ruta: str
    origen: str
    destino: str
    distancia_km: float
    tiempo_estimado: str
    transportista: str
    vigente: bool = True

    @property
    def clave(self) -> str:
        return self.clave_ruta


@dataclass(frozen=True)
class Pedido:
    """Pedido de un producto; ``clave_ruta`` vacía mientras no se asigne."""

    folio: str
    clave_cliente: str
    clave_producto: str
    cantidad: int
    origen: str
    destino: str
    fecha: date
    estado: EstadoPedido = EstadoPedido.PENDIENTE
    clave_ruta: str = ""

    @property
    def clave(self) -> str:
        return self.folio


# --- P3: Producción y calidad -----------------------------------------------
@dataclass(frozen=True)
class Producto:
    """Producto fabricable; ``activo=False`` no admite pedidos ni órdenes."""

    clave_producto: str
    descripcion: str
    alto_mm: int
    ancho_mm: int
    fondo_mm: int
    acabado: str
    activo: bool = True

    @property
    def clave(self) -> str:
        return self.clave_producto


@dataclass(frozen=True)
class Componente:
    """Renglón de la lista de materiales de un producto."""

    clave_producto: str
    clave_material: str
    cantidad_por_unidad: float

    @property
    def clave(self) -> str:
        return f"{self.clave_producto}/{self.clave_material}"


@dataclass(frozen=True)
class Estacion:
    """Estación de la línea; ``secuencia`` define el orden EST-01 a 06."""

    clave_estacion: str
    actividad: str
    secuencia: int
    tiempo_estandar_min: float
    requiere_inspeccion: bool
    activa: bool = True

    @property
    def clave(self) -> str:
        return self.clave_estacion


@dataclass(frozen=True)
class OrdenProduccion:
    """Orden de fabricación; ``id_pedido`` vacío = producción para stock."""

    id_orden: str
    clave_producto: str
    cantidad: int
    fecha_creacion: date
    id_pedido: str = ""
    estado: EstadoOrden = EstadoOrden.PLANEADA
    cantidad_terminada: int = 0
    fecha_liberacion: date | None = None
    fecha_terminacion: date | None = None

    @property
    def clave(self) -> str:
        return self.id_orden


@dataclass(frozen=True)
class RegistroProduccion:
    """Operación de una unidad en una estación."""

    id_registro: str
    id_orden: str
    clave_estacion: str
    numero_unidad: int
    inicio: datetime
    fin: datetime | None = None

    @property
    def clave(self) -> str:
        return self.id_registro


@dataclass(frozen=True)
class Inspeccion:
    """Resultado de calidad de una unidad: aprobado o rechazado."""

    id_inspeccion: str
    id_orden: str
    clave_estacion: str
    numero_unidad: int
    resultado: str
    observaciones: str
    marca_tiempo: datetime

    @property
    def clave(self) -> str:
        return self.id_inspeccion
