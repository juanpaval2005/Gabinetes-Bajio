"""Reglas de limpieza y validación compartidas por los gestores.

Las funciones ``motivos_*`` no lanzan excepciones: devuelven la lista de
problemas encontrados para que el gestor acumule todos los motivos y los
reporte juntos con :func:`exigir`.
"""
from __future__ import annotations

import re

from .excepciones import ValidacionError

# Letras y dígitos en mayúsculas; guion solo entre caracteres (CLI-010).
_PATRON_CLAVE = re.compile(r"[A-Z0-9]+(?:-[A-Z0-9]+)*")


def limpiar_clave(valor: object) -> str:
    """Quita espacios y pasa a mayúsculas: ``' cli-010 '`` → ``'CLI-010'``."""
    return str(valor if valor is not None else "").strip().upper()


def limpiar_texto(valor: object) -> str:
    """Quita espacios sobrantes, también los internos repetidos."""
    return " ".join(str(valor if valor is not None else "").split())


def motivos_clave(clave: str, campo: str) -> list[str]:
    """Motivo si ``clave`` no cumple el formato de clave."""
    if _PATRON_CLAVE.fullmatch(clave):
        return []
    return [f"{campo}: solo letras, dígitos y guion entre caracteres."]


def motivos_texto(texto: str, campo: str) -> list[str]:
    """Motivo si el texto está vacío."""
    return [] if texto else [f"{campo}: no puede estar vacío."]


def motivos_numero(
    valor: object,
    campo: str,
    *,
    minimo: float = 0.0,
    incluye_minimo: bool = False,
    entero: bool = False,
) -> list[str]:
    """Motivo si ``valor`` no es número o no supera el mínimo.

    Con ``incluye_minimo=True`` se acepta el mínimo (``>=``); si no, el
    valor debe ser estrictamente mayor (``>``).
    """
    tipos = (int,) if entero else (int, float)
    if isinstance(valor, bool) or not isinstance(valor, tipos):
        clase = "entero" if entero else "número"
        return [f"{campo}: debe ser un {clase}."]
    if valor > minimo or (incluye_minimo and valor == minimo):
        return []
    signo = "≥" if incluye_minimo else ">"
    return [f"{campo}: debe ser {signo} {minimo:g}."]


def exigir(motivos: list[str]) -> None:
    """Lanza la validación si hay al menos un motivo.

    Raises:
        ValidacionError: Con todos los motivos acumulados.
    """
    if motivos:
        raise ValidacionError(motivos)
