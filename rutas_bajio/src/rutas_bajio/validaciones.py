"""Reglas de limpieza y validación, compartidas por alta manual y lote.

Convención: ``limpiar_*`` sólo corrige formato y nunca falla;
``convertir_*`` limpia, valida y devuelve el valor tipado, o lanza
``ValidacionError`` con el motivo que irá al reporte de rechazos.
"""
from __future__ import annotations

import re
from collections.abc import Callable, Mapping
from datetime import date, datetime

from .estados import ESTADO_INICIAL, EstadoPedido
from .excepciones import ValidacionError

Regla = Callable[[object], object]

CANTIDAD_MAXIMA = 30_000  # capacidad de la unidad de reparto (piezas)
FORMATOS_FECHA = ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y")
# Decisión de diseño: el guion "-" es el único carácter especial permitido
# en folios y claves (ej. PED-0001, CLI-001, LEO-MTY), siempre entre letras
# o dígitos: no al inicio, al final ni repetido ("PED--1", "-PED1").
_PATRON_CLAVE = re.compile(r"[A-Z0-9]+(?:-[A-Z0-9]+)*")
_SEPARADORES_TELEFONO = re.compile(r"[\s().-]")
_VERDADEROS = frozenset({"si", "sí", "true", "1"})
_FALSOS = frozenset({"no", "false", "0"})

# Textos del reporte de rechazos: una sola fuente para código y pruebas.
MOTIVOS: dict[str, str] = {
    "folio": (
        "folio inválido: está vacío o contiene caracteres especiales "
        "(sólo se permite '-')."
    ),
    "clave_cliente": (
        "clave_cliente no encontrada en catálogo de Clientes "
        "o se encuentra inactivo."
    ),
    "clave_ruta": (
        "clave_ruta no encontrada en catálogo de Rutas "
        "o la ruta no está vigente."
    ),
    "ruta_requerida": (
        "clave_ruta obligatoria para pedidos en_transito o entregado."
    ),
    "cantidad": (
        "cantidad inválida: debe ser un entero mayor a 0 "
        f"y no exceder {CANTIDAD_MAXIMA:,}."
    ),
    "fecha": "fecha inválida o anterior a la fecha de registro.",
    "mismo_lugar": "origen y destino no pueden ser iguales.",
    "columnas": "número de valores distinto al de columnas del encabezado.",
    "telefono": "telefono inválido: deben ser 10 dígitos.",
    "distancia_km": "distancia_km inválida: debe ser un número mayor a 0.",
    "referencia_inexistente": (
        "clave_cliente o clave_ruta no existe en los catálogos cargados."
    ),
}


# --- Limpieza (nunca falla) -------------------------------------------------
def limpiar_texto(valor: object) -> str:
    """Quita espacios extremos y repetidos; ``None`` -> ''."""
    return "" if valor is None else " ".join(str(valor).split())


def limpiar_clave(valor: object) -> str:
    """Texto limpio en mayúsculas (' leo-mty ' -> 'LEO-MTY')."""
    return limpiar_texto(valor).upper()


def limpiar_lugar(valor: object) -> str:
    """Texto limpio en formato título (' san  luis ' -> 'San Luis')."""
    return limpiar_texto(valor).title()


# --- Conversión con validación (lanza ValidacionError) ---------------------
def convertir_obligatorio(
    valor: object,
    campo: str,
    limpiador: Callable[[object], str] = limpiar_texto,
) -> str:
    """Aplica ``limpiador`` y exige que el resultado no quede vacío."""
    texto = limpiador(valor)
    if not texto:
        raise ValidacionError(f"{campo} vacío: es obligatorio.")
    return texto


def convertir_folio(valor: object) -> str:
    """Folio en mayúsculas: letras, dígitos y guion (ej. PED-0001)."""
    folio = limpiar_clave(valor)
    if not _PATRON_CLAVE.fullmatch(folio):
        raise ValidacionError(MOTIVOS["folio"])
    return folio


def convertir_clave(valor: object, campo: str) -> str:
    """Clave de catálogo en mayúsculas: letras, dígitos y guion."""
    clave = limpiar_clave(valor)
    if not _PATRON_CLAVE.fullmatch(clave):
        raise ValidacionError(
            f"{campo} inválida: use letras, dígitos y '-' (ej. CLI-001)."
        )
    return clave


def convertir_booleano(valor: object, campo: str) -> bool:
    """Acepta bool o texto si/no, true/false, 1/0."""
    if isinstance(valor, bool):
        return valor
    texto = limpiar_texto(valor).lower()
    if texto in _VERDADEROS:
        return True
    if texto in _FALSOS:
        return False
    raise ValidacionError(f"{campo} inválido: use si/no.")


def convertir_telefono(valor: object) -> str:
    """Quita espacios, guiones, puntos y paréntesis; exige 10 dígitos."""
    digitos = _SEPARADORES_TELEFONO.sub("", limpiar_texto(valor))
    if not (len(digitos) == 10 and digitos.isdigit()):
        raise ValidacionError(MOTIVOS["telefono"])
    return digitos


