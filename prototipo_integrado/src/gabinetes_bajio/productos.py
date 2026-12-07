"""P3 — Productos y lista de materiales (Capítulo 2, 2.4.3 y 2.5.3).

La lista de materiales dice cuánto de cada materia prima lleva una
unidad. De ella salen los requerimientos que P1 verifica y descuenta al
liberar una orden (RN-P3-04 y RN-P3-05).
"""
from __future__ import annotations

from .modelos import Componente, MateriaPrima, Producto
from .repositorio import Repositorio
from .validaciones import exigir, limpiar_clave, motivos_numero

_DECIMALES = 3


class GestorProductos:
    """Consulta de productos y mantenimiento de su lista de materiales."""

    def __init__(self, repositorio: Repositorio) -> None:
        self._repo = repositorio

    def obtener(self, clave: str) -> Producto:
        """Busca por clave (se limpia antes de buscar).

        Raises:
            RegistroNoEncontradoError: La clave no existe.
        """
        return self._repo.obtener(Producto, limpiar_clave(clave))

    def listar(self, solo_activos: bool = False) -> list[Producto]:
        """Productos del catálogo; opcionalmente solo los activos."""
        return [
            p for p in self._repo.listar(Producto)
            if p.activo or not solo_activos
        ]

    def lista_materiales(self, clave: str) -> list[Componente]:
        """Renglones de la lista de materiales del producto."""
        producto = self.obtener(clave)
        return [
            c for c in self._repo.listar(Componente)
            if c.clave_producto == producto.clave
        ]

    def verificar_fabricable(self, clave: str) -> Producto:
        """El producto existe, está activo y tiene lista de materiales.

        Raises:
            RegistroNoEncontradoError: La clave no existe.
            ValidacionError: Producto inactivo o sin lista de materiales
                (RN-P3-09).
        """
        producto = self.obtener(clave)
        motivos = []
        if not producto.activo:
            motivos.append(f"{producto.clave}: producto dado de baja.")
        if not self.lista_materiales(producto.clave):
            motivos.append(
                f"{producto.clave}: no tiene lista de materiales."
            )
        exigir(motivos)
        return producto

    def requerimientos(self, clave: str, cantidad: int) -> dict[str, float]:
        """Material total para ``cantidad`` unidades del producto.

        Raises:
            ValidacionError: Cantidad no entera positiva o producto no
                fabricable.
        """
        exigir(motivos_numero(cantidad, "cantidad", entero=True))
        producto = self.verificar_fabricable(clave)
        return {
            c.clave_material: round(c.cantidad_por_unidad * cantidad,
                                    _DECIMALES)
            for c in self.lista_materiales(producto.clave)
        }

    def agregar_componente(
        self, clave_producto: str, clave_material: str,
        cantidad_por_unidad: float,
    ) -> Componente:
        """Agrega o actualiza un renglón de la lista de materiales.

        Raises:
            RegistroNoEncontradoError: El producto no existe.
            ValidacionError: Material inexistente o inactivo, o cantidad
                no positiva.
        """
        producto = self.obtener(clave_producto)
        clave_material = limpiar_clave(clave_material)
        material = self._repo.buscar(MateriaPrima, clave_material)
        motivos = motivos_numero(cantidad_por_unidad, "cantidad_por_unidad")
        if material is None:
            motivos.append(f"{clave_material}: el material no existe.")
        elif not material.activo:
            motivos.append(f"{clave_material}: material dado de baja.")
        exigir(motivos)
        nuevo = Componente(producto.clave, clave_material,
                           cantidad_por_unidad)
        if self._repo.buscar(Componente, nuevo.clave) is None:
            self._repo.agregar(nuevo)
        else:
            self._repo.guardar(nuevo)
        return nuevo
