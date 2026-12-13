# Brief de UX para D2 · Discogs Collection App

5 de diciembre de 2026

> Entrada de UX para `/speckit-specify` de D2. Las pantallas citadas (B1 a B12) están como
> imágenes en [`screens/`](screens/) y sus fuentes HTML en [`reference/`](reference/); ver
> [`README.md`](README.md) para el índice.

## Propósito y alcance

La app nueva (`collection-web`) se construye como un solo hilo de conversación donde se escanea, se pregunta y se ordena la colección. Este brief fija esa experiencia para que D2 se especifique sobre decisiones ya tomadas. Es la entrada de UX para `/speckit-specify`; no reemplaza la especificación.

- **Dirección elegida:** B, "todo es conversación". Se descartaron A (escanear primero, con pestañas) y C (colección primero).
- **Referencias:** pantallas B1 a B12 en `screens/` y prototipo del flujo central en `reference/prototype.dc.html`.
- **Alcance de D2:** modo local, un usuario, paridad funcional con la página actual de tres pestañas (028), instalable como PWA.
- **Lo de entregas posteriores** (ingreso, consumo, saldo bajo) está diseñado y marcado con su entrega, para que D2 no lo impida.

**Desviación respecto al roadmap.** La sección 3.8 y la definición de D2 hablan de paridad con la página con pestañas y de un registro de secciones que arma la navegación. B no tiene pestañas: Scan, Chat y Collection siguen siendo secciones independientes en el código y en la API, pero se muestran dentro de un mismo hilo. La paridad que pide este brief es funcional, no de disposición. Hay que asentarlo como enmienda antes de especificar, y adaptar la lista de validación de 028, que hoy recorre pestañas.

## Principios de UX

Nueve reglas salieron de las rondas de diseño; cualquier pantalla nueva debería cumplirlas.

1. **Una sola superficie.** Todo pasa en el hilo: escanear, preguntar, mover, sincronizar. No hay pestañas.
2. **La cámara es la acción principal.** Vive en el campo de texto, a un toque desde cualquier momento.
3. **Nada se escribe en Discogs sin confirmación explícita.** Agregar y mover piden un toque deliberado. Cuando la coincidencia es buena, es un solo toque, no dos.
4. **Escanear y conversar no se mezclan dentro de una sesión.** Mientras se escanea hay dos botones: "Escanear el siguiente" y "Terminar". Para preguntar, se termina.
5. **Mostrar por qué.** La edición sugerida dice en qué se basa ("coincide el catálogo de tu foto").
6. **Cada error dice qué pasó y qué hacer.** Nunca un código ni jerga interna.
7. **El estado se dice en lenguaje de usuario.** "Al día · hace 2 h", no "snapshot: stale".
8. **Avisar poco, a tiempo y una vez por etapa.** Vale para saldo bajo y para cualquier aviso futuro.
9. **Lo que no es conversación vive detrás del avatar.** Cuenta, consumo, conexión con Discogs y ajustes.

## Mapa de pantallas

La app tiene un hilo, dos capas que se abren sobre él y una pantalla de cuenta. Diez de las trece superficies entran en D2, dos de ellas con salvedades.