def convertir_distancia(valor: object) -> float:
    """Quita comas, espacios y 'km' ('1,250.5 km' -> 1250.5); mayor a 0."""
    texto = limpiar_texto(valor).lower().removesuffix("km")
    try:
        distancia = float(texto.replace(",", "").replace(" ", ""))
    except ValueError:
        raise ValidacionError(MOTIVOS["distancia_km"]) from None
    if not 0 < distancia < float("inf"):
        raise ValidacionError(MOTIVOS["distancia_km"])
    return round(distancia, 2)


def convertir_cantidad(valor: object) -> int:
    """Quita comas/espacios ('1,200' -> 1200); entero en (0, máximo]."""
    texto = limpiar_texto(valor).replace(",", "").replace(" ", "")
    try:
        numero = float(texto)
    except ValueError:
        raise ValidacionError(MOTIVOS["cantidad"]) from None
    if not numero.is_integer() or not 0 < numero <= CANTIDAD_MAXIMA:
        raise ValidacionError(MOTIVOS["cantidad"])
    return int(numero)


def convertir_fecha(valor: object, fecha_registro: date) -> date:
    """Estandariza a AAAA-MM-DD; no puede ser anterior a ``fecha_registro``."""
    fecha: date | None = None
    if isinstance(valor, datetime):
        fecha = valor.date()
    elif isinstance(valor, date):
        fecha = valor
    else:
        texto = limpiar_texto(valor)
        for formato in FORMATOS_FECHA:
            try:
                fecha = datetime.strptime(texto, formato).date()
                break
            except ValueError:
                continue
    if fecha is None or fecha < fecha_registro:
        raise ValidacionError(MOTIVOS["fecha"])
    return fecha


def convertir_estado(valor: object) -> EstadoPedido:
    """Vacío -> estado inicial (pendiente); otro texto se normaliza."""
    if isinstance(valor, EstadoPedido):
        return valor
    texto = limpiar_texto(valor)
    return EstadoPedido.normalizar(texto) if texto else ESTADO_INICIAL


# --- Aplicación de reglas por registro --------------------------------------
def aplicar_reglas(
    datos: Mapping[str, object], reglas: Mapping[str, Regla]
) -> tuple[dict[str, object], list[str]]:
    """Aplica cada regla a su campo sin detenerse en el primer error.

    Returns:
        (campos válidos ya tipados, motivos de rechazo acumulados).
    """
    limpio: dict[str, object] = {}
    motivos: list[str] = []
    for campo, regla in reglas.items():
        try:
            limpio[campo] = regla(datos.get(campo))
        except ValidacionError as error:
            motivos.extend(error.motivos)
    return limpio, motivos


def motivos_lugares(campos: Mapping[str, object]) -> list[str]:
    """Regla cruzada: origen y destino deben ser distintos."""
    origen = campos.get("origen")
    if origen and origen == campos.get("destino"):
        return [MOTIVOS["mismo_lugar"]]
    return []


def limpiar_pedido(
    datos: Mapping[str, object], fecha_registro: date
) -> tuple[dict[str, object], list[str]]:
    """Reglas de campo del pedido (las FK las revisa el gestor)."""
    reglas: dict[str, Regla] = {
        "folio": convertir_folio,
        "clave_cliente": limpiar_clave,
        "producto": lambda v: convertir_obligatorio(v, "producto"),
        "cantidad": convertir_cantidad,
        "origen": lambda v: convertir_obligatorio(v, "origen", limpiar_lugar),
        "destino": lambda v: convertir_obligatorio(
            v, "destino", limpiar_lugar
        ),
        "fecha": lambda v: convertir_fecha(v, fecha_registro),
        "estado": convertir_estado,
        "clave_ruta": limpiar_clave,
    }
    campos, motivos = aplicar_reglas(datos, reglas)
    return campos, motivos + motivos_lugares(campos)


REGLAS_CLIENTE: dict[str, Regla] = {
    "clave_cliente": lambda v: convertir_clave(v, "clave_cliente"),
    "nombre": lambda v: convertir_obligatorio(v, "nombre"),
    "ciudad": lambda v: convertir_obligatorio(v, "ciudad", limpiar_lugar),
    "telefono": convertir_telefono,
    "activo": lambda v: convertir_booleano(v, "activo"),
}

REGLAS_RUTA: dict[str, Regla] = {
    "clave_ruta": lambda v: convertir_clave(v, "clave_ruta"),
    "origen": lambda v: convertir_obligatorio(
        v, "origen", limpiar_lugar
    ),
    "destino": lambda v: convertir_obligatorio(v, "destino", limpiar_lugar),
    "distancia_km": convertir_distancia,
    "tiempo_estimado": lambda v: convertir_obligatorio(v, "tiempo_estimado"),
    "transportista": lambda v: convertir_obligatorio(v, "transportista"),
    "vigente": lambda v: convertir_booleano(v, "vigente"),
}
