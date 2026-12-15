# Guía de la app de colección

13 de diciembre de 2026

Esta guía es para quien quiera correr su propia copia de la app con su cuenta
de Discogs y su propia key de OpenAI. Cubre solo la app nueva, la que se abre
en `/app/`. La página anterior con pestañas sigue existiendo en `/`, pero no
se describe aquí.

## Qué es

Una app para el teléfono con una sola pantalla: una conversación. Desde ahí
se hacen tres cosas con la colección de discos de Discogs:

- **Escanear** un disco físico con la cámara y agregarlo a la colección.
- **Preguntar** sobre la colección ("¿cuántos discos de los 90 tengo?") y
  armar playlists de YouTube con los videos de esos discos.
- **Ordenar**: mover discos entre carpetas de Discogs.

La app corre en tu computadora y el teléfono la abre por la wifi de tu casa.
No hay un servidor central: cada persona corre su copia, con sus credenciales.

## Qué necesitas

| Requisito | Detalle |
|---|---|
| Python | 3.12 |
| Node.js | 18 o posterior; solo para compilar la app una vez |
| Token de Discogs | Discogs → Settings → Developers → "Generate new token" |
| Key de OpenAI | Con saldo. Lee las fotos y responde las preguntas |
| Red | Computadora y teléfono en la misma wifi |

## Puesta en marcha

```bash
git clone https://github.com/jgyonzo/discogs-ai-agent
cd discogs-ai-agent
cp .env.example .env
```

En `.env` hay que completar dos variables y nada más:

```bash
OPENAI_API_KEY=sk-...
DISCOGS_TOKEN=...
```

Compilar la app (una vez, y de nuevo cada vez que actualices el repo):

```bash
cd collection-web
npm install
npm run build
```

Instalar y arrancar el servidor:

```bash
cd ../collection-agent
python -m venv .venv && source .venv/bin/activate
pip install -e .
python -m collection_agent serve
```

Al arrancar, el servidor comprueba el token contra Discogs e imprime la
dirección de tu computadora en la red, por ejemplo `http://192.168.1.20:8022/`.
En el teléfono, abre esa dirección **terminada en `/app/`**:

```text
http://192.168.1.20:8022/app/
```

La primera vez la app avisa que todavía no trajo tu colección y ofrece
sincronizar. La sincronización lee un disco por segundo, que es el límite de
Discogs: unos 7 minutos para 400 discos. Mientras tanto la app se puede usar.

Para actualizar más adelante: `git pull`, `npm run build` otra vez en
`collection-web/`, y reiniciar el servidor. La app abierta en el teléfono
muestra "Hay una versión nueva · Recargar".

## Cómo se usa

### Escanear un disco

1. Toca la cámara en el campo de texto y saca una foto. Sirven la tapa, la
   contratapa o la etiqueta; **el código de barras y el número de catálogo
   son lo que mejor funciona**.
2. Aparece una tarjeta con la edición que la app cree que es, y por qué
   ("coincide el catálogo de tu foto") cuando tiene con qué respaldarlo.
3. "Agregar a mi colección" lo agrega con un toque.

Tres situaciones frecuentes:

