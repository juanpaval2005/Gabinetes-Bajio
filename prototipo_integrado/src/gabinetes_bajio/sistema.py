"""Fachada del sistema integrado P1 → P2 → P3 (Capítulo 2, 2.4 y 2.5.4).

Cada gestor escribe solo sus propias entidades. Cuando una operación
toca dos módulos (liberar una orden cambia el inventario y el pedido),
:class:`SistemaGabinetesBajio` la coordina: primero verifica todo lo que
puede fallar y después aplica los cambios, para no dejar cambios
parciales (RN-INT-04).
"""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime

from .datos_demo import crear_repositorio_demo
from .estaciones import GestorEstaciones
from .estados import (
    PROHIBICIONES_PEDIDO,
    TRANSICIONES_PEDIDO,
    EstadoOrden,
    EstadoPedido,
    validar_transicion,
)
from .excepciones import (
    IntegracionError,
    OperacionNoPermitidaError,
    TransicionInvalidaError,
)
from .inventario import GestorInventario
from .modelos import MateriaPrima, OrdenProduccion, Pedido
from .ordenes import GestorOrdenes
from .pedidos import GestorPedidos
from .productos import GestorProductos
from .repositorio import Repositorio

_P = EstadoPedido
_O = EstadoOrden


@dataclass(frozen=True)
class Resultado:
    """Lo que cambió en una operación integrada.

    Attributes:
        orden: La orden después de la operación.
        pedido: El pedido vinculado, o ``None`` si no hay.
        alertas: Materiales consumidos que quedaron bajo su stock
            mínimo (RN-INT-06); la liberación no se bloquea por ellos.
    """

    orden: OrdenProduccion
    pedido: Pedido | None = None
    alertas: list[MateriaPrima] = field(default_factory=list)


