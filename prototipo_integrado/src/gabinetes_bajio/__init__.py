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
from .inventario import GestorInventario
from .repositorio import Repositorio, RepositorioMemoria

__all__ = [
    "EstadoOrden", "EstadoPedido", "GabinetesBajioError", "GestorInventario",
    "IntegracionError", "InventarioInsuficienteError",
    "OperacionNoPermitidaError", "RegistroDuplicadoError",
    "RegistroNoEncontradoError", "Repositorio", "RepositorioMemoria",
    "SecuenciaInvalidaError", "TransicionInvalidaError",
    "UnidadNoConformeError", "ValidacionError", "crear_repositorio_demo",
]
