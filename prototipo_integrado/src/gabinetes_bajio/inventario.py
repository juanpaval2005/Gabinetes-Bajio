"""P1 — Inventario de materia prima (Capítulo 2, 2.4.2 y 2.5.1).

:class:`GestorInventario` es la única puerta de escritura del inventario.
La existencia no se edita directamente (RN-P1-03): solo cambia con un
movimiento que registra la existencia resultante, y nunca queda negativa
(RN-P1-02).
"""
from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import replace
from datetime import datetime

from .excepciones import (
    InventarioInsuficienteError,
    OperacionNoPermitidaError,
    RegistroNoEncontradoError,
    ValidacionError,
)
from .modelos import UNIDADES, MateriaPrima, Movimiento
from .repositorio import Repositorio
from .validaciones import (
    exigir,
    limpiar_clave,
    limpiar_texto,
    motivos_clave,
    motivos_numero,
    motivos_texto,
)

_DECIMALES = 3  # evita residuos de punto flotante (80 - 10 = 70.0)


class GestorInventario:
    """Altas, movimientos y consultas de las materias primas."""

    _EDITABLES = frozenset({"nombre", "unidad", "stock_minimo", "activo"})

    def __init__(
        self,
        repositorio: Repositorio,
        reloj: Callable[[], datetime] = datetime.now,
    ) -> None:
        self._repo = repositorio
        self._reloj = reloj

    # --- Catálogo -----------------------------------------------------------
    def crear_material(
        self,
        clave: str,
        nombre: str,
        unidad: str,
        stock_minimo: float,
        existencia: float = 0,
    ) -> MateriaPrima:
        """Da de alta un material; la existencia inicial entra como movimiento.

        Raises:
            ValidacionError: Algún campo es inválido (acumula motivos).
            RegistroDuplicadoError: La clave ya existe (RN-P1-01).
        """
        clave = limpiar_clave(clave)
        nombre = limpiar_texto(nombre)
        exigir(
            motivos_clave(clave, "clave_material")
            + motivos_texto(nombre, "nombre")
            + self._motivos_unidad(unidad)
            + motivos_numero(stock_minimo, "stock_minimo",
                             incluye_minimo=True)
            + motivos_numero(existencia, "existencia", incluye_minimo=True)
        )
        self._repo.agregar(
            MateriaPrima(clave, nombre, unidad, 0, float(stock_minimo))
        )
        if existencia > 0:
            self.registrar_entrada(clave, existencia, "existencia inicial")
        return self.obtener(clave)

    def obtener(self, clave: str) -> MateriaPrima:
        """Busca por clave (se limpia antes de buscar).

        Raises:
            RegistroNoEncontradoError: La clave no existe.
        """
        return self._repo.obtener(MateriaPrima, limpiar_clave(clave))

    def listar(self, solo_activos: bool = False) -> list[MateriaPrima]:
        """Materiales del catálogo; opcionalmente solo los activos."""
        return [
            m for m in self._repo.listar(MateriaPrima)
            if m.activo or not solo_activos
        ]

    def actualizar(self, clave: str, **cambios: object) -> MateriaPrima:
        """Edita nombre, unidad, stock mínimo o activo; nunca la existencia.

        Raises:
            RegistroNoEncontradoError: La clave no existe.
            OperacionNoPermitidaError: Se pidió cambiar la existencia u otro
                campo protegido (RN-P1-03).
            ValidacionError: El nuevo valor es inválido.
        """
        actual = self.obtener(clave)
        protegidos = sorted(set(cambios) - self._EDITABLES)
        if protegidos:
            raise OperacionNoPermitidaError(
                f"Campos no editables: {', '.join(protegidos)}. La "
                "existencia solo cambia con movimientos."
            )
        nuevo = replace(actual, **cambios)  # type: ignore[arg-type]
        nuevo = replace(nuevo, nombre=limpiar_texto(nuevo.nombre))
        exigir(
            motivos_texto(nuevo.nombre, "nombre")
            + self._motivos_unidad(nuevo.unidad)
            + motivos_numero(nuevo.stock_minimo, "stock_minimo",
                             incluye_minimo=True)
        )
        self._repo.guardar(nuevo)
        return nuevo

    def eliminar(self, clave: str) -> MateriaPrima:
        """Baja lógica: el material se conserva, sin admitir movimientos."""
        return self.actualizar(clave, activo=False)

    # --- Movimientos --------------------------------------------------------
    def registrar_entrada(
        self, clave: str, cantidad: float, detalle: str = ""
    ) -> Movimiento:
        """Aumenta la existencia (compra o recepción).

        Raises:
            RegistroNoEncontradoError: La clave no existe.
            ValidacionError: Cantidad no positiva o material inactivo.
        """
        exigir(motivos_numero(cantidad, "cantidad"))
        return self._mover(clave, "entrada", cantidad, cantidad,
                           detalle=detalle)

    def registrar_retiro(
        self, clave: str, cantidad: float, detalle: str = ""
    ) -> Movimiento:
        """Retiro manual de material (RN-P1-04).

        Raises:
            InventarioInsuficienteError: La existencia no cubre la cantidad.
            ValidacionError: Cantidad no positiva o material inactivo.
        """
        exigir(motivos_numero(cantidad, "cantidad"))
        return self._mover(clave, "salida", cantidad, -cantidad,
                           detalle=detalle)

    def ajustar(self, clave: str, cantidad: float, motivo: str) -> Movimiento:
        """Corrige la existencia según un conteo físico (cantidad con signo).

        Raises:
            InventarioInsuficienteError: El ajuste dejaría existencia negativa.
            ValidacionError: Cantidad cero, sin motivo o material inactivo.
        """
        motivos = motivos_texto(limpiar_texto(motivo), "motivo")
        if isinstance(cantidad, bool) or not isinstance(cantidad,
                                                        (int, float)):
            motivos.append("cantidad: debe ser un número.")
        elif cantidad == 0:
            motivos.append("cantidad: el ajuste debe ser distinto de 0.")
        exigir(motivos)
        return self._mover(clave, "ajuste", cantidad, cantidad,
                           detalle=limpiar_texto(motivo))

    def verificar_disponibilidad(
        self, requerimientos: Mapping[str, float]
    ) -> dict[str, tuple[float, float]]:
        """Compara requerimientos contra existencias sin modificar nada.

        Returns:
            ``{clave: (requerido, disponible)}`` de lo que no alcanza;
            vacío si alcanza todo.

        Raises:
            RegistroNoEncontradoError: Algún material no existe.
            ValidacionError: Algún material está dado de baja (RN-P1-06).
        """
        faltantes: dict[str, tuple[float, float]] = {}
        for clave, requerido in requerimientos.items():
            material = self._activo(clave)
            if material.existencia < requerido:
                faltantes[material.clave] = (requerido, material.existencia)
        return faltantes

    def descontar(
        self, requerimientos: Mapping[str, float], id_orden: str
    ) -> list[Movimiento]:
        """Descuento todo o nada al liberar una orden (RN-P3-05).

        Primero verifica la lista completa; solo si alcanza todo registra
        las salidas. Si falta algo, ninguna existencia cambia.

        Raises:
            InventarioInsuficienteError: Con todos los faltantes.
        """
        faltantes = self.verificar_disponibilidad(requerimientos)
        if faltantes:
            raise InventarioInsuficienteError(faltantes)
        return [
            self._mover(clave, "salida", requerido, -requerido,
                        id_orden=id_orden, detalle=f"liberación {id_orden}")
            for clave, requerido in requerimientos.items()
        ]

    def reintegrar(self, id_orden: str) -> list[Movimiento]:
        """Devuelve el material de una orden liberada que se cancela.

        Raises:
            RegistroNoEncontradoError: La orden no tiene salidas.
            OperacionNoPermitidaError: El material ya se había reintegrado.
        """
        de_la_orden = [
            m for m in self._repo.listar(Movimiento) if m.id_orden == id_orden
        ]
        salidas = [m for m in de_la_orden if m.tipo == "salida"]
        if not salidas:
            raise RegistroNoEncontradoError("Salidas de la orden", id_orden)
        if any(m.tipo == "devolucion" for m in de_la_orden):
            raise OperacionNoPermitidaError(
                f"El material de {id_orden} ya se reintegró."
            )
        return [
            self._mover(m.clave_material, "devolucion", m.cantidad,
                        m.cantidad, id_orden=id_orden,
                        detalle=f"cancelación {id_orden}",
                        permitir_inactivo=True)
            for m in salidas
        ]

    # --- Consultas ----------------------------------------------------------
    def bajo_minimo(self) -> list[MateriaPrima]:
        """Materiales activos bajo su stock mínimo (alerta, RN-P1-05)."""
        return [m for m in self.listar(solo_activos=True) if m.bajo_minimo]

    def movimientos(self, clave: str | None = None) -> list[Movimiento]:
        """Historial de movimientos, de todos o de un material."""
        todos = self._repo.listar(Movimiento)
        if clave is None:
            return todos
        material = self.obtener(clave)
        return [m for m in todos if m.clave_material == material.clave]

    # --- Internos -----------------------------------------------------------
    def _activo(self, clave: str) -> MateriaPrima:
        material = self.obtener(clave)
        if not material.activo:
            raise ValidacionError(
                f"{material.clave}: material dado de baja; no admite "
                "movimientos."
            )
        return material

    def _mover(
        self,
        clave: str,
        tipo: str,
        cantidad: float,
        delta: float,
        *,
        id_orden: str = "",
        detalle: str = "",
        permitir_inactivo: bool = False,
    ) -> Movimiento:
        """Aplica ``delta`` a la existencia y registra el movimiento."""
        material = (
            self.obtener(clave) if permitir_inactivo else self._activo(clave)
        )
        resultante = round(material.existencia + delta, _DECIMALES)
        if resultante < 0:
            raise InventarioInsuficienteError(
                {material.clave: (abs(delta), material.existencia)}
            )
        movimiento = Movimiento(
            id_movimiento=self._siguiente_id(),
            marca_tiempo=self._reloj(),
            clave_material=material.clave,
            tipo=tipo,
            cantidad=cantidad,
            existencia_resultante=resultante,
            id_orden=id_orden,
            detalle=detalle,
        )
        self._repo.guardar(replace(material, existencia=resultante))
        self._repo.agregar(movimiento)
        return movimiento

    def _siguiente_id(self) -> str:
        return f"MOV-{len(self._repo.listar(Movimiento)) + 1:06d}"

    @staticmethod
    def _motivos_unidad(unidad: object) -> list[str]:
        if unidad in UNIDADES:
            return []
        return ["unidad: debe ser kg, pza, L o m (RN-P1-07)."]