| Superficie | Qué es | Boceto | Entrega |
| --- | --- | --- | --- |
| Hilo | Inicio: saludo, sugerencias, campo de texto con cámara, estado de la colección en la cabecera | [B1](screens/B01-hilo.png) | D2 |
| Tarjeta de coincidencia | Resultado de un escaneo: edición sugerida, aviso de duplicado, agregar, otras ediciones, "No es este" | [B2](screens/B02-coincidencia.png) | D2 |
| Sesión de escaneo | Tarjeta única que apila lo agregado y lo salteado; abajo, "Escanear el siguiente" y "Terminar" | [B4](screens/B04-sesion-de-escaneo.png) | D2 |
| Hoja de ediciones | Lista sobre el hilo con miniatura y solo lo que cambia entre ediciones | [B5](screens/B05-ediciones.png) | D2 |
| Detalle de edición | Foto propia junto a las de Discogs, datos que distinguen un prensaje y su coincidencia con la foto | [B5b](screens/B05b-detalle-edicion.png) | D2 si entra el endpoint nuevo; si no, la siguiente |
| "¿Cómo lo buscamos?" | Respuesta a "No es este" y a una foto no reconocida: otra foto, escribir el nombre, dejar para después | [B6](screens/B06-errores-y-tope.png) | D2 |
| Respuestas del agente | Texto, lista de discos con tapa y carpeta, tarjeta de playlist, sugerencias para seguir | [B3](screens/B03-mover-y-playlist.png) | D2 |
| Plan de movimiento | Qué se mueve y adónde, con "Mover N discos" y "Cancelar"; después, el resultado | [B3](screens/B03-mover-y-playlist.png) | D2 |
| Cuenta | Detrás del avatar. En D2: sincronización y carpeta de escaneo. Después: consumo (D6), identidad y borrado (D3, D7) | [B7](screens/B07-cuenta.png) | D2 parcial |
| Errores | Mensaje no enviado, sincronización cortada | [B6](screens/B06-errores-y-tope.png) | D2 |
| Esperando aprobación | Los cuatro pasos del alta, con el actual marcado | [B8](screens/B08-esperando-aprobacion.png) | D3 |
| Primer uso | Conectar Discogs y primera sincronización como tarjetas del hilo | [B9](screens/B09-primer-uso.png) | D5 |
| Saldo bajo y tope | Aviso único al 80 %, cuenta regresiva al escanear, tope en plena sesión, tope alcanzado | [B10](screens/B10-queda-poco.png), [B11](screens/B11-queda-muy-poco.png), [B12](screens/B12-tope-en-sesion.png), [B6](screens/B06-errores-y-tope.png) | D6 |

## Flujos

Son cinco flujos, todos dentro del hilo; el prototipo recorre los cuatro primeros.

### Escanear un disco

1. La persona toca la cámara y saca la foto. El hilo muestra la foto y "Leyendo la foto y buscando en Discogs…".
2. Aparece la tarjeta de coincidencia con la edición sugerida. Si ya está en la colección, lo dice ("Ya la tenés · 1 copia") y el botón pasa a "Agregar otra copia".
3. Desde la tarjeta hay tres salidas:
   - **Agregar:** un toque. El disco entra a la sesión de escaneo.
   - **Otras ediciones:** abre la hoja de ediciones.
   - **No es este:** abre "¿Cómo lo buscamos?".

### Elegir entre ediciones

1. La hoja lista las ediciones con miniatura y solo lo que las distingue (año, país, sello, formato). La sugerida dice por qué lo es.
2. Tocar una fila la selecciona; la flecha abre su detalle.
3. El detalle muestra la foto propia junto a las de Discogs y, por cada dato que la foto permitió leer, si coincide o no.
4. Se puede agregar desde la hoja o desde el detalle.

### "No es este" o foto no reconocida

1. El agente responde "¿Cómo lo buscamos?" con tres opciones.
2. **Sacar otra foto** es la principal, con la pista de qué fotografiar (contratapa, etiqueta, código de barras).
3. **Escribir artista y título** busca por nombre.
4. **Dejar este disco para después** lo cuenta como salteado en la sesión.

### Sesión de escaneo

1. Empieza sola con el primer disco agregado. No hay que "abrirla".
2. Mientras dura, el campo de texto se reemplaza por "Escanear el siguiente" y "Terminar".
3. Cada resultado se apila en la misma tarjeta: agregados con su tilde, salteados en el contador.
4. Pasar al siguiente con una coincidencia sin resolver la cuenta como salteada.
5. Al terminar, el agente resume cuántos se sumaron y ofrece moverlos a una carpeta.
6. Un escaneo posterior empieza una tarjeta nueva.

### Preguntar y mover

1. Las preguntas se escriben o se eligen de las sugerencias. Las respuestas con discos se muestran como filas con tapa y carpeta, y dicen el criterio usado.
2. Después de cada respuesta hay hasta dos sugerencias para seguir.
3. Un pedido de mover discos nunca se ejecuta directo: el agente muestra un plan con la cantidad y el destino.
4. "Mover N discos" ejecuta; "Cancelar" deja todo como estaba. El resultado dice cuántos se movieron sobre cuántos.

