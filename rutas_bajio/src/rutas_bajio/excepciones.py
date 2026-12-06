"""Excepciones propias del sistema Rutas Bajío.

Todas heredan de ``RutasBajioError``: un solo ``except`` captura los errores
del dominio sin ocultar fallos de programación (TypeError, KeyError, ...).
"""
from __future__ import annotations


class RutasBajioError(Exception):
    """Raíz de la jerarquía de errores del dominio."""


class ValidacionError(RutasBajioError):
    """Uno o más datos incumplen su regla (problema de campo o de fila).

    Attributes:
        motivos: Un mensaje por regla incumplida, listo para el reporte.
    """

    def __init__(self, motivos: str | list[str]) -> None:
        self.motivos: list[str] = (
            [motivos] if isinstance(motivos, str) else list(motivos)
        )
        super().__init__(" | ".join(self.motivos))


class RegistroNoEncontradoError(RutasBajioError):
    """La clave solicitada no existe en el gestor."""

    def __init__(self, entidad: str, clave: str) -> None:
        self.entidad = entidad
        self.clave = clave
        super().__init__(f"{entidad} '{clave}' no encontrado.")


class RegistroDuplicadoError(RutasBajioError):
    """Se intentó registrar una clave que ya existe."""

    def __init__(self, entidad: str, clave: str) -> None:
        self.entidad = entidad
        self.clave = clave
        super().__init__(f"{entidad} '{clave}' ya está registrado.")


class OperacionNoPermitidaError(RutasBajioError):
    """La operación viola una regla de negocio (p. ej. editar el estado)."""


class TransicionInvalidaError(RutasBajioError):
    """Cambio de estado no autorizado por la máquina de estados.

    Attributes:
        actual: Estado del pedido antes del intento.
        solicitado: Estado al que se intentó pasar.
        motivo: Justificación de la prohibición.
    """

    def __init__(self, actual: str, solicitado: str, motivo: str) -> None:
        self.actual = actual
        self.solicitado = solicitado
        self.motivo = motivo
        super().__init__(
            f"Transición {actual} -> {solicitado} no permitida: {motivo}."
        )


class ArchivoInvalidoError(RutasBajioError):
    """El CSV completo incumple requisitos; detiene el lote sin cargar nada.

    Attributes:
        archivo: Nombre del archivo revisado.
        motivo: Requisito que no se cumple.
    """

    def __init__(self, archivo: str, motivo: str) -> None:
        self.archivo = archivo
        self.motivo = motivo
        super().__init__(
            f"El archivo '{archivo}' no cumple los requisitos: {motivo}."
        )
