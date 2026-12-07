"""P3 — Estaciones de la línea y capacidad (Capítulo 2, 2.4.3).

La línea tiene seis estaciones en serie. La más lenta (el cuello de
botella) marca el tiempo de ciclo: sale una unidad cada ``ciclo`` minutos
cuando la línea está llena (RN-P3-10). Los cálculos siguen el análisis
de capacidad del Capítulo 1 (1.3.3 y 1.4.7).
"""
from __future__ import annotations

from .excepciones import ValidacionError
from .modelos import Estacion
from .repositorio import Repositorio
from .validaciones import exigir, limpiar_clave, motivos_numero


class GestorEstaciones:
    """Secuencia de estaciones y cálculos de capacidad de la línea."""

    def __init__(self, repositorio: Repositorio) -> None:
        self._repo = repositorio

    # --- Secuencia ----------------------------------------------------------
    def listar(self) -> list[Estacion]:
        """Estaciones activas ordenadas por secuencia."""
        activas = [e for e in self._repo.listar(Estacion) if e.activa]
        return sorted(activas, key=lambda e: e.secuencia)

    def obtener(self, clave: str) -> Estacion:
        """Busca por clave (se limpia antes de buscar).

        Raises:
            RegistroNoEncontradoError: La clave no existe.
        """
        return self._repo.obtener(Estacion, limpiar_clave(clave))

    def primera(self) -> Estacion:
        """Estación donde empieza toda unidad (EST-01)."""
        return self._linea()[0]

    def ultima(self) -> Estacion:
        """Estación donde termina toda unidad (EST-06)."""
        return self._linea()[-1]

    def siguiente(self, clave: str) -> Estacion | None:
        """Estación que sigue en la secuencia; ``None`` tras la última.

        Raises:
            RegistroNoEncontradoError: La clave no existe.
        """
        actual = self.obtener(clave)
        posteriores = [
            e for e in self._linea() if e.secuencia > actual.secuencia
        ]
        return posteriores[0] if posteriores else None

    # --- Capacidad ----------------------------------------------------------
    def tiempo_flujo(self) -> float:
        """Minutos que tarda una unidad en recorrer toda la línea (50)."""
        return sum(e.tiempo_estandar_min for e in self._linea())

    def tiempo_ciclo(self) -> float:
        """Mayor tiempo estándar: cada cuánto sale una unidad (12 min)."""
        return self.cuello_botella_estandar().tiempo_estandar_min

    def cuello_botella_estandar(self) -> Estacion:
        """Estación con el mayor tiempo estándar (EST-03)."""
        return max(self._linea(), key=lambda e: e.tiempo_estandar_min)

    def capacidad_teorica(self) -> float:
        """Unidades por hora con la línea llena: 60 / ciclo (5 u/h)."""
        return 60 / self.tiempo_ciclo()

    def tiempo_estimado(self, cantidad: int) -> tuple[float, float]:
        """Trabajo acumulado y tiempo transcurrido ideal, en minutos.

        El trabajo acumulado suma los minutos de todas las unidades
        (``n × flujo``). El tiempo transcurrido supone la línea en serie:
        la primera unidad tarda ``flujo`` y cada una de las demás sale
        ``ciclo`` minutos después: ``flujo + (n - 1) × ciclo``. Para las
        20 unidades de PED-0101 da (1000, 278).

        Raises:
            ValidacionError: Cantidad no entera positiva.
        """
        exigir(motivos_numero(cantidad, "cantidad", entero=True))
        flujo = self.tiempo_flujo()
        return (cantidad * flujo,
                flujo + (cantidad - 1) * self.tiempo_ciclo())

    # --- Internos -----------------------------------------------------------
    def _linea(self) -> list[Estacion]:
        linea = self.listar()
        if not linea:
            raise ValidacionError("No hay estaciones activas en la línea.")
        return linea