## Estados y errores

La cabecera del hilo siempre dice cuántos discos hay y qué tan al día está la colección; los errores aparecen donde ocurren, con su salida.

### Estado de la colección (D2)

| Estado | Qué dice la cabecera |
| --- | --- |
| Al día | "402 discos · al día hace 2 h", punto verde |
| Con agregados pendientes | "404 discos · 2 sin sincronizar", punto ámbar |
| Sincronizando | "Sincronizando · 120 de 403"; la app se sigue usando |
| Sincronización cortada | Línea en el hilo: "La sincronización se cortó en 212 de 402" con "Retomar" |

### Errores (D2)

| Situación | Qué ve la persona | Salida |
| --- | --- | --- |
| Foto no reconocida | "No pude reconocer este disco. ¿Cómo lo buscamos?" | Otra foto, escribir el nombre, dejar para después |
| Mensaje no enviado | El mensaje queda atenuado con "No se envió: sin conexión" | "Reintentar" en el mismo mensaje |
| Movimiento con fallas parciales | "Moví 2 de 3" y cuál falló, con el motivo | Reintentar el que falló. Sin boceto todavía |

### Saldo (D6)

| Etapa | Umbral | Qué ve la persona |
| --- | --- | --- |
| Normal | Menos del 80 % del tope | Nada en el hilo; el consumo está en Cuenta |
| Queda poco | Desde el 80 % | Un aviso único con el equivalente en escaneos y preguntas, la fecha de renovación y un punto ámbar en el avatar |
| Queda muy poco | Alcanza para menos de 5 escaneos | Aviso al escanear y cuenta regresiva en "Escanear el siguiente" |
| Tope alcanzado | 100 % | Chat y escaneo por foto en pausa hasta la renovación |

Con el tope alcanzado sigue funcionando lo que no pasa por el modelo: buscar por artista y título, sincronizar, ver la cuenta y confirmar un plan de movimiento ya propuesto. Si el tope llega en plena sesión, la foto en proceso termina, lo agregado queda guardado y el campo de abajo pasa a ser para escribir el nombre.

Para pedir más tope, la app solo indica "avisale al admin por fuera de la app". El servidor registra en sus logs cuando alguien cruza el 80 % y cuando llega al tope.

## Vocabulario y textos

La interfaz habla en español rioplatense, de vos, y nunca muestra un término interno. Estos son los reemplazos respecto de la página actual.

| Hoy | Pasa a ser |
| --- | --- |
| "snapshot: stale" en la cabecera | "Al día · hace 2 h" o "2 sin sincronizar" |
| "This one — add it" y después "Confirm add" | Un solo botón: "Agregar a mi colección" |
| "Already in your collection — confirm again." | "Ya la tenés · 1 copia" y el botón "Agregar otra copia" |
| "None of these" | "No es este", que abre "¿Cómo lo buscamos?" |
| Resultado `no_match` en el registro de sesión | "No pude reconocer este disco" |
| "Sync collection" / "Sync now" | "Sincronizar" |
| "Confirm moves" | "Mover N discos" |
| Carpeta "Uncategorized" | "Sin categoría" |
| Código `quota_exceeded` | "Llegaste al tope del mes" |

Otras convenciones:

- **Edición**, no "release" ni "pressing". **Disco** para el objeto, **colección** para el conjunto, **carpeta** para las carpetas de Discogs.
- **El admin** para quien aprueba ingresos y fija topes. Ningún texto nombra a una persona.
- **Tope** para el límite mensual y **saldo** para lo que queda.
- Los botones dicen la acción y, cuando aplica, la cantidad: "Mover 3 discos", no "Confirmar".
- El idioma de la interfaz hoy es inglés; pasar a español es una decisión de este brief. Si hace falta inglés, se resuelve con traducciones, no con textos mezclados.

## Lo que la interfaz le pide al backend

La mayor parte ya existe en la API actual; lo nuevo para D2 son cinco cosas, tres de ellas de peso: respuestas del chat con estructura, el detalle de una edición y la carpeta de escaneo editable. Los endpoints se nombran como están hoy; D2 los publica versionados por sección.