- **Ya lo tienes.** La tarjeta lo dice antes de que decidas ("Ya la tenés ·
  1 copia") y el botón pasa a ser "Agregar otra copia".
- **Es el disco, pero otra edición.** "Otras ediciones (N)" abre la lista de
  prensajes, mostrando solo lo que cambia entre ellos: sello, catálogo, país,
  formato. Cada fila tiene su propio botón para agregar y un enlace a Discogs.
- **No es ese, o no lo reconoció.** "No es este" abre "¿Cómo lo buscamos?",
  con tres salidas: sacar otra foto, escribir artista y título, o dejarlo
  para después.

### Varios discos seguidos

Si escaneas varios discos sin escribir nada en el medio, se apilan en una
sola tarjeta con el conteo ("4 agregados · 1 salteado"). Esa tarjeta ofrece
"Moverlos a una carpeta": eliges una carpeta existente o una nueva, ves el
plan con la cantidad real, y nada se mueve hasta tocar "Mover N discos". No
hace falta sincronizar antes.

### Preguntar

Se escribe en el mismo campo. En la pantalla vacía hay sugerencias para
empezar: "¿Cuántos discos tengo?", "¿Qué géneros tengo más?", "¿Cuáles son
mis discos más raros?".

- Cuando la respuesta es un conjunto de discos, llegan como filas con título,
  año, carpeta y tapa, cada una con su enlace a Discogs. Se muestran cinco y
  un "Ver más".
- La respuesta llega en el idioma de la pregunta.
- Las respuestas salen de la copia local de tu colección, no de Discogs en
  vivo. La cabecera dice qué tan al día está.

### Playlists

"Armame una playlist con mis discos de techno" devuelve una tarjeta con
"Reproducir en YouTube". Se abre como lista temporal con los videos que
Discogs tiene asociados a esos discos; si la quieres conservar, se guarda
desde YouTube. La app nunca toca una cuenta de YouTube.

### Mover discos por chat

"Mové mis discos de Charly a la carpeta Rock nacional" produce una tarjeta de
plan: qué se mueve y adónde, con "Mover N discos" y "Cancelar". Hay que
nombrar la carpeta; si no, la app pregunta cuál. Un plan pendiente se anula
si envías otro mensaje antes de confirmarlo.

### Estado y sincronización

La cabecera siempre dice cuántos discos hay y en qué estado está la copia
local:

| Cabecera | Qué significa |
|---|---|
| "402 discos · al día hace 2 h" | La copia local coincide con Discogs |
| "404 discos · 2 sin sincronizar" | Agregaste discos desde la última sincronización |
| "Sincronizando · 120 de 403" | En curso; la app se sigue usando |
| "402 discos · sincronización incompleta" | Se cortó o quedaron discos sin completar; "Retomar" continúa desde donde quedó |

Se sincroniza desde **Cuenta**, tocando el avatar. Ahí también están el
usuario de Discogs conectado, la carpeta donde caen los discos escaneados, el
enlace a tu colección en Discogs y "Recargar la app".

### En la pantalla de inicio

Desde el navegador del teléfono se puede agregar a la pantalla de inicio; se
instala como "Discogs AI" y abre directo en la conversación.

## Qué toca y qué guarda

- **Escribe en tu cuenta real de Discogs.** Agregar y mover son cambios de
  verdad. Ninguno ocurre sin un toque sobre un botón que lo nombra.
- **Guarda una copia local de tu colección** en `collection-agent/data/`,
  junto con un registro de cada escaneo. Esa carpeta no forma parte del repo.
- **Envía a OpenAI** cada foto que escaneas y, en las preguntas, los datos de
  tu colección necesarios para responder.
- **No guarda nada en el teléfono** y no envía nada a quien te pasó el repo.
- **El costo de OpenAI es tuyo.** Cada foto es una llamada al modelo y cada
  pregunta, una o varias. La app no muestra el consumo; se ve en el panel de
  OpenAI. El modelo por defecto es `gpt-4o-mini`.

## Estado actual

El proyecto sigue un plan por etapas
([`collection_agent_distribution_roadmap.md`](collection_agent_distribution_roadmap.md))
para llegar a una versión hospedada con usuarios. Están hechas las dos
primeras:

| Etapa | Qué es | Estado |
|---|---|---|
| D1 | Base interna para servir a varios usuarios aislados entre sí | Hecha y validada (1 de diciembre) |
| D2 | La API por secciones y esta app | Hecha y validada en un iPhone, en red local (8 de diciembre) |
| D3 | Ingreso con Google y aprobación de usuarios | Pendiente |
| D4 | Hospedaje con HTTPS | Pendiente |
| D5 | Cada usuario conecta su Discogs desde la app | Pendiente |
| D6 | Medición de consumo y topes | Pendiente |

Lo que existe hoy es, entonces, una app de **un usuario, en red local**. Las
pruebas automáticas (unas 940 del servidor y 207 de la app) no llaman a
Discogs ni a OpenAI; la validación con servicios reales la hizo el autor con
su colección.

## Limitaciones conocidas

**Seguridad y alcance**

- No hay ingreso ni HTTPS. Sirve para una red de confianza; no hay que
  exponer el puerto a internet.
- Una copia en marcha atiende a una sola cuenta de Discogs.
- La conversación vive en la memoria del servidor: recargar la app la
  conserva, reiniciar el servidor la borra.

**Sincronización**

- Cada sincronización completa vuelve a leer el detalle de todos los discos,
  aunque solo hayas agregado uno. Son varios minutos cada vez.
- Si escaneas o preguntas mucho mientras sincroniza, Discogs puede frenar las
  lecturas y la sincronización termina incompleta. "Retomar" la completa. La
  causa está identificada (la espera ante el freno de Discogs es demasiado
  corta) y no está corregida.
- Un disco agregado durante una sincronización no entra en ella; hace falta
  otra para que aparezca en las respuestas.
- Las tapas de los discos aparecen recién después de la primera
  sincronización hecha con esta versión.

**Escaneo**

- No siempre acierta. En la medición del autor sobre 94 imágenes, la edición
  exacta apareció entre las sugeridas en algo más de la mitad de los casos, y
  eran imágenes limpias: con fotos de teléfono el resultado puede ser menor.
  Los discos sin código de barras ni título impreso son los más difíciles.
- Cuando acierta el disco pero no el prensaje, "Otras ediciones" lo resuelve
  a mano. No hay pantalla de detalle de una edición; el enlace lleva a
  Discogs.
- Cada foto admite hasta 10 MB y la lectura se corta a los 45 segundos.

**Preguntas**

- El modelo puede interpretar mal una pregunta. Los conteos y las listas los
  calcula el servidor, no el modelo, pero el criterio lo elige el modelo:
  conviene mirar con qué criterio dice haber respondido.
- Las respuestas pueden estar desactualizadas respecto de Discogs hasta la
  siguiente sincronización.

**La app**

- La carpeta donde caen los discos escaneados se ve en Cuenta pero no se
  cambia desde la app. Se cambia con `COLLECTION_AGENT_SCAN_FOLDER_ID` en
  `.env` y reiniciando.
- No se puede recorrer ni buscar la colección fuera del chat.
- La interfaz está solo en español.
- La instalación en la pantalla de inicio es parcial sin HTTPS, y se probó
  únicamente en iPhone.
- Algunos casos se validaron solo con pruebas automáticas, no en el
  teléfono: "Agregar otra copia" y el aviso de que no se pudo determinar si
  ya tienes el disco.

**Instalación**

- La imagen de Docker del proyecto todavía no incluye esta app; solo sirve la
  página anterior.
- Con Python 3.13 una de las pruebas de desarrollo falla por un cambio de
  texto del propio Python. No afecta el uso.

## Si algo falla

| Síntoma | Qué revisar |
|---|---|
| `configuration error: missing/invalid env: DISCOGS_USER_TOKEN` | Falta el token en `.env`, o el archivo no está en la raíz del repo |
| `OPENAI_API_KEY is not set` | Falta la key en `.env` |
| `collection folder id 1 does not exist` | Poner en `.env` un `COLLECTION_AGENT_SCAN_FOLDER_ID` que exista; el mensaje lista tus carpetas |
| `/app/` no abre, pero `/` sí | La app no está compilada: `npm run build` en `collection-web/` y reiniciar |
| El teléfono no llega al servidor | Misma wifi, usar la dirección que imprime el servidor, revisar el firewall y que la computadora no esté suspendida |
| "No puedo conectarme con el servidor" | El servidor se detuvo |
| La pantalla quedó rara tras instalarla en iPhone | Quitar el ícono y agregarlo de nuevo |

## Dónde seguir leyendo

- Diseño de la experiencia y pantallas:
  [`ux/collection_app_ux_brief_d2.md`](ux/collection_app_ux_brief_d2.md)
- La app por dentro: [`../collection-web/README.md`](../collection-web/README.md)
- El servidor y sus variables:
  [`../collection-agent/README.md`](../collection-agent/README.md)
- Especificación y lista de validación de esta etapa:
  [`../specs/030-sectioned-api-spa-shell/`](../specs/030-sectioned-api-spa-shell/)
