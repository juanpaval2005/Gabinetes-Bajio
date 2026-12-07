"""Gestores CRUD: cada uno es la única puerta de escritura de su colección.

Los cambios pasan por los métodos públicos, que limpian, validan y (en
pedidos) auditan. Los catálogos se actualizan en su lugar para que los
pedidos que los referencian vean siempre el dato vigente (composición).
"""
from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from dataclasses import asdict, fields, replace
from datetime import date, datetime

from .estados import REQUIEREN_RUTA, EstadoPedido
from .excepciones import (
    OperacionNoPermitidaError,
    RegistroDuplicadoError,
    RegistroNoEncontradoError,
    TransicionInvalidaError,
    ValidacionError,
)
from .modelos import Cliente, Pedido, Rechazo, RegistroAuditoria, Ruta
from .validaciones import (
    MOTIVOS,
    REGLAS_CLIENTE,
    REGLAS_RUTA,
    aplicar_reglas,
    limpiar_clave,
    limpiar_pedido,
    motivos_lugares,
)


def _revisar_editables(
    cambios: Mapping[str, object], editables: frozenset[str]
) -> None:
    """Lanza ``OperacionNoPermitidaError`` si se pide un campo protegido."""
    protegidos = sorted(set(cambios) - editables)
    if protegidos:
        raise OperacionNoPermitidaError(
            f"Campos no editables: {', '.join(protegidos)}."
        )


def _copiar_campos(destino: Cliente | Ruta, origen: Cliente | Ruta) -> None:
    """Copia en ``destino`` los campos ya validados de ``origen``."""
    for campo in fields(origen):
        setattr(destino, campo.name, getattr(origen, campo.name))


def _evento(
    reloj: Callable[[], datetime],
    entidad: str,
    clave: str,
    accion: str,
    anterior: str = "",
    nuevo: str = "",
    detalle: str = "",
) -> RegistroAuditoria:
    """Crea un evento de auditoría con la hora del reloj inyectado."""
    return RegistroAuditoria(
        marca_tiempo=reloj().isoformat(timespec="seconds"),
        entidad=entidad,
        clave_registro=clave,
        accion=accion,
        estado_anterior=anterior,
        estado_nuevo=nuevo,
        detalle=detalle,
    )


def _accion_edicion(
    anterior: Mapping[str, object],
    despues: Mapping[str, object],
    campo: str,
) -> str:
    """``baja`` si el cambio desactiva el registro; si no ``actualizacion``."""
    if anterior.get(campo) is True and despues.get(campo) is False:
        return "baja"
    return "actualizacion"


