# Rutas del Bajío — Módulo P2 (Pedidos y logística)

CRUD de **clientes, rutas y pedidos** con máquina de estados, carga por lote CSV,
auditoría y pruebas **pytest**. Los datos se guardan en archivos CSV locales; no hay
base de datos ni interfaz gráfica.

## Estructura

```
rutas_bajio/
├── notebooks/CRUD_Rutas_Bajio.ipynb   Notebook de Colab (documentación y demostración)
├── src/rutas_bajio/
│   ├── excepciones.py    Errores del dominio
│   ├── estados.py        EstadoPedido y tabla de transiciones
│   ├── modelos.py        Cliente, Ruta, Pedido, RegistroAuditoria, Rechazo
│   ├── validaciones.py   Limpieza y validación compartidas
│   ├── gestores.py       GestorClientes, GestorRutas, GestorPedidos
│   ├── carga_lote.py     Carga de pedidos desde CSV y reporte de rechazos
│   ├── repositorio.py    Lectura y escritura atómica de los CSV
│   └── sistema.py        Fachada SistemaRutasBajio
└── tests/                Criterios C-01 a C-08, CT-01 a CT-12 y pruebas complementarias
```

El código de `src/` y `tests/` es la versión vigente. El notebook genera esos mismos
archivos con celdas `%%writefile`, así que puede ejecutarse por sí solo en Colab.

## Instalación y pruebas

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
pytest
```

## Uso básico

```python
from datetime import date
from rutas_bajio import SistemaRutasBajio

sistema = SistemaRutasBajio.abrir("datos")
sistema.clientes.crear("CLI-001", "Abarrotes El Bajío", "León", "477 123 4567")
sistema.rutas.crear("LEO-MTY", "León", "Monterrey", 650, "8 h", "Fletes Norte")
resultado = sistema.cargar_lote("datos/lote_pedidos.csv", fecha_registro=date.today())
sistema.guardar()
```
