"""P3 — Órdenes de producción, pasos e inspecciones (Capítulo 2, 2.4.3).

:class:`GestorOrdenes` es el único que escribe órdenes, registros de
producción e inspecciones. El material lo descuenta y reintegra P1 a
través de :class:`GestorInventario`; el pedido vinculado solo se lee
(RN-INT-01): cambiar su estado le toca a P2, coordinado por la fachada.
"""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from datetime import datetime

from .estados import (
    PROHIBICIONES_ORDEN,
    TRANSICIONES_ORDEN,
    EstadoOrden,
    EstadoPedido,
    validar_transicion,
)
from .estaciones import GestorEstaciones
from .excepciones import (
    OperacionNoPermitidaError,
    RegistroNoEncontradoError,
    SecuenciaInvalidaError,
    TransicionInvalidaError,
    UnidadNoConformeError,
    ValidacionError,
)
from .inventario import GestorInventario
from .modelos import (
    Estacion,
    Inspeccion,
    OrdenProduccion,
    Pedido,
    RegistroProduccion,
)
from .productos import GestorProductos
from .repositorio import Repositorio
from .validaciones import (
    exigir,
    limpiar_clave,
    limpiar_texto,
    motivos_clave,
    motivos_numero,
)

_O = EstadoOrden
RESULTADOS = frozenset({"aprobado", "rechazado"})


