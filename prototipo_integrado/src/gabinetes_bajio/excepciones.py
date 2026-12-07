"""Excepciones propias del sistema integrado (Capítulo 2, sección 2.7).

Todas heredan de :class:`GabinetesBajioError`, de modo que la interfaz
puede capturar cualquier error del dominio con un solo ``except``. Cada
excepción guarda atributos de diagnóstico además de su mensaje.
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping


class GabinetesBajioError(Exception):
    """Raíz de los errores del dominio."""


class ValidacionError(GabinetesBajioError):
    """Uno o más campos incumplen su regla; acumula todos los motivos."""

    def __init__(self, motivos: str | Iterable[str]) -> None:
        self.motivos = (
            [motivos] if isinstance(motivos, str) else list(motivos)
        )
        super().__init__(" | ".join(self.motivos))


class RegistroNoEncontradoError(GabinetesBajioError):
    """La clave o folio solicitado no existe."""

    def __init__(self, entidad: str, clave: str) -> None:
        self.entidad = entidad
        self.clave = clave
        super().__init__(f"{entidad} '{clave}' no encontrado.")


class RegistroDuplicadoError(GabinetesBajioError):
    """Se intentó dar de alta una clave que ya existe."""

    def __init__(self, entidad: str, clave: str) -> None:
        self.entidad = entidad
        self.clave = clave
        super().__init__(f"{entidad} '{clave}' ya está registrado.")


class OperacionNoPermitidaError(GabinetesBajioError):
    """Edición de campos protegidos o de registros ya no editables."""


class TransicionInvalidaError(GabinetesBajioError):
    """Transición fuera de la tabla o guarda incumplida."""

    def __init__(self, actual: str, solicitado: str, motivo: str) -> None:
        self.actual = actual
        self.solicitado = solicitado
        self.motivo = motivo
        super().__init__(f"{actual} → {solicitado} no permitido: {motivo}")


class InventarioInsuficienteError(GabinetesBajioError):
    """La existencia no cubre un retiro o la liberación de una orden.

    Attributes:
        faltantes: ``{clave_material: (requerido, disponible)}``.
    """

    def __init__(self, faltantes: Mapping[str, tuple[float, float]]) -> None:
        self.faltantes = dict(faltantes)
        detalle = "; ".join(
            f"{clave}: requiere {requerido:g}, hay {disponible:g}"
            for clave, (requerido, disponible) in self.faltantes.items()
        )
        super().__init__(f"Inventario insuficiente ({detalle}).")


class SecuenciaInvalidaError(GabinetesBajioError):
    """Se registra una estación fuera del orden EST-01 → EST-06."""

    def __init__(
        self, id_orden: str, numero_unidad: int, esperada: str, solicitada: str
    ) -> None:
        self.id_orden = id_orden
        self.numero_unidad = numero_unidad
        self.esperada = esperada
        self.solicitada = solicitada
        super().__init__(
            f"{id_orden}, unidad {numero_unidad}: se esperaba {esperada} "
            f"y se solicitó {solicitada}."
        )


class UnidadNoConformeError(GabinetesBajioError):
    """Se intenta avanzar una unidad sin inspección aprobada."""

    def __init__(
        self, id_orden: str, numero_unidad: int, clave_estacion: str
    ) -> None:
        self.id_orden = id_orden
        self.numero_unidad = numero_unidad
        self.clave_estacion = clave_estacion
        super().__init__(
            f"{id_orden}, unidad {numero_unidad}: falta inspección aprobada "
            f"en {clave_estacion}."
        )


class IntegracionError(GabinetesBajioError):
    """No se puede validar la información de otro módulo."""

    def __init__(self, origen: str, destino: str, motivo: str) -> None:
        self.origen = origen
        self.destino = destino
        self.motivo = motivo
        super().__init__(f"{origen} → {destino}: {motivo}")
