"""Prototipo del sistema integrado de Gabinetes Bajío.

Módulos: inventario (P1), pedidos y logística (P2) y producción y
calidad (P3), con datos de prueba en memoria.
"""
from .datos_demo import crear_repositorio_demo
from .estados import EstadoOrden, EstadoPedido
from .excepciones import (
    GabinetesBajioError,
    IntegracionError,
    InventarioInsuficienteError,
    OperacionNoPermitidaError,
    RegistroDuplicadoError,
    RegistroNoEncontradoError,
    SecuenciaInvalidaError,
    TransicionInvalidaError,
    UnidadNoConformeError,
    ValidacionError,
)
from .estaciones import GestorEstaciones
from .inventario import GestorInventario
from .ordenes import GestorOrdenes
from .pedidos import GestorPedidos
from .productos import GestorProductos
from .repositorio import Repositorio, RepositorioMemoria
from .sistema import Resultado, SistemaGabinetesBajio

__all__ = [
    "EstadoOrden", "EstadoPedido", "GabinetesBajioError", "GestorEstaciones",
    "GestorInventario", "GestorOrdenes", "GestorPedidos", "GestorProductos",
    "IntegracionError", "InventarioInsuficienteError",
    "OperacionNoPermitidaError", "RegistroDuplicadoError",
    "RegistroNoEncontradoError", "Repositorio", "RepositorioMemoria",
    "Resultado", "SecuenciaInvalidaError", "SistemaGabinetesBajio",
    "TransicionInvalidaError", "UnidadNoConformeError", "ValidacionError",
    "crear_repositorio_demo",
]
