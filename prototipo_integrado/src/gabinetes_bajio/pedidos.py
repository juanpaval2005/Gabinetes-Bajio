"""P2 — Pedidos con la máquina de estados ampliada (Capítulo 2, 2.6.1).

:class:`GestorPedidos` es el único que escribe pedidos. Para decidir una
transición lee, sin modificarlas, entidades de otros módulos: clientes,
rutas, productos y las órdenes de producción vinculadas (guardas).
"""
from __future__ import annotations

from dataclasses import replace
from datetime import date, datetime

from .estados import (
    PROHIBICIONES_PEDIDO,
    TRANSICIONES_PEDIDO,
    EstadoOrden,
    EstadoPedido,
    validar_transicion,
)
from .excepciones import (
    OperacionNoPermitidaError,
    RegistroNoEncontradoError,
    TransicionInvalidaError,
    ValidacionError,
)
from .modelos import Cliente, OrdenProduccion, Pedido, Ruta
from .productos import GestorProductos
from .repositorio import Repositorio
from .validaciones import (
    exigir,
    limpiar_clave,
    limpiar_texto,
    motivos_clave,
    motivos_numero,
    motivos_texto,
)

CANTIDAD_MAXIMA = 30_000
_P = EstadoPedido
_O = EstadoOrden


class GestorPedidos:
    """Alta, consulta, ruta y cambios de estado de los pedidos."""

    def __init__(self, repositorio: Repositorio) -> None:
        self._repo = repositorio
        self._productos = GestorProductos(repositorio)  # solo lectura

    # --- Alta y consulta ----------------------------------------------------
    def crear(
        self,
        folio: str,
        clave_cliente: str,
        clave_producto: str,
        cantidad: int,
        origen: str,
        destino: str,
        fecha: date,
    ) -> Pedido:
        """Registra un pedido en estado pendiente.

        Raises:
            ValidacionError: Acumula todos los motivos (RN-P2-01, 03, 05 y
                06; producto activo y con lista de materiales).
            RegistroDuplicadoError: El folio ya existe (RN-P2-02).
        """
        folio = limpiar_clave(folio)
        clave_cliente = limpiar_clave(clave_cliente)
        clave_producto = limpiar_clave(clave_producto)
        origen, destino = limpiar_texto(origen), limpiar_texto(destino)
        motivos = (
            motivos_clave(folio, "folio")
            + self._motivos_cliente(clave_cliente)
            + self._motivos_producto(clave_producto)
            + self._motivos_cantidad(cantidad)
            + motivos_texto(origen, "origen")
            + motivos_texto(destino, "destino")
        )
        if origen and origen.casefold() == destino.casefold():
            motivos.append("destino: debe ser distinto del origen.")
        if isinstance(fecha, datetime) or not isinstance(fecha, date):
            motivos.append("fecha: debe ser una fecha (date).")
        exigir(motivos)
        pedido = Pedido(folio, clave_cliente, clave_producto, cantidad,
                        origen, destino, fecha)
        self._repo.agregar(pedido)
        return pedido

    def obtener(self, folio: str) -> Pedido:
        """Busca por folio (se limpia antes de buscar).

        Raises:
            RegistroNoEncontradoError: El folio no existe.
        """
        return self._repo.obtener(Pedido, limpiar_clave(folio))

    def listar(self, estado: EstadoPedido | str | None = None) -> list[Pedido]:
        """Pedidos, opcionalmente filtrados por estado."""
        return [
            p for p in self._repo.listar(Pedido)
            if estado is None or p.estado == estado
        ]

    def asignar_ruta(self, folio: str, clave_ruta: str) -> Pedido:
        """Asigna una ruta vigente mientras el pedido no haya salido.

        Raises:
            ValidacionError: La ruta no existe o no está vigente (RN-P2-04).
            OperacionNoPermitidaError: El pedido ya está en tránsito o en
                un estado final.
        """
        pedido = self.obtener(folio)
        if pedido.estado in (_P.EN_TRANSITO, _P.ENTREGADO, _P.CANCELADO):
            raise OperacionNoPermitidaError(
                f"{pedido.folio}: no se cambia la ruta en estado "
                f"{pedido.estado.value}."
            )
        clave_ruta = limpiar_clave(clave_ruta)
        ruta = self._repo.buscar(Ruta, clave_ruta)
        if ruta is None or not ruta.vigente:
            raise ValidacionError(
                f"clave_ruta: {clave_ruta} no existe o no está vigente."
            )
        nuevo = replace(pedido, clave_ruta=ruta.clave)
        self._repo.guardar(nuevo)
        return nuevo

    # --- Estados ------------------------------------------------------------
    def cambiar_estado(self, folio: str, nuevo: EstadoPedido | str) -> Pedido:
        """Aplica una transición de la tabla si se cumplen sus guardas.

        Raises:
            ValidacionError: El estado solicitado no existe.
            TransicionInvalidaError: La transición no está en la tabla
                (RN-P2-10) o una guarda no se cumple (RN-INT-02, RN-INT-03,
                RN-P2-11).
        """
        pedido = self.obtener(folio)
        try:
            nuevo = EstadoPedido(nuevo)
        except ValueError:
            raise ValidacionError(f"estado: '{nuevo}' no existe.") from None
        validar_transicion(pedido.estado, nuevo, TRANSICIONES_PEDIDO,
                           PROHIBICIONES_PEDIDO)
        motivo = self._guarda(pedido, nuevo)
        if motivo:
            raise TransicionInvalidaError(pedido.estado.value, nuevo.value,
                                          motivo)
        actualizado = replace(pedido, estado=nuevo)
        self._repo.guardar(actualizado)
        return actualizado

    def iniciar_produccion(self, folio: str) -> Pedido:
        """pendiente → en_produccion (al liberar su orden, RN-INT-02)."""
        return self.cambiar_estado(folio, _P.EN_PRODUCCION)

    def marcar_listo(self, folio: str) -> Pedido:
        """→ listo_para_envio (órdenes terminadas y suficientes, RN-INT-03)."""
        return self.cambiar_estado(folio, _P.LISTO_PARA_ENVIO)

    def regresar_a_pendiente(self, folio: str) -> Pedido:
        """en_produccion → pendiente (su orden se canceló antes de avanzar)."""
        return self.cambiar_estado(folio, _P.PENDIENTE)

    def despachar(self, folio: str) -> Pedido:
        """listo_para_envio → en_transito (RN-P2-11)."""
        return self.cambiar_estado(folio, _P.EN_TRANSITO)

    def entregar(self, folio: str) -> Pedido:
        """en_transito → entregado."""
        return self.cambiar_estado(folio, _P.ENTREGADO)

    def cancelar(self, folio: str) -> Pedido:
        """Cancela el pedido (no borra nada, RN-P2-13).

        Las órdenes vinculadas no se tocan aquí: la fachada las desvincula
        para que sigan como producción para inventario (RN-INT-05).
        """
        return self.cambiar_estado(folio, _P.CANCELADO)

    def ordenes_vinculadas(self, folio: str) -> list[OrdenProduccion]:
        """Órdenes no canceladas que apuntan al pedido (lectura de P3)."""
        pedido = self.obtener(folio)
        return [
            o for o in self._repo.listar(OrdenProduccion)
            if o.id_pedido == pedido.folio and o.estado != _O.CANCELADA
        ]

    # --- Guardas ------------------------------------------------------------
    def _guarda(self, pedido: Pedido, nuevo: EstadoPedido) -> str:
        """Motivo por el que no procede la transición; vacío si procede."""
        ordenes = self.ordenes_vinculadas(pedido.folio)
        if nuevo == _P.EN_PRODUCCION:
            if not any(o.estado in (_O.LIBERADA, _O.EN_PROCESO)
                       for o in ordenes):
                return "no tiene una orden liberada o en proceso"
        elif nuevo == _P.LISTO_PARA_ENVIO:
            terminadas = sum(o.cantidad_terminada for o in ordenes)
            if not ordenes:
                return "no tiene órdenes de producción vinculadas"
            if any(o.estado != _O.TERMINADA for o in ordenes):
                return "tiene órdenes sin terminar"
            if terminadas < pedido.cantidad:
                return (f"hay {terminadas} unidades terminadas de "
                        f"{pedido.cantidad}")
        elif nuevo == _P.PENDIENTE:
            if any(o.estado != _O.PLANEADA for o in ordenes):
                return "tiene una orden liberada, en proceso o terminada"
        elif nuevo == _P.EN_TRANSITO:
            return self._motivo_reparto(pedido)
        return ""

    def _motivo_reparto(self, pedido: Pedido) -> str:
        """RN-P2-09 y RN-P2-11: cliente activo y ruta vigente."""
        cliente = self._repo.buscar(Cliente, pedido.clave_cliente)
        if cliente is None or not cliente.activo:
            return "el cliente no está activo"
        ruta = self._repo.buscar(Ruta, pedido.clave_ruta)
        if ruta is None or not ruta.vigente:
            return "no tiene una ruta vigente asignada"
        return ""

    # --- Validaciones -------------------------------------------------------
    def _motivos_cliente(self, clave: str) -> list[str]:
        cliente = self._repo.buscar(Cliente, clave)
        if cliente is None:
            return [f"clave_cliente: {clave} no existe."]
        if not cliente.activo:
            return [f"clave_cliente: {clave} está dado de baja."]
        return []

    def _motivos_producto(self, clave: str) -> list[str]:
        try:
            self._productos.verificar_fabricable(clave)
        except ValidacionError as error:
            return [f"clave_producto: {m}" for m in error.motivos]
        except RegistroNoEncontradoError:
            return [f"clave_producto: {clave} no existe."]
        return []

    @staticmethod
    def _motivos_cantidad(cantidad: object) -> list[str]:
        motivos = motivos_numero(cantidad, "cantidad", entero=True)
        if not motivos and cantidad > CANTIDAD_MAXIMA:  # type: ignore
            motivos.append(f"cantidad: máximo {CANTIDAD_MAXIMA:,}.")
        return motivos