class SistemaGabinetesBajio:
    """Reúne los gestores de P1, P2 y P3 sobre un mismo repositorio."""

    def __init__(
        self,
        repositorio: Repositorio | None = None,
        reloj: Callable[[], datetime] = datetime.now,
    ) -> None:
        self.repositorio = (
            repositorio if repositorio is not None
            else crear_repositorio_demo()
        )
        self.inventario = GestorInventario(self.repositorio, reloj)
        self.productos = GestorProductos(self.repositorio)
        self.estaciones = GestorEstaciones(self.repositorio)
        self.pedidos = GestorPedidos(self.repositorio)
        self.ordenes = GestorOrdenes(self.repositorio, self.inventario,
                                     self.productos, self.estaciones, reloj)

    # --- P2 → P3 ------------------------------------------------------------
    def generar_orden_para_pedido(
        self, folio: str, id_orden: str | None = None
    ) -> OrdenProduccion:
        """Crea la orden por lo que falta cubrir del pedido.

        Raises:
            OperacionNoPermitidaError: Las órdenes vinculadas ya cubren la
                cantidad del pedido.
            ValidacionError: El pedido no admite órdenes (RN-INT-01).
        """
        pedido = self.pedidos.obtener(folio)
        cubierto = sum(o.cantidad
                       for o in self.pedidos.ordenes_vinculadas(folio))
        if cubierto >= pedido.cantidad:
            raise OperacionNoPermitidaError(
                f"{pedido.folio}: sus órdenes ya cubren {cubierto} de "
                f"{pedido.cantidad} unidades."
            )
        return self.ordenes.crear(pedido.clave_producto,
                                  pedido.cantidad - cubierto,
                                  pedido.folio, id_orden=id_orden)

    # --- P3 → P1 y P2 -------------------------------------------------------
    def liberar_orden(self, id_orden: str) -> Resultado:
        """Libera la orden, descuenta material y pone el pedido en producción.

        Raises:
            IntegracionError: El pedido vinculado ya no admite producción;
                no se descuenta nada (RN-INT-04).
            InventarioInsuficienteError: Falta material; nada cambia.
            TransicionInvalidaError: La orden no está planeada.
        """
        orden = self.ordenes.obtener(id_orden)
        pedido = self._pedido_de(orden)
        if pedido and pedido.estado not in (_P.PENDIENTE, _P.EN_PRODUCCION):
            raise IntegracionError(
                "P3", "P2",
                f"{pedido.folio} está {pedido.estado.value}; no se libera "
                f"{orden.id_orden}.",
            )
        orden = self.ordenes.liberar(orden.id_orden)
        if pedido and pedido.estado == _P.PENDIENTE:
            pedido = self.pedidos.iniciar_produccion(pedido.folio)  # RN-INT-02
        consumidos = self.productos.requerimientos(orden.clave_producto,
                                                   orden.cantidad)
        alertas = [m for m in self.inventario.bajo_minimo()
                   if m.clave in consumidos]
        return Resultado(orden, pedido, alertas)

    def terminar_orden(self, id_orden: str) -> Resultado:
        """Termina la orden; si con ella se cubre el pedido, queda listo.

        Raises:
            TransicionInvalidaError: Faltan unidades aprobadas (RN-P3-06).
        """
        orden = self.ordenes.terminar(id_orden)
        pedido = self._pedido_de(orden)
        if pedido and pedido.estado in (_P.PENDIENTE, _P.EN_PRODUCCION):
            pedido = self._intentar(self.pedidos.marcar_listo, pedido)
        return Resultado(orden, pedido)

    def cancelar_orden(self, id_orden: str) -> Resultado:
        """Cancela la orden; el pedido regresa a pendiente si procede.

        Raises:
            TransicionInvalidaError: La orden está en proceso o es final.
        """
        orden = self.ordenes.cancelar(id_orden)
        pedido = self._pedido_de(orden)
        if pedido and pedido.estado == _P.EN_PRODUCCION:
            pedido = self._intentar(self.pedidos.regresar_a_pendiente,
                                    pedido)
        return Resultado(orden, pedido)

    # --- P2 → P3 ------------------------------------------------------------
    def cancelar_pedido(
        self, folio: str
    ) -> tuple[Pedido, list[OrdenProduccion]]:
        """Cancela el pedido y resuelve sus órdenes (RN-INT-05).

        Una orden planeada se cancela (no consumió nada). Una liberada o
        en proceso se desvincula y sigue como producción para inventario.

        Raises:
            TransicionInvalidaError: El pedido ya salió o es final; en ese
                caso ninguna orden cambia.
        """
        vinculadas = self.pedidos.ordenes_vinculadas(folio)
        pedido = self.pedidos.cancelar(folio)
        afectadas = [
            self.ordenes.cancelar(o.id_orden) if o.estado == _O.PLANEADA
            else self.ordenes.desvincular(o.id_orden)
            for o in vinculadas
        ]
        return pedido, afectadas

    def despachar(self, folio: str, clave_ruta: str) -> Pedido:
        """Asigna la ruta y manda el pedido a reparto (RN-P2-11).

        Raises:
            TransicionInvalidaError: El pedido no está listo para envío;
                la ruta no se cambia.
        """
        pedido = self.pedidos.obtener(folio)
        validar_transicion(pedido.estado, _P.EN_TRANSITO,
                           TRANSICIONES_PEDIDO, PROHIBICIONES_PEDIDO)
        self.pedidos.asignar_ruta(folio, clave_ruta)
        return self.pedidos.despachar(folio)

    # --- Internos -----------------------------------------------------------
    def _pedido_de(self, orden: OrdenProduccion) -> Pedido | None:
        if not orden.id_pedido:
            return None
        return self.pedidos.obtener(orden.id_pedido)

    @staticmethod
    def _intentar(
        cambio: Callable[[str], Pedido], pedido: Pedido
    ) -> Pedido:
        """Aplica un cambio de estado si sus guardas lo permiten.

        Que una guarda no se cumpla no es un error aquí: por ejemplo, el
        pedido sigue en producción mientras otra orden no termine.
        """
        try:
            return cambio(pedido.folio)
        except TransicionInvalidaError:
            return pedido