class GestorClientes:
    """CRUD del catálogo de clientes (baja lógica con ``activo=False``)."""

    _EDITABLES = frozenset({"nombre", "ciudad", "telefono", "activo"})

    def __init__(
        self,
        clientes: Iterable[Cliente] = (),
        reloj: Callable[[], datetime] = datetime.now,
    ) -> None:
        self._clientes: dict[str, Cliente] = {}
        self._reloj = reloj
        self._auditoria: list[RegistroAuditoria] = []
        self.restaurar(clientes)

    def restaurar(
        self,
        clientes: Iterable[Cliente],
        auditoria: Iterable[RegistroAuditoria] = (),
    ) -> None:
        """Restaura los clientes y su historial de auditoría."""
        self._clientes = {
            c.clave_cliente: c for c in clientes
        }
        self._auditoria = list(auditoria)

    def crear(
        self,
        clave_cliente: str,
        nombre: str,
        ciudad: str,
        telefono: str,
        activo: bool = True,
    ) -> Cliente:
        """Da de alta un cliente.

        Raises:
            ValidacionError: Algún campo es inválido (acumula motivos).
            RegistroDuplicadoError: La clave ya existe.
        """
        cliente = self._normalizar(
            Cliente(clave_cliente, nombre, ciudad, telefono, activo)
        )

        if cliente.clave_cliente in self._clientes:
            raise RegistroDuplicadoError("Cliente", cliente.clave_cliente)

        self._clientes[cliente.clave_cliente] = cliente
        self._registrar_auditoria(
            cliente.clave_cliente, "alta", f"nombre={cliente.nombre}"
        )
        return cliente

    def obtener(self, clave_cliente: str) -> Cliente:
        """Busca por clave (se limpia antes de buscar).

        Raises:
            RegistroNoEncontradoError: La clave no existe.
        """
        cliente = self.buscar(clave_cliente)
        if cliente is None:
            raise RegistroNoEncontradoError(
                "Cliente", limpiar_clave(clave_cliente)
            )
        return cliente

    def _registrar_auditoria(
        self, clave_cliente: str, accion: str, detalle: str = ""
    ) -> None:
        """Registra una operación realizada sobre un cliente."""
        self._auditoria.append(
            _evento(self._reloj, "cliente", clave_cliente, accion,
                    detalle=detalle)
        )

    @property
    def auditoria(self) -> list[RegistroAuditoria]:
        """Devuelve una copia del historial de clientes."""
        return list(self._auditoria)

    def buscar(self, clave_cliente: str) -> Cliente | None:
        """Como :meth:`obtener`, pero devuelve ``None`` si no existe."""
        return self._clientes.get(limpiar_clave(clave_cliente))

    def listar(self, solo_activos: bool = False) -> list[Cliente]:
        """Devuelve los clientes; opcionalmente sólo los activos."""
        return [
            c for c in self._clientes.values() if c.activo or not solo_activos
        ]

    def actualizar(self, clave_cliente: str, **cambios: object) -> Cliente:
        """Modifica ``nombre``, ``ciudad``, ``telefono`` y/o ``activo``.

        Raises:
            RegistroNoEncontradoError: La clave no existe.
            OperacionNoPermitidaError: Se pidió cambiar la clave u otro campo.
            ValidacionError: El nuevo valor es inválido.
        """
        actual = self.obtener(clave_cliente)
        _revisar_editables(cambios, self._EDITABLES)
        anterior = {campo: getattr(actual, campo) for campo in cambios}
        _copiar_campos(actual, self._normalizar(replace(actual, **cambios)))
        despues = {campo: getattr(actual, campo) for campo in cambios}
        self._registrar_auditoria(
            actual.clave_cliente,
            _accion_edicion(anterior, despues, "activo"),
            f"antes={anterior}; despues={despues}",
        )
        return actual

    def eliminar(self, clave_cliente: str) -> Cliente:
        """Baja lógica: conserva el registro para no romper pedidos previos.

        Raises:
            RegistroNoEncontradoError: La clave no existe.
        """
        return self.actualizar(clave_cliente, activo=False)

    def esta_activo(self, clave_cliente: str) -> bool:
        """``True`` si la clave existe y el cliente está activo."""
        cliente = self.buscar(clave_cliente)
        return cliente is not None and cliente.activo

    @staticmethod
    def _normalizar(cliente: Cliente) -> Cliente:
        """Limpia y valida todos los campos, acumulando motivos."""
        campos, motivos = aplicar_reglas(asdict(cliente), REGLAS_CLIENTE)
        if motivos:
            raise ValidacionError(motivos)
        return Cliente(**campos)  # type: ignore[arg-type]