### Ya existe

| Necesidad de la interfaz | Con qué cuenta hoy |
| --- | --- |
| Escanear una foto y recibir candidatos | `POST /api/scan` devuelve candidatos con año, país, formato, sello, catálogo, miniatura y estado de duplicado |
| Saber qué se leyó en la foto | La misma respuesta trae `evidence_summary` con los campos leídos |
| Marcar "coincide el catálogo o el sello" | Se calcula en el cliente: evidencia de la foto contra el catálogo y el sello del candidato |
| Buscar por artista y título | `GET /api/search`, sin pasar por el modelo |
| Listar las ediciones de un disco | `GET /api/master-versions`, con miniatura y total de ediciones |
| Agregar, con resguardo de duplicado | `POST /api/add`; el servidor responde `needs_duplicate_confirmation` y exige `confirm_duplicate` |
| Saltear un disco | `POST /api/skip` |
| Registro de la sesión de escaneo | `GET /api/session` |
| Preguntar y recibir un plan de movimiento | `POST /api/chat` devuelve el texto y, si corresponde, el plan pendiente |
| Confirmar o cancelar un plan | `POST /api/chat/plan/confirm` y `/cancel`; confirmar no usa el modelo y devuelve el resultado por disco |
| Historial del chat | `GET /api/chat/history` |
| Estado y sincronización | `GET /api/collection/status` (estado, avance, fin de la última) y `POST /api/sync` |

### Nuevo para D2

| Necesidad | Qué falta | Si no entra |
| --- | --- | --- |
| Respuestas con filas de discos y tarjeta de playlist | Hoy `reply` es solo texto. Hace falta que la respuesta incluya bloques con estructura: lista de discos (título, año, carpeta, miniatura, enlace) y playlist (nombre, cantidades, enlace) | Se muestra el texto como hoy; se pierde la mejora más visible del chat |
| Detalle de una edición | Endpoint que traiga, a demanda, las fotos del release, el código de barras y el grabado. Una llamada a Discogs por detalle abierto | La hoja de ediciones funciona igual con miniaturas; el detalle enlaza a Discogs |
| Carpeta de escaneo editable | Hoy es un ajuste de configuración (`scan_target_folder_id`). Hace falta leerla y cambiarla desde Cuenta | Se muestra sin poder cambiarla |
| Sugerencias después de una respuesta | Pueden ser fijas en D2 | Se omiten |
| "N sin sincronizar" en la cabecera | Contar los agregados posteriores a la última sincronización | Se muestra "desactualizada" sin cantidad |

Dos cambios son solo del cliente y no tocan la API:

- **Duplicados con un toque.** Cuando el candidato ya viene marcado como duplicado, el botón dice "Agregar otra copia" y envía `confirm_duplicate` directamente. El resguardo del servidor no cambia.
- **Sesión agrupada.** Abrir y cerrar una sesión es estado del cliente en D2; el servidor sigue registrando cada escaneo como hoy.

### Entregas posteriores

- **D3 y D5:** estado de aprobación y de conexión con Discogs para B8 y B9, vía `GET /api/platform/v1/me`.
- **D5:** posición en la cola de sincronización y, si se quiere, tiempo restante estimado.
- **D6:** resumen de consumo para Cuenta; umbrales de saldo y equivalencias en escaneos y preguntas como valores fijos en la beta; logs al cruzar el 80 % y al llegar al tope.
- **D7:** historial persistente, para que el hilo sobreviva a un reinicio.

## Decisiones tomadas

Doce decisiones quedaron cerradas durante el diseño; la especificación no debería reabrirlas sin motivo.

