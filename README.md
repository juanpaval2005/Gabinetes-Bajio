# Gabinetes Bajío

Repositorio del proyecto de la materia **Procesos de la industria**. Reúne el código
de los módulos del sistema de Gabinetes Bajío:

| Módulo | Alcance |
|---|---|
| P1 — Inventario de materia prima | Existencias, entradas, salidas y ajustes |
| P2 — Pedidos y logística | Clientes, rutas, pedidos y su máquina de estados |
| P3 — Producción y calidad | Órdenes de producción, estaciones e inspección |

## Proyectos

| Carpeta | Descripción | Estado |
|---|---|---|
| [`rutas_bajio/`](rutas_bajio/) | Módulo P2: CRUD de clientes, rutas y pedidos con máquina de estados, carga por lote CSV, auditoría y pruebas pytest. | Implementado |
| [`prototipo_integrado/`](prototipo_integrado/) | Prototipo del flujo completo P1 → P2 → P3 con datos de prueba en memoria y una demostración del caso PED-0101 (`python -m gabinetes_bajio`). | Prototipo |

Cada proyecto es independiente: tiene su propio `pyproject.toml`, sus pruebas y su
propio entorno virtual.

## Requisitos

- Python 3.10 o superior
- pytest (se instala con las dependencias de desarrollo de cada proyecto)

## Uso rápido

Desde la carpeta de un proyecto (PowerShell en Windows):

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
pytest
```