class GestorRutas:
    """CRUD del catálogo de rutas (baja lógica con ``vigente=False``)."""

    _EDITABLES = frozenset(
        {"origen", "destino", "distancia_km", "tiempo_estimado",
         "transportista", "vigente"}
    )

    def __init__(
        self,
        rutas: Iterable[Ruta] = (),
        reloj: Callable[[], datetime] = datetime.now,
    ) -> None:
        self._rutas: dict[str, Ruta] = {}
        self._reloj = reloj
        self._auditoria: list[RegistroAuditoria] = []
        self.restaurar(rutas)

    def restaurar(
        self,
        rutas: Iterable[Ruta],
        auditoria: Iterable[RegistroAuditoria] = (),
    ) -> None:
        """Reemplaza el contenido con registros ya guardados (CSV)."""
        self._rutas = {r.clave_ruta: r for r in rutas}
        self._auditoria = list(auditoria)

    @property
    def auditoria(self) -> list[RegistroAuditoria]:
        """Devuelve una copia del historial de rutas."""
        return list(self._auditoria)

    def _registrar_auditoria(
        self, clave_ruta: str, accion: str, detalle: str = ""
    ) -> None:
        """Registra una operación realizada sobre una ruta."""
        self._auditoria.append(
            _evento(self._reloj, "ruta", clave_ruta, accion, detalle=detalle)
        )

    def crear(
        self,
        clave_ruta: str,
        origen: str,
        destino: str,
        distancia_km: float | str,
        tiempo_estimado: str,
        transportista: str,
        vigente: bool = True,
    ) -> Ruta:
        """Da de alta una ruta.

        Raises:
            ValidacionError: Datos inválidos u origen igual a destino.
            RegistroDuplicadoError: La clave ya existe.
        """
        ruta = self._normalizar(
            Ruta(clave_ruta, origen, destino, distancia_km,  # type: ignore
                 tiempo_estimado, transportista, vigente)
        )
        if ruta.clave_ruta in self._rutas:
            raise RegistroDuplicadoError("Ruta", ruta.clave_ruta)
        self._rutas[ruta.clave_ruta] = ruta
        self._registrar_auditoria(
            ruta.clave_ruta, "alta", f"transportista={ruta.transportista}"
        )
        return ruta

    def obtener(self, clave_ruta: str) -> Ruta:
        """Busca por clave (se limpia antes de buscar).

        Raises:
            RegistroNoEncontradoError: La clave no existe.
        """
        ruta = self.buscar(clave_ruta)
        if ruta is None:
            raise RegistroNoEncontradoError("Ruta", limpiar_clave(clave_ruta))
        return ruta

    def buscar(self, clave_ruta: str) -> Ruta | None:
        """Como :meth:`obtener`, pero devuelve ``None`` si no existe."""
        return self._rutas.get(limpiar_clave(clave_ruta))

    def listar(self, solo_vigentes: bool = False) -> list[Ruta]:
        """Devuelve las rutas; opcionalmente sólo las vigentes."""
        return [
            r for r in self._rutas.values() if r.vigente or not solo_vigentes
        ]

    def actualizar(self, clave_ruta: str, **cambios: object) -> Ruta:
        """Modifica cualquier campo salvo la clave.

        Raises:
            RegistroNoEncontradoError: La clave no existe.
            OperacionNoPermitidaError: Se pidió cambiar la clave u otro campo.
            ValidacionError: El nuevo valor es inválido.
        """
        actual = self.obtener(clave_ruta)
        _revisar_editables(cambios, self._EDITABLES)
        anterior = {campo: getattr(actual, campo) for campo in cambios}
        _copiar_campos(actual, self._normalizar(replace(actual, **cambios)))
        despues = {campo: getattr(actual, campo) for campo in cambios}
        self._registrar_auditoria(
            actual.clave_ruta,
            _accion_edicion(anterior, despues, "vigente"),
            f"antes={anterior}; despues={despues}",
        )
        return actual  # mismo objeto: los pedidos ven el cambio

    def eliminar(self, clave_ruta: str) -> Ruta:
        """Baja lógica: la ruta deja de asignarse pero se conserva.

        Raises:
            RegistroNoEncontradoError: La clave no existe.
        """
        return self.actualizar(clave_ruta, vigente=False)

    def esta_vigente(self, clave_ruta: str) -> bool:
        """``True`` si la clave existe y la ruta está vigente."""
        ruta = self.buscar(clave_ruta)
        return ruta is not None and ruta.vigente

    @staticmethod
    def _normalizar(ruta: Ruta) -> Ruta:
        """Limpia y valida todos los campos, acumulando motivos."""
        campos, motivos = aplicar_reglas(asdict(ruta), REGLAS_RUTA)
        motivos += motivos_lugares(campos)
        if motivos:
            raise ValidacionError(motivos)
        return Ruta(**campos)  # type: ignore[arg-type]