| Decisión | Motivo |
| --- | --- |
| Dirección B: un solo hilo, sin pestañas | Un solo concepto que aprender, y es el modelo que la gente ya conoce de los agentes actuales |
| Escanear y conversar no se mezclan dentro de una sesión | El único caso real (consultar antes de comprar) se cubre terminando la sesión; mezclarlos pedía un botón más, un aviso de sesión abierta y un estado de pausa |
| Varios discos seguidos se apilan en una tarjeta de sesión | Un mensaje por disco hacía ilegible una tanda de 30 |
| Agregar con un toque cuando la coincidencia es buena | Los dos toques actuales frenan el flujo más repetido; el resguardo sigue en el servidor |
| "No es este" ofrece caminos, no corta | Cortar daba la sensación de quedar sin opciones |
| Las ediciones se comparan por lo que cambia, con miniatura | La tapa suele ser la misma entre prensajes; distinguen el sello, el catálogo, el país y el formato |
| El detalle marca coincidencias contra la foto | Es la corroboración más fuerte y evita comparar códigos a ojo |
| Lo que no es conversación va detrás del avatar | Mantiene el hilo limpio y deja lugar para consumo y ajustes |
| Saldo bajo: tres etapas, cada aviso una sola vez | Avisar a tiempo sin insistir; nadie debe quedarse a mitad de una batea sin saberlo |
| Equivalencias en escaneos y preguntas con valores fijos en la beta | Un monto solo dice poco; los valores salen de las pruebas y después se hacen dinámicos |
| Pedir más tope se resuelve fuera de la app | Evita una lista de pedidos en el panel de administración; los logs avisan al admin |
| Los textos dicen "el admin", nunca un nombre | No ata el diseño a quién administre |

## Fuera de alcance y pendientes

D2 no incluye identidad, consumo ni administración, y quedan seis puntos abiertos que conviene resolver al especificar.

### Fuera de D2

- Ingreso con Google, aprobación y conexión con Discogs por usuario (D3, D5).
- Consumo, topes y avisos de saldo (D6).
- Panel de administración: aprobar gente y fijar topes. No tiene bocetos todavía.
- Explorar y ordenar la colección dentro de la app (D9).
- Identidad visual. Los bocetos usan un estilo neutro; nombre, color, tipografía y componentes se definen aparte como sistema de diseño.

### Pendientes

- [ ] Asentar la enmienda al roadmap: paridad funcional sin pestañas, y qué papel cumple el registro de secciones cuando no arma la navegación.
- [ ] Adaptar la lista de validación de 028 al hilo único.
- [ ] Decidir si el detalle de edición entra en D2 o en la entrega siguiente.
- [ ] Definir el formato de los bloques con estructura en la respuesta del chat, y quién los arma: el agente o el servidor a partir de las herramientas que usó.
- [ ] Dibujar el movimiento con fallas parciales y la cola de sincronización con otro usuario por delante.
- [ ] Revisar los bocetos en un teléfono real: se diseñaron a 390 × 844 y no se probaron con teclado abierto ni con hilos largos.

## Criterios de aceptación sugeridos

D2 cumple este brief si una persona completa estos diez recorridos desde el teléfono, en modo local, sin ver jerga ni quedar sin salida.

1. Desde el inicio, escanea un disco que no tiene y lo agrega con un solo toque después de la foto.
2. Escanea un disco que ya tiene: ve el aviso de duplicado antes de decidir y agrega otra copia con un toque.
3. Abre "Otras ediciones", distingue las ediciones por lo que cambia y agrega una distinta de la sugerida.
4. Toca "No es este" y llega a un resultado por cada una de las tres opciones: otra foto, escribir el nombre, dejar para después.
5. Escanea cinco discos seguidos: todos quedan en una sola tarjeta de sesión, con el contador de agregados y salteados correcto.
6. Termina la sesión, acepta mover lo agregado a una carpeta, ve el plan con la cantidad real y nada se mueve hasta confirmar.
7. Cancela un plan y verifica que no se movió nada.
8. Hace una pregunta sobre su colección y recibe los discos como filas con tapa y carpeta, con el criterio usado.
9. Ve en la cabecera cuántos discos tiene y si hay agregados sin sincronizar; sincroniza y sigue usando la app mientras tanto.
10. Con la red cortada, un mensaje queda marcado como no enviado y se puede reintentar desde el mismo mensaje.

Criterios transversales:

- Ningún texto de la interfaz muestra términos internos (snapshot, stale, no_match, códigos de error).
- Todo control táctil mide al menos 44 px y todo botón dice la acción que ejecuta.
- Ninguna escritura en Discogs ocurre sin un toque explícito sobre un botón que la nombra.
