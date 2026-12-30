# Datos locales del collection-agent para sesiones en la nube

29 de diciembre de 2026

`collection-agent/data/` está ignorado por git, así que una sesión de Claude
Code en la nube arranca sin colección sincronizada, sin diarios de escaneo y
sin los datos de evaluación. Una copia de esos datos vive en Google Drive.
Esta nota explica cuándo hace falta, cómo bajarla y cómo usarla.

No cubre el ETL ni el agente de analítica (`agent/`): su DuckDB publicado
pesa 2.8 GB y no está en Drive.

## Cuándo hace falta

| Quiero… | ¿Necesito los datos? |
|---|---|
| Correr `pytest` en `collection-agent/` o `npm run check` en `collection-web/` | No. Usan fixtures versionados y directorios temporales. |
| `eval-run --replay <run_id>` | Sí: paquete 01. Sin imágenes ni `OPENAI_API_KEY`, pero llama a Discogs en vivo (`DISCOGS_USER_TOKEN`). |
| `status`, o chat / `serve` sobre la colección ya sincronizada | Sí: paquete 01, más las variables de entorno. |
| `eval-run --source discogs` | Sí: paquetes 01 y 02, más las variables de entorno. |
| `eval-run --source retained` | Sí: paquetes 01 y 03, más las variables de entorno. |

## Dónde está

Carpeta privada en el Drive del dueño, llamada
**discogs-ai-agent — datos locales (collection-agent)**. El enlace no se
escribe aquí a propósito: este repo es público. Se encuentra buscando ese
nombre en Drive.

| Paquete | Archivos en Drive | Se restaura en | Tamaño |
|---|---|---|---|
| 01 | `01-snapshot-sessions-runs.tar.gz` | `data/snapshot.json`, `data/snapshot.json.live-writes`, `data/scan-sessions/`, `data/eval/runs/` | 177 KB |
| 02 | `02-discogs-images.tar.gz.part00`–`part01` | `data/eval/discogs-images/` (imágenes, `manifest.jsonl`, `NOTICE.txt`) | 7.6 MB |
| 03 | `03-scan-photos.tar.gz.part00`–`part23` | `data/eval/scan-photos/` (41 fotos, 15 sesiones) | 108 MB |

Las rutas de la tabla son relativas a `collection-agent/`. Los paquetes 02 y
03 van partidos en trozos de 4.5 MB porque el conector de Drive no acepta
archivos de más de unos 7 MB.

La copia es del 29 de diciembre de 2026. La colección cambia con cada
escaneo o sincronización hecha en la laptop; la copia no se actualiza sola.

## Cómo bajarla

La opción B se probó el 30 de diciembre de 2026 desde una sesión en la nube
y alcanzó para los tres paquetes; las otras dos no se han probado.

**Opción A: `gdown` (recomendada para los paquetes 02 y 03).** Requiere
poner la carpeta en "cualquiera con el enlace" mientras dura la descarga, y
que el entorno de la nube tenga salida a `drive.google.com`.

```bash
pip install gdown
gdown --folder "<enlace de la carpeta>" -O /tmp/collection-data
```

Al terminar, volver a dejar la carpeta como restringida: contiene la
colección personal y fotos propias.

**Opción B: el conector de Google Drive de la sesión (probada).** No
requiere cambiar permisos. La herramienta de descarga no vuelca el contenido
en la conversación: guarda cada archivo binario en el disco de la sesión y
devuelve solo su ruta. Las 27 descargas (una por archivo) tardan unos
segundos cada una. Después hay que unir las partes en orden, por el nombre
que devuelve cada descarga, porque los archivos guardados no conservan el
nombre original.

**Opción C: subirlos a mano.** Descargar la carpeta desde el navegador y
adjuntar los archivos a la sesión.

## Cómo restaurarla

Desde la **raíz del repo**, con los archivos en `/tmp/collection-data`:

```bash
D=/tmp/collection-data
tar -xzf "$D/01-snapshot-sessions-runs.tar.gz"
cat "$D"/02-discogs-images.tar.gz.part* | tar -xzf -
cat "$D"/03-scan-photos.tar.gz.part*   | tar -xzf -
```

Cada paquete es independiente: se puede restaurar solo el que haga falta.
Los archivos traen su ruta completa (`collection-agent/data/…`), por eso hay
que extraer desde la raíz.

Comprobación opcional del paquete 03 ya unido:

```bash
cat "$D"/03-scan-photos.tar.gz.part* | sha256sum
# 61c4beea41e6728e6e8d0974d9129d11ac268c2f4b7907c34287c2fdeb098c67
```

El paquete 01 debe dar
`acf24823a81b75559a157a22e6a7c4243d17c8bca734a7663a87eb732c03e254`.

## Cómo usarla

```bash
cd collection-agent
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"

python -m collection_agent status                               # lee el snapshot restaurado
python -m collection_agent eval-run --replay 20260711-222805Z-discogs
python -m collection_agent eval-run --source discogs --limit 10
python -m collection_agent eval-run --source retained
```

El `pip install -e` (editable) es obligatorio: las rutas por defecto de los
datos se resuelven a partir de la ubicación del código fuente.

Corridas disponibles para `--replay` (en `data/eval/runs/`):
`20260707-231122Z-discogs`, `20260707-231323Z-discogs`,
`20260707-231457Z-discogs`, `20260707-231623Z-discogs`,
`20260711-222805Z-discogs`, `20260712-001333Z-replay`,
`20260712-001920Z-replay`.

## Lo que no está en Drive

- **Secretos.** `.env` y el `client_secret_…json` de Google no se subieron.
  Lo que hable con Discogs u OpenAI necesita `DISCOGS_USER_TOKEN` y
  `OPENAI_API_KEY` como variables de entorno de la sesión; el resto de la
  configuración está en `collection-agent/README.md`.
- **Los CSV de lotes** (`Lote-*_review.csv`, `pending_discogs.csv`,
  `review_notes.csv`): son del matcher offline, no del agente.
- **Todo el ETL** (`data/` en la raíz, 15 GB) y el fixture grande
  `etl/tests/fixtures/releases_sample_big_raw.xml`.

## Cuidados

- Las imágenes de `discogs-images/` tienen copyright de quienes las subieron
  a Discogs (ver `NOTICE.txt`): uso local, nunca al repo ni a terceros.
- Con el token real, `serve` y el chat pueden escribir en la colección de
  Discogs (agregar discos, mover carpetas). `eval-run` y `status` solo leen.
- Lo que se escriba en `collection-agent/data/` dentro de la sesión de la
  nube se pierde al cerrarla y no vuelve a la laptop.