class GestorPedidos:
    """CRUD de pedidos: aplica la máquina de estados y registra auditoría."""

    _EDITABLES = frozenset(
        {"clave_cliente", "producto", "cantidad", "origen", "destino",
         "fecha", "clave_ruta"}
    )

    def __init__(
        self,
        clientes: GestorClientes,
        rutas: GestorRutas,
        reloj: Callable[[], datetime] = datetime.now,
    ) -> None:
        self._clientes = clientes
        self._rutas = rutas
        self._reloj = reloj
        self._pedidos: dict[str, Pedido] = {}
        self._auditoria: list[RegistroAuditoria] = []

    def restaurar(
        self,
        registros: Iterable[tuple[int, Mapping[str, object]]],
        auditoria: Iterable[RegistroAuditoria] = (),
    ) -> list[Rechazo]:
        """Reconstruye pedidos de ``pedidos.csv`` enlazando sus objetos.

        Requiere los catálogos ya cargados (orden: clientes, rutas, pedidos).
        Un pedido cuyo cliente o ruta no existe se rechaza y se devuelve.

        Args:
            registros: (número de línea, valores ya tipados por columna).
            auditoria: Historial guardado.
        """
        self._pedidos = {}
        rechazos: list[Rechazo] = []
        for numero_linea, registro in registros:
            campos = dict(registro)
            cliente = self._clientes.buscar(str(campos.pop("clave_cliente")))
            clave_ruta = str(campos.pop("clave_ruta"))
            ruta = self._rutas.buscar(clave_ruta) if clave_ruta else None
            if cliente is None or (clave_ruta and ruta is None):
                rechazos.append(Rechazo(
                    numero_linea, str(campos["folio"]),
                    MOTIVOS["referencia_inexistente"],
                ))
                continue
            pedido = Pedido(cliente=cliente, ruta=ruta, **campos)
            self._pedidos[pedido.folio] = pedido
        self._auditoria = list(auditoria)
        return rechazos

    # --- Create / Read ------------------------------------------------------
    def crear(
        self,
        datos: Mapping[str, object],
        *,
        fecha_registro: date | None = None,
        origen: str = "manual",
    ) -> Pedido:
        """Registra un pedido a partir de datos crudos (texto o tipados).

        Args:
            datos: Valor por columna (claves de cliente y ruta, no objetos);
                ``estado`` vacío -> pendiente.
            fecha_registro: Fecha mínima para ``fecha`` (hoy por omisión).
            origen: Etiqueta para auditoría ('manual' o 'carga_lote').

        Raises:
            ValidacionError: Algún campo o llave foránea es inválido.
            RegistroDuplicadoError: El folio ya existe.
        """
        pedido = self._construir(datos, fecha_registro or date.today())
        if pedido.folio in self._pedidos:
            raise RegistroDuplicadoError("Pedido", pedido.folio)
        self._pedidos[pedido.folio] = pedido
        self._auditar(pedido, "alta", "", f"origen={origen}")
        return pedido

    def obtener(self, folio: str) -> Pedido:
        """Busca por folio (se limpia antes de buscar).

        Raises:
            RegistroNoEncontradoError: El folio no existe.
        """
        clave = limpiar_clave(folio)
        try:
            return self._pedidos[clave]
        except KeyError:
            raise RegistroNoEncontradoError("Pedido", clave) from None

    def listar(
        self,
        estado: EstadoPedido | str | None = None,
        clave_cliente: str | None = None,
    ) -> list[Pedido]:
        """Devuelve los pedidos, con filtros opcionales por estado/cliente."""
        filtro_estado = (
            None if estado is None else EstadoPedido.normalizar(estado)
        )
        filtro_cliente = (
            None if clave_cliente is None else limpiar_clave(clave_cliente)
        )
        return [
            p for p in self._pedidos.values()
            if filtro_estado in (None, p.estado)
            and filtro_cliente in (None, p.clave_cliente)
        ]

    def historial(self, folio: str) -> list[RegistroAuditoria]:
        """Eventos de auditoría del pedido, en orden cronológico.

        Raises:
            RegistroNoEncontradoError: El folio no existe.
        """
        clave = self.obtener(folio).folio
        return [r for r in self._auditoria if r.clave_registro == clave]

    @property
    def auditoria(self) -> list[RegistroAuditoria]:
        """Copia del historial completo (para persistirlo)."""
        return list(self._auditoria)

    # --- Update -------------------------------------------------------------
    def actualizar(
        self,
        folio: str,
        *,
        fecha_registro: date | None = None,
        **cambios: object,
    ) -> Pedido:
        """Modifica datos (nunca el estado) de un pedido pendiente.

        Raises:
            RegistroNoEncontradoError: El folio no existe.
            OperacionNoPermitidaError: Se pidió ``estado``/``folio`` o el
                pedido ya no está pendiente.
            ValidacionError: Los nuevos datos son inválidos.
        """
        actual = self.obtener(folio)
        if "estado" in cambios:
            raise OperacionNoPermitidaError(
                "El estado no se edita directamente; use cambiar_estado()."
            )
        _revisar_editables(cambios, self._EDITABLES)
        if actual.estado is not EstadoPedido.PENDIENTE:
            raise OperacionNoPermitidaError(
                f"Sólo se editan pedidos pendientes; '{actual.folio}' está "
                f"{actual.estado.value}."
            )
        limite = fecha_registro or date.today()
        if "fecha" not in cambios:  # la fecha ya aceptada no se re-evalúa
            limite = min(limite, actual.fecha)
        nuevo = self._construir({**actual.a_registro(), **cambios}, limite)
        self._pedidos[nuevo.folio] = nuevo
        self._auditar(
            nuevo, "actualizacion", actual.estado.value,
            "campos=" + ",".join(sorted(cambios)),
        )
        return nuevo

    def cambiar_estado(
        self, folio: str, nuevo: EstadoPedido | str, detalle: str = ""
    ) -> Pedido:
        """Único camino para cambiar el estado de un pedido.

        Raises:
            RegistroNoEncontradoError: El folio no existe.
            ValidacionError: ``nuevo`` no es un estado reconocido.
            TransicionInvalidaError: La tabla o una guarda lo prohíben.
        """
        actual = self.obtener(folio)
        candidato = actual.transicionar(EstadoPedido.normalizar(nuevo))
        self._verificar_guardas(candidato)
        self._pedidos[candidato.folio] = candidato  # sólo si todo pasó
        self._auditar(candidato, "cambio_estado", actual.estado.value, detalle)
        return candidato

    def despachar(self, folio: str) -> Pedido:
        """pendiente -> en_transito (autoriza salida a reparto)."""
        return self.cambiar_estado(
            folio, EstadoPedido.EN_TRANSITO, "salida a reparto autorizada"
        )

    def entregar(self, folio: str) -> Pedido:
        """en_transito -> entregado (recepción confirmada)."""
        return self.cambiar_estado(
            folio, EstadoPedido.ENTREGADO, "recepción confirmada"
        )

    # --- Delete (baja lógica) -----------------------------------------------
    def cancelar(
        self, folio: str, motivo: str = "cancelación solicitada"
    ) -> Pedido:
        """pendiente -> cancelado. No hay borrado físico: se conserva."""
        return self.cambiar_estado(folio, EstadoPedido.CANCELADO, motivo)

    # --- Internos -----------------------------------------------------------
    def _construir(
        self, datos: Mapping[str, object], fecha_registro: date
    ) -> Pedido:
        """Reglas de campo + llaves foráneas; enlaza objetos del catálogo.

        Raises:
            ValidacionError: Con todos los motivos acumulados.
        """
        campos, motivos = limpiar_pedido(datos, fecha_registro)
        cliente = self._clientes.buscar(str(campos.pop("clave_cliente", "")))
        clave_ruta = str(campos.pop("clave_ruta", ""))
        ruta = self._rutas.buscar(clave_ruta) if clave_ruta else None
        if cliente is None or not cliente.activo:
            motivos.append(MOTIVOS["clave_cliente"])
        if clave_ruta and (ruta is None or not ruta.vigente):
            motivos.append(MOTIVOS["clave_ruta"])
        if not clave_ruta and campos.get("estado") in REQUIEREN_RUTA:
            motivos.append(MOTIVOS["ruta_requerida"])
        if motivos:
            raise ValidacionError(motivos)
        return Pedido(cliente=cliente, ruta=ruta, **campos)  # type: ignore

    @staticmethod
    def _verificar_guardas(pedido: Pedido) -> None:
        """Guarda de en_transito: cliente activo y ruta vigente asignada."""
        if pedido.estado is not EstadoPedido.EN_TRANSITO:
            return
        if not (
            pedido.cliente.activo
            and pedido.ruta is not None
            and pedido.ruta.vigente
        ):
            raise TransicionInvalidaError(
                EstadoPedido.PENDIENTE.value,
                EstadoPedido.EN_TRANSITO.value,
                "requiere cliente activo y ruta vigente asignada",
            )

    def _auditar(
        self, pedido: Pedido, accion: str, anterior: str, detalle: str
    ) -> None:
        """Agrega un evento al historial con la hora del reloj inyectado."""
        self._auditoria.append(
            _evento(self._reloj, "pedido", pedido.folio, accion, anterior,
                    pedido.estado.value, detalle)
        )