class GestorOrdenes:
    """Ciclo de vida de la orden y seguimiento de cada unidad."""

    _EDITABLES = frozenset({"clave_producto", "cantidad"})

    def __init__(
        self,
        repositorio: Repositorio,
        inventario: GestorInventario,
        productos: GestorProductos,
        estaciones: GestorEstaciones,
        reloj: Callable[[], datetime] = datetime.now,
    ) -> None:
        self._repo = repositorio
        self._inventario = inventario
        self._productos = productos
        self._estaciones = estaciones
        self._reloj = reloj

    # --- Alta y consulta ----------------------------------------------------
    def crear(
        self,
        clave_producto: str,
        cantidad: int,
        id_pedido: str = "",
        id_orden: str | None = None,
    ) -> OrdenProduccion:
        """Registra la orden en estado planeada.

        Sin ``id_orden`` se asigna el siguiente consecutivo (OP-0001).

        Raises:
            ValidacionError: Producto no fabricable (RN-P3-09), cantidad
                inválida o pedido incompatible (RN-INT-01).
            RegistroDuplicadoError: El ``id_orden`` ya existe.
        """
        clave_producto = limpiar_clave(clave_producto)
        id_pedido = limpiar_clave(id_pedido)
        motivos = (
            self._motivos_producto(clave_producto)
            + motivos_numero(cantidad, "cantidad", entero=True)
        )
        if id_orden is not None:
            id_orden = limpiar_clave(id_orden)
            motivos += motivos_clave(id_orden, "id_orden")
        if id_pedido:
            motivos += self._motivos_pedido(id_pedido, clave_producto)
        exigir(motivos)
        orden = OrdenProduccion(
            id_orden=id_orden or self._siguiente_id(),
            clave_producto=clave_producto,
            cantidad=cantidad,
            fecha_creacion=self._reloj().date(),
            id_pedido=id_pedido,
        )
        self._repo.agregar(orden)
        return orden

    def obtener(self, id_orden: str) -> OrdenProduccion:
        """Busca por id (se limpia antes de buscar).

        Raises:
            RegistroNoEncontradoError: La orden no existe.
        """
        return self._repo.obtener(OrdenProduccion, limpiar_clave(id_orden))

    def listar(
        self,
        estado: EstadoOrden | str | None = None,
        id_pedido: str | None = None,
    ) -> list[OrdenProduccion]:
        """Órdenes, filtradas por estado y por pedido si se indican."""
        return [
            o for o in self._repo.listar(OrdenProduccion)
            if (estado is None or o.estado == estado)
            and (id_pedido is None or o.id_pedido == limpiar_clave(id_pedido))
        ]

    def actualizar(self, id_orden: str, **cambios: object) -> OrdenProduccion:
        """Edita producto o cantidad de una orden planeada (RN-P3-07).

        Raises:
            OperacionNoPermitidaError: La orden ya no está planeada o se
                pidió un campo no editable.
            ValidacionError: El nuevo valor es inválido.
        """
        orden = self.obtener(id_orden)
        protegidos = sorted(set(cambios) - self._EDITABLES)
        if protegidos:
            raise OperacionNoPermitidaError(
                f"Campos no editables: {', '.join(protegidos)}."
            )
        if orden.estado != _O.PLANEADA:
            raise OperacionNoPermitidaError(
                f"{orden.id_orden}: solo se edita una orden planeada."
            )
        nueva = replace(orden, **cambios)  # type: ignore[arg-type]
        nueva = replace(nueva,
                        clave_producto=limpiar_clave(nueva.clave_producto))
        motivos = (
            self._motivos_producto(nueva.clave_producto)
            + motivos_numero(nueva.cantidad, "cantidad", entero=True)
        )
        if nueva.id_pedido:
            motivos += self._motivos_pedido(nueva.id_pedido,
                                            nueva.clave_producto)
        exigir(motivos)
        self._repo.guardar(nueva)
        return nueva

    def vincular_pedido(self, id_orden: str, folio: str) -> OrdenProduccion:
        """Relaciona una orden sin pedido con un pedido (RN-INT-01).

        Raises:
            OperacionNoPermitidaError: La orden está cancelada o ya tiene
                otro pedido.
            ValidacionError: El pedido no existe, es de otro producto o no
                está pendiente ni en producción.
        """
        orden = self.obtener(id_orden)
        folio = limpiar_clave(folio)
        if orden.estado == _O.CANCELADA:
            raise OperacionNoPermitidaError(
                f"{orden.id_orden}: una orden cancelada no se vincula."
            )
        if orden.id_pedido and orden.id_pedido != folio:
            raise OperacionNoPermitidaError(
                f"{orden.id_orden}: ya está vinculada a {orden.id_pedido}."
            )
        exigir(self._motivos_pedido(folio, orden.clave_producto))
        nueva = replace(orden, id_pedido=folio)
        self._repo.guardar(nueva)
        return nueva

    def desvincular(self, id_orden: str) -> OrdenProduccion:
        """La orden sigue como producción para inventario (RN-INT-05)."""
        nueva = replace(self.obtener(id_orden), id_pedido="")
        self._repo.guardar(nueva)
        return nueva

    # --- Ciclo de vida ------------------------------------------------------
    def liberar(self, id_orden: str) -> OrdenProduccion:
        """planeada → liberada, descontando el material todo o nada.

        Si el inventario no alcanza, la orden sigue planeada y ninguna
        existencia cambia (RN-P3-04 y RN-P3-05).

        Raises:
            TransicionInvalidaError: La orden no está planeada.
            InventarioInsuficienteError: Con todos los faltantes.
        """
        orden = self.obtener(id_orden)
        self._transicion(orden, _O.LIBERADA)
        requerimientos = self._productos.requerimientos(
            orden.clave_producto, orden.cantidad
        )
        self._inventario.descontar(requerimientos, orden.id_orden)
        nueva = replace(orden, estado=_O.LIBERADA,
                        fecha_liberacion=self._reloj().date())
        self._repo.guardar(nueva)
        return nueva

    def terminar(self, id_orden: str) -> OrdenProduccion:
        """en_proceso → terminada si todas las unidades se aprobaron.

        Raises:
            TransicionInvalidaError: La orden no está en proceso o faltan
                unidades aprobadas en la última estación (RN-P3-06).
        """
        orden = self.obtener(id_orden)
        self._transicion(orden, _O.TERMINADA)
        if orden.cantidad_terminada < orden.cantidad:
            raise TransicionInvalidaError(
                orden.estado.value, _O.TERMINADA.value,
                f"hay {orden.cantidad_terminada} de {orden.cantidad} "
                f"unidades aprobadas en {self._estaciones.ultima().clave}",
            )
        nueva = replace(orden, estado=_O.TERMINADA,
                        fecha_terminacion=self._reloj().date())
        self._repo.guardar(nueva)
        return nueva

    def cancelar(self, id_orden: str) -> OrdenProduccion:
        """Cancela desde planeada o liberada (RN-P3-08).

        Si estaba liberada, P1 reintegra el material descontado. En
        proceso ya no se cancela: el material ya se transformó.

        Raises:
            TransicionInvalidaError: La orden está en proceso o es final.
        """
        orden = self.obtener(id_orden)
        self._transicion(orden, _O.CANCELADA)
        if orden.estado == _O.LIBERADA:
            self._inventario.reintegrar(orden.id_orden)
        nueva = replace(orden, estado=_O.CANCELADA)
        self._repo.guardar(nueva)
        return nueva

    # --- Seguimiento por unidad ---------------------------------------------
    def registrar_paso(
        self,
        id_orden: str,
        numero_unidad: int,
        clave_estacion: str,
        inicio: datetime,
        fin: datetime,
    ) -> RegistroProduccion:
        """Registra la operación de una unidad en una estación.

        El primer paso de la orden la pasa de liberada a en_proceso.

        Raises:
            OperacionNoPermitidaError: La orden no está liberada ni en
                proceso.
            ValidacionError: Unidad fuera de rango o fin antes del inicio
                (RN-P3-11).
            UnidadNoConformeError: La estación anterior exige inspección
                aprobada y no la tiene (RN-P3-02).
            SecuenciaInvalidaError: No es la estación que sigue (RN-P3-01).
        """
        orden = self.obtener(id_orden)
        if orden.estado not in (_O.LIBERADA, _O.EN_PROCESO):
            raise OperacionNoPermitidaError(
                f"{orden.id_orden}: no admite pasos en estado "
                f"{orden.estado.value}."
            )
        motivos = self._motivos_unidad(orden, numero_unidad)
        if not isinstance(inicio, datetime) or not isinstance(fin, datetime):
            motivos.append("inicio y fin: deben ser fecha y hora.")
        elif fin < inicio:
            motivos.append("fin: no puede ser anterior al inicio.")
        exigir(motivos)
        estacion = self._estaciones.obtener(clave_estacion)
        esperada = self._estacion_esperada(orden, numero_unidad)
        if esperada is None or esperada.clave != estacion.clave:
            raise SecuenciaInvalidaError(
                orden.id_orden, numero_unidad,
                esperada.clave if esperada else "ninguna (unidad terminada)",
                estacion.clave,
            )
        if orden.estado == _O.LIBERADA:
            self._transicion(orden, _O.EN_PROCESO)
            orden = replace(orden, estado=_O.EN_PROCESO)
        if (estacion.clave == self._estaciones.ultima().clave
                and not estacion.requiere_inspeccion):
            orden = replace(orden,
                            cantidad_terminada=orden.cantidad_terminada + 1)
        registro = RegistroProduccion(
            f"REG-{len(self._repo.listar(RegistroProduccion)) + 1:06d}",
            orden.id_orden, estacion.clave, numero_unidad, inicio, fin,
        )
        self._repo.guardar(orden)
        self._repo.agregar(registro)
        return registro

    def registrar_inspeccion(
        self,
        id_orden: str,
        numero_unidad: int,
        clave_estacion: str,
        resultado: str,
        observaciones: str = "",
    ) -> Inspeccion:
        """Registra el resultado de calidad del último paso de la unidad.

        Una unidad aprobada en la última estación cuenta como terminada.
        Una rechazada se reprocesa en la misma estación (RN-P3-03).

        Raises:
            OperacionNoPermitidaError: La orden no está en proceso.
            ValidacionError: Estación sin inspección, resultado inválido,
                rechazo sin observaciones o sin un paso por inspeccionar.
        """
        orden = self.obtener(id_orden)
        if orden.estado != _O.EN_PROCESO:
            raise OperacionNoPermitidaError(
                f"{orden.id_orden}: solo se inspecciona una orden en "
                "proceso."
            )
        estacion = self._estaciones.obtener(clave_estacion)
        resultado = limpiar_texto(resultado).lower()
        observaciones = limpiar_texto(observaciones)
        motivos = self._motivos_unidad(orden, numero_unidad)
        if not estacion.requiere_inspeccion:
            motivos.append(f"{estacion.clave}: no lleva inspección.")
        if resultado not in RESULTADOS:
            motivos.append("resultado: debe ser aprobado o rechazado.")
        if resultado == "rechazado" and not observaciones:
            motivos.append("observaciones: obligatorias en un rechazo.")
        if not motivos:
            pendiente = self._pendiente_inspeccion(orden, numero_unidad)
            if pendiente is None or pendiente.clave != estacion.clave:
                motivos.append(
                    f"unidad {numero_unidad}: no tiene un paso en "
                    f"{estacion.clave} por inspeccionar."
                )
        exigir(motivos)
        inspeccion = Inspeccion(
            f"INS-{len(self._repo.listar(Inspeccion)) + 1:06d}",
            orden.id_orden, estacion.clave, numero_unidad, resultado,
            observaciones, self._reloj(),
        )
        self._repo.agregar(inspeccion)
        if (resultado == "aprobado"
                and estacion.clave == self._estaciones.ultima().clave):
            self._repo.guardar(replace(
                orden, cantidad_terminada=orden.cantidad_terminada + 1
            ))
        return inspeccion

    def avance(self, id_orden: str) -> dict[str, object]:
        """Resumen: unidades por estación, aprobadas y rechazadas.

        ``por_estacion`` cuenta las unidades distintas que ya pasaron
        por cada estación.
        """
        orden = self.obtener(id_orden)
        pasos = self._pasos(orden.id_orden)
        inspecciones = self._inspecciones(orden.id_orden)
        return {
            "estado": orden.estado.value,
            "cantidad": orden.cantidad,
            "terminadas": orden.cantidad_terminada,
            "por_estacion": {
                e.clave: len({p.numero_unidad for p in pasos
                              if p.clave_estacion == e.clave})
                for e in self._estaciones.listar()
            },
            "aprobadas": sum(i.resultado == "aprobado"
                             for i in inspecciones),
            "rechazadas": sum(i.resultado == "rechazado"
                              for i in inspecciones),
        }

    # --- Internos -----------------------------------------------------------
    def _transicion(self, orden: OrdenProduccion, nuevo: EstadoOrden) -> None:
        validar_transicion(orden.estado, nuevo, TRANSICIONES_ORDEN,
                           PROHIBICIONES_ORDEN)

    def _pasos(
        self, id_orden: str, unidad: int | None = None
    ) -> list[RegistroProduccion]:
        return [
            r for r in self._repo.listar(RegistroProduccion)
            if r.id_orden == id_orden
            and (unidad is None or r.numero_unidad == unidad)
        ]

    def _inspecciones(
        self, id_orden: str, unidad: int | None = None
    ) -> list[Inspeccion]:
        return [
            i for i in self._repo.listar(Inspeccion)
            if i.id_orden == id_orden
            and (unidad is None or i.numero_unidad == unidad)
        ]

    def _pendiente_inspeccion(
        self, orden: OrdenProduccion, unidad: int
    ) -> Estacion | None:
        """Estación del último paso si espera inspección; si no, None.

        Cada paso por una estación con inspección lleva exactamente una
        inspección, así que basta comparar cuántos hay de cada uno.
        """
        pasos = self._pasos(orden.id_orden, unidad)
        if not pasos:
            return None
        estacion = self._estaciones.obtener(pasos[-1].clave_estacion)
        if not estacion.requiere_inspeccion:
            return None
        en_estacion = [p for p in pasos
                       if p.clave_estacion == estacion.clave]
        inspeccionados = [
            i for i in self._inspecciones(orden.id_orden, unidad)
            if i.clave_estacion == estacion.clave
        ]
        return estacion if len(inspeccionados) < len(en_estacion) else None

    def _estacion_esperada(
        self, orden: OrdenProduccion, unidad: int
    ) -> Estacion | None:
        """Estación donde debe ir el siguiente paso de la unidad.

        Raises:
            UnidadNoConformeError: El último paso espera su inspección.
        """
        pasos = self._pasos(orden.id_orden, unidad)
        if not pasos:
            return self._estaciones.primera()
        ultima = self._estaciones.obtener(pasos[-1].clave_estacion)
        if self._pendiente_inspeccion(orden, unidad) is not None:
            raise UnidadNoConformeError(orden.id_orden, unidad,
                                        ultima.clave)
        if ultima.requiere_inspeccion:
            resultado = [
                i for i in self._inspecciones(orden.id_orden, unidad)
                if i.clave_estacion == ultima.clave
            ][-1].resultado
            if resultado == "rechazado":
                return ultima  # reproceso en la misma estación
        return self._estaciones.siguiente(ultima.clave)

    def _motivos_unidad(
        self, orden: OrdenProduccion, unidad: object
    ) -> list[str]:
        motivos = motivos_numero(unidad, "numero_unidad", entero=True)
        if not motivos and unidad > orden.cantidad:  # type: ignore
            motivos.append(
                f"numero_unidad: la orden tiene {orden.cantidad} unidades."
            )
        return motivos

    def _motivos_producto(self, clave: str) -> list[str]:
        try:
            self._productos.verificar_fabricable(clave)
        except ValidacionError as error:
            return [f"clave_producto: {m}" for m in error.motivos]
        except RegistroNoEncontradoError:
            return [f"clave_producto: {clave} no existe."]
        return []

    def _motivos_pedido(self, folio: str, clave_producto: str) -> list[str]:
        """RN-INT-01: pedido existente, mismo producto, aún sin fabricar."""
        pedido = self._repo.buscar(Pedido, folio)
        if pedido is None:
            return [f"id_pedido: {folio} no existe."]
        motivos = []
        if pedido.clave_producto != clave_producto:
            motivos.append(
                f"id_pedido: {folio} es de {pedido.clave_producto}, no de "
                f"{clave_producto}."
            )
        if pedido.estado not in (EstadoPedido.PENDIENTE,
                                 EstadoPedido.EN_PRODUCCION):
            motivos.append(
                f"id_pedido: {folio} está {pedido.estado.value}."
            )
        return motivos

    def _siguiente_id(self) -> str:
        numero = len(self._repo.listar(OrdenProduccion)) + 1
        while self._repo.buscar(OrdenProduccion, f"OP-{numero:04d}"):
            numero += 1
        return f"OP-{numero:04d}"
