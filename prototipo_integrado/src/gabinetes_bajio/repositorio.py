"""Acceso a los datos del prototipo.

Los gestores solo conocen el contrato :class:`Repositorio`. Hoy lo cumple
:class:`RepositorioMemoria`, con datos de prueba en memoria; más adelante
puede cumplirlo una clase que use una base de datos o una API, sin cambiar
las reglas de negocio de los gestores.
"""
from __future__ import annotations

from collections.abc import Iterable
from typing import Protocol, TypeVar

from .excepciones import RegistroDuplicadoError, RegistroNoEncontradoError


class Entidad(Protocol):
    """Cualquier registro identificado por una clave única."""

    @property
    def clave(self) -> str: ...


T = TypeVar("T", bound=Entidad)


class Repositorio(Protocol):
    """Contrato de acceso a datos que usan todos los gestores."""

    def agregar(self, registro: Entidad) -> None:
        """Inserta un registro nuevo; falla si la clave ya existe."""
        ...

    def guardar(self, registro: Entidad) -> None:
        """Reemplaza un registro existente por su versión nueva."""
        ...

    def buscar(self, tipo: type[T], clave: str) -> T | None:
        """Registro con esa clave, o ``None`` si no existe."""
        ...

    def obtener(self, tipo: type[T], clave: str) -> T:
        """Registro con esa clave; falla si no existe."""
        ...

    def listar(self, tipo: type[T]) -> list[T]:
        """Todos los registros del tipo, en orden de alta."""
        ...


class RepositorioMemoria:
    """Implementación en memoria: un diccionario por tipo de entidad."""

    def __init__(self, registros: Iterable[Entidad] = ()) -> None:
        self._tablas: dict[type, dict[str, Entidad]] = {}
        for registro in registros:
            self.agregar(registro)

    def _tabla(self, tipo: type) -> dict[str, Entidad]:
        return self._tablas.setdefault(tipo, {})

    def agregar(self, registro: Entidad) -> None:
        """Inserta un registro nuevo.

        Raises:
            RegistroDuplicadoError: La clave ya existe para ese tipo.
        """
        tabla = self._tabla(type(registro))
        if registro.clave in tabla:
            raise RegistroDuplicadoError(
                type(registro).__name__, registro.clave
            )
        tabla[registro.clave] = registro

    def guardar(self, registro: Entidad) -> None:
        """Reemplaza un registro existente.

        Raises:
            RegistroNoEncontradoError: No hay registro con esa clave.
        """
        tabla = self._tabla(type(registro))
        if registro.clave not in tabla:
            raise RegistroNoEncontradoError(
                type(registro).__name__, registro.clave
            )
        tabla[registro.clave] = registro

    def buscar(self, tipo: type[T], clave: str) -> T | None:
        return self._tabla(tipo).get(clave)  # type: ignore[return-value]

    def obtener(self, tipo: type[T], clave: str) -> T:
        """Como :meth:`buscar`, pero falla si no existe.

        Raises:
            RegistroNoEncontradoError: No hay registro con esa clave.
        """
        registro = self.buscar(tipo, clave)
        if registro is None:
            raise RegistroNoEncontradoError(tipo.__name__, clave)
        return registro

    def listar(self, tipo: type[T]) -> list[T]:
        return list(self._tabla(tipo).values())  # type: ignore[arg-type]
