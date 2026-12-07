# Prototipo integrado — Gabinetes Bajío

Prototipo del flujo completo **P1 → P2 → P3** diseñado en el Capítulo 2 de la
documentación: un pedido genera una orden de producción, la orden consume
materia prima del inventario, las unidades pasan por las estaciones con sus
inspecciones de calidad y el pedido queda listo para su envío.

Usa **datos de prueba en memoria** (el caso PED-0101 del Capítulo 1), sin base
de datos. El acceso a los datos está detrás del contrato `Repositorio`: hoy lo
cumple `RepositorioMemoria` y más adelante puede cumplirlo una clase que use
una base de datos o una API, sin cambiar las reglas de negocio.

## Estructura

```
prototipo_integrado/
├── src/gabinetes_bajio/
│   ├── excepciones.py    Jerarquía con raíz GabinetesBajioError (2.7)
│   ├── estados.py        Máquinas de estado del pedido y de la orden (2.6)
│   ├── modelos.py        Entidades de P1, P2 y P3 (2.2 y 2.3)
│   ├── validaciones.py   Limpieza y validación compartidas
│   ├── repositorio.py    Contrato Repositorio y RepositorioMemoria
│   ├── datos_demo.py     Datos de prueba del caso PED-0101
│   ├── inventario.py     P1: GestorInventario
│   ├── pedidos.py        P2: GestorPedidos (estados ampliados y guardas)
│   ├── productos.py      P3: GestorProductos (lista de materiales)
│   ├── estaciones.py     P3: GestorEstaciones (secuencia y capacidad)
│   ├── ordenes.py        P3: GestorOrdenes (liberación, pasos, inspección)
│   ├── sistema.py        Fachada SistemaGabinetesBajio (integración 2.5.4)
│   ├── demo.py           Recorrido completo del caso PED-0101
│   └── __main__.py       python -m gabinetes_bajio
└── tests/                Pruebas pytest
```

## Avance

- [x] Base: modelos, estados, excepciones, repositorio y datos de prueba
- [x] P1 — Inventario: movimientos, existencia nunca negativa, descuento todo o nada
- [x] P2 — Pedidos con los estados `en_produccion` y `listo_para_envio`
- [x] P3 — Órdenes de producción, estaciones, inspecciones y capacidad
- [x] Flujo integrado y demostración (`python -m gabinetes_bajio`)

Cada gestor escribe solo sus propias entidades. Las operaciones que tocan
dos módulos pasan por la fachada `SistemaGabinetesBajio`, que verifica
todo antes de aplicar cambios para no dejar cambios parciales.

## Instalación y pruebas

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
pytest
```

## Demostración

```powershell
python -m gabinetes_bajio
```

Recorre PED-0101 de principio a fin: capacidad de la línea, una
transición prohibida, la liberación de OP-0101 con la alerta de pintura
(70 L, bajo su mínimo de 100 L), las 20 unidades por las seis estaciones
con un rechazo y su reproceso, y el envío hasta `entregado`. La última
unidad sale a los 278 min, igual que el tiempo estimado: el reproceso en
EST-04 no retrasa la entrega porque esa estación no es el cuello de
botella.

## Ejemplos

Flujo integrado con la fachada:

```python
from gabinetes_bajio import SistemaGabinetesBajio

sistema = SistemaGabinetesBajio()          # datos del caso PED-0101
sistema.generar_orden_para_pedido("PED-0101", id_orden="OP-0101")
resultado = sistema.liberar_orden("OP-0101")
print(resultado.pedido.estado.value)       # en_produccion
print([m.clave for m in resultado.alertas])  # ['MP-PIN-7035']
```

Solo el inventario:

```python
from gabinetes_bajio import GestorInventario, crear_repositorio_demo

inventario = GestorInventario(crear_repositorio_demo())
inventario.descontar(
    {"MP-LAM-20": 120, "MP-TOR-14": 320, "MP-PIN-7035": 10, "MP-CAB-12": 60},
    id_orden="OP-0101",
)
print([m.clave for m in inventario.bajo_minimo()])  # ['MP-PIN-7035']
```

Capacidad de la línea (cuello de botella en EST-03, 12 min):

```python
from gabinetes_bajio import GestorEstaciones, crear_repositorio_demo

estaciones = GestorEstaciones(crear_repositorio_demo())
print(estaciones.capacidad_teorica())   # 5.0 unidades por hora
print(estaciones.tiempo_estimado(20))   # (1000, 278): trabajo y transcurrido
```
