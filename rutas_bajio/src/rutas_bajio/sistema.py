"""Fachada que une persistencia, gestores y carga por lote."""
from __future__ import annotations

from collections.abc import Callable
from datetime import date, datetime
from pathlib import Path

from .carga_lote import CargadorLote, ResultadoLote, escribir_reporte
from .gestores import GestorClientes, GestorPedidos, GestorRutas
from .modelos import Cliente, Rechazo, RegistroAuditoria, Ruta
from .repositorio import RepositorioCSV


class SistemaRutasBajio:
    """Punto de entrada: ``clientes``, ``rutas`` y ``pedidos`` + archivos.

    Attributes:
        rechazos_carga: Pedidos de ``pedidos.csv`` descartados en la última
            carga por referir a un cliente o ruta inexistente.
    """

    ARCHIVO_REPORTE = "reporte_rechazos.csv"

    def __init__(
        self,
        directorio: str | Path,
        reloj: Callable[[], datetime] = datetime.now,
    ) -> None:
        self.repositorio = RepositorioCSV(directorio)
        self.clientes = GestorClientes(reloj=reloj)
        self.rutas = GestorRutas(reloj=reloj)
        self.pedidos = GestorPedidos(self.clientes, self.rutas, reloj)
        self.rechazos_carga: list[Rechazo] = []

    @classmethod
    def abrir(
        cls,
        directorio: str | Path,
        reloj: Callable[[], datetime] = datetime.now,
    ) -> SistemaRutasBajio:
        """Crea el sistema y carga los CSV existentes en ``directorio``.

        Raises:
            ArchivoInvalidoError: Algún CSV guardado está corrupto.
        """
        sistema = cls(directorio, reloj)
        sistema.cargar()
        return sistema

    @property
    def ruta_reporte(self) -> Path:
        """Ubicación de ``reporte_rechazos.csv``."""
        return self.repositorio.directorio / self.ARCHIVO_REPORTE

    def cargar(self) -> list[Rechazo]:
        """Carga los datos y restaura las auditorías correspondientes."""
        repo = self.repositorio

        # La auditoría se lee una vez y se reparte por la columna entidad.
        auditoria = repo.leer(RegistroAuditoria)

        def de(entidad: str) -> list[RegistroAuditoria]:
            return [r for r in auditoria if r.entidad == entidad]

        # Orden de carga: clientes -> rutas -> pedidos (Capítulo 1, 1.3).
        self.clientes.restaurar(repo.leer(Cliente), de("cliente"))
        self.rutas.restaurar(repo.leer(Ruta), de("ruta"))
        self.rechazos_carga = self.pedidos.restaurar(
            repo.leer_pedidos(), de("pedido")
        )
        return self.rechazos_carga

    def guardar(self) -> None:
        """Guarda los datos y las auditorías en los archivos CSV."""
        repo = self.repositorio

        repo.escribir(Cliente, self.clientes.listar())
        repo.escribir(Ruta, self.rutas.listar())
        repo.escribir_pedidos(self.pedidos.listar())
        repo.escribir(
            RegistroAuditoria,
            self.clientes.auditoria + self.rutas.auditoria
            + self.pedidos.auditoria,
        )

    def cargar_lote(
        self, ruta_csv: str | Path, *, fecha_registro: date | None = None
    ) -> ResultadoLote:
        """Procesa un lote y escribe ``reporte_rechazos.csv``.

        Raises:
            ArchivoInvalidoError: Problema de archivo; no se carga nada y no
                queda reporte (se borra el de un lote anterior).
        """
        self.ruta_reporte.unlink(missing_ok=True)
        resultado = CargadorLote(self.pedidos).cargar(
            ruta_csv, fecha_registro=fecha_registro
        )
        escribir_reporte(resultado.rechazos, self.ruta_reporte)
        return resultado
