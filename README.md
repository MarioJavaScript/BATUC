# BATUC

Tablero del agua de las presas de Sonora: cuánta hay, si es normal para la fecha, quién la usa y hacia dónde puede ir.

BATUC es un proyecto independiente. No es un sitio oficial ni sustituye los avisos de Conagua o de Protección Civil.

![Sonora de noche con una columna de agua por presa y la lista de las diez presas](docs/capturas/portada.webp)

## Qué hace

- Mapa 3D con las diez presas del estado: cada una es una columna que se llena con su agua.
- Ficha por presa: volumen, porcentaje, cambios, comparación con el mismo día de cada año desde 1991, historia y descarga en CSV.
- Línea del tiempo de 1991 a hoy, totales por cuenca y de dónde viene el agua de cada ciudad.
- Rango probable a 4 y 12 semanas, solo en las presas donde el método probó que acierta.
- Alertas por Telegram o correo y un reporte semanal de dos páginas en PDF.

Los datos son de Conagua y del Gobierno de Sonora. De dónde sale cada uno y qué tan confiable es: [docs/DATOS.md](docs/DATOS.md). Cómo se calcula cada número: [docs/METODO.md](docs/METODO.md).

![En celular: portada, ficha de El Novillo, línea del tiempo en 2003 y de dónde viene el agua de Hermosillo](docs/capturas/celular.webp)

Capturas con las lecturas del 24 de diciembre de 2026.

## Arrancar desde cero

Necesitas [Rust](https://rustup.rs) 1.100 o más nuevo, Python 3.12 o más nuevo y git. En Windows, Rust pide también las herramientas de C++ de Visual Studio.

Todos los comandos se corren desde la carpeta del proyecto. Cambian un poco entre Windows (PowerShell) y Linux o macOS.

**1. Prepara Python**

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install --no-warn-script-location -r requirements-dev.txt
```

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt
```

**2. Descarga los datos.** La primera vez tarda alrededor de un minuto: hace una petición por segundo a propósito. Si al final avisa que falta una fuente, córrelo otra vez: si el sitio contestó 503 es pasajero, y repetir no duplica nada.

```powershell
.venv\Scripts\python -m ingesta
```

**3. Arranca el servidor**

```powershell
cargo run --release -p servidor
```

Abre <http://127.0.0.1:8080>.

**4. Haz el reporte semanal** (con el servidor encendido, en otra terminal)

```powershell
.venv\Scripts\python -m avisos reporte
```

Queda en `datos/reportes/ultimo.pdf` y se ve en la página, en Reporte.

**5. Revisa las alertas**

```powershell
.venv\Scripts\python -m avisos
```

Sin claves corre en modo simulado: escribe los mensajes en `datos/avisos/` y no manda nada. Para enviarlos de verdad, copia `.env.example` como `.env` y llena las claves de Telegram o de correo.

En Linux y macOS usa `.venv/bin/python` en lugar de `.venv\Scripts\python`.

## Con Docker

```
docker compose up -d --build
docker compose exec batuc python -m ingesta
docker compose exec batuc python -m avisos reporte
```

Abre <http://127.0.0.1:8080>. Los datos quedan en el volumen `datos`.

## Todos los días

Tres órdenes, en este orden: `python -m ingesta`, `python -m avisos` y, una vez por semana, `python -m avisos reporte`. Repetirlas no duplica datos ni mensajes.

En Linux, con `cron`, todos los días a las 9:00 y los lunes el reporte:

```
0 9 * * *  cd /ruta/a/batuc && .venv/bin/python -m ingesta && .venv/bin/python -m avisos
30 9 * * 1 cd /ruta/a/batuc && .venv/bin/python -m avisos reporte
```

En Windows, con el Programador de tareas, usa `.venv\Scripts\python.exe` con los mismos argumentos y la carpeta del proyecto como inicio.

## Respaldo

```
python -m ingesta.respaldo
python -m ingesta.respaldo restaurar AAAA-MM-DD
```

Guarda una copia comprobada en `datos/respaldos/` y conserva las 14 más recientes. Los archivos originales descargados están en `datos/originales/`: con ellos, `python -m ingesta --sin-red` rehace la base sin internet.

## Pruebas

```
cargo fmt --check
cargo clippy --all-targets -- -D warnings
cargo test
ruff check .
ruff format --check .
pytest
```

Las pruebas que comparan contra datos reales o abren un navegador se saltan solas si falta la base, el servidor compilado o Microsoft Edge.

Si cambias `nucleo/`, vuelve a compilar la parte que corre en el navegador. Hace falta `rustup target add wasm32-unknown-unknown` una sola vez:

```
python herramientas/wasm.py
```

## Carpetas

| Carpeta | Qué hay |
| --- | --- |
| `ingesta/` | Python: descarga, limpieza, cotejo y respaldo |
| `nucleo/` | Rust: todos los cálculos, sin red ni base. También se compila para el navegador |
| `servidor/` | Rust: API y archivos web |
| `avisos/` | Python: alertas y reporte en PDF |
| `web/` | La página |
| `herramientas/` | Lo que se genera una vez y la página ya trae: `wasm.py` (cálculos), `fondo.py` y `terreno.py` (mapa) y `marca.py` (íconos) |
| `pruebas/` | Comprobaciones entre partes: Rust contra Python, página en un navegador real |
| `docs/` | Plan, datos, método, decisiones y avance |
| `datos/` | Originales y base (fuera de Git) |

## Ajustes

| Variable | Para qué | Si no se pone |
| --- | --- | --- |
| `BATUC_DATOS` | Carpeta de datos | `datos` |
| `BATUC_WEB` | Carpeta de la página | `web` |
| `BATUC_HOST` y `BATUC_PUERTO` | Dónde escucha el servidor | `127.0.0.1` y `8080` |
| `BATUC_API` | A quién le preguntan los avisos | `http://127.0.0.1:8080` |
| `BATUC_HOY` | Fija la fecha de hoy. Solo para pruebas | La fecha real en Sonora |

## Créditos

- Datos: Comisión Nacional del Agua (Conagua) y Gobierno del Estado de Sonora (CC-BY).
- [Sinagua](https://github.com/Exmachia/Sinagua), código MIT: copia procesada de datos de Conagua. Licencia en [docs/licencias/SINAGUA.txt](docs/licencias/SINAGUA.txt).
- [SunCity](https://github.com/elproshaitron-stack/SunCity) 2.0.0: sistema visual y motor 3D. Ver [docs/licencias/SUNCITY.md](docs/licencias/SUNCITY.md).
- MapLibre GL JS (BSD de 3 cláusulas) y tipografía Archivo (SIL OFL 1.1). Sus licencias están junto a cada archivo.
- Mapa: NASA GIBS (MODIS Terra y VIIRS), relieve de Terrain Tiles, ríos © colaboradores de OpenStreetMap (ODbL), contorno del estado del INEGI.
