"""Rutas Bajío: CRUD de pedidos con máquina de estados y carga por lote."""
from .carga_lote import CargadorLote, ResultadoLote, escribir_reporte
from .estados import ESTADOS_FINALES, TRANSICIONES, EstadoPedido
from .excepciones import (
    ArchivoInvalidoError,
    OperacionNoPermitidaError,
    RegistroDuplicadoError,
    RegistroNoEncontradoError,
    RutasBajioError,
    TransicionInvalidaError,
    ValidacionError,
)
from .gestores import GestorClientes, GestorPedidos, GestorRutas
from .modelos import Cliente, Pedido, Rechazo, RegistroAuditoria, Ruta
from .repositorio import RepositorioCSV
from .sistema import SistemaRutasBajio

__all__ = [
    "ArchivoInvalidoError", "CargadorLote", "Cliente", "ESTADOS_FINALES",
    "EstadoPedido", "GestorClientes", "GestorPedidos", "GestorRutas",
    "OperacionNoPermitidaError", "Pedido", "Rechazo", "RegistroAuditoria",
    "RegistroDuplicadoError", "RegistroNoEncontradoError", "RepositorioCSV",
    "ResultadoLote", "Ruta", "RutasBajioError", "SistemaRutasBajio",
    "TRANSICIONES", "TransicionInvalidaError", "ValidacionError",
    "escribir_reporte",
]
