# UX de la Collection App

Material de diseño de experiencia para la app nueva (`collection-web`, roadmap D2 en
adelante). Es **entrada para la especificación**, no una especificación: no cambia
contratos ni comportamiento.

## Qué hay acá

| Ruta | Qué es | Cómo usarlo |
| --- | --- | --- |
| [`collection_app_ux_brief_d2.md`](collection_app_ux_brief_d2.md) | El brief: principios, mapa de pantallas, flujos, estados, vocabulario, lo que la interfaz le pide al backend, decisiones y pendientes | Pasarlo como entrada de UX a `/speckit-specify` para D2 |
| [`screens/`](screens/) | Las 13 pantallas de la dirección elegida, en PNG a 390 × 844 (2x) | Referencia visual de disposición, jerarquía y textos |
| [`reference/`](reference/) | Fuente HTML de cada pantalla y del prototipo navegable | Consultar medidas, colores y textos exactos; en el prototipo, la lógica de estados del hilo |

## Pantallas

| Archivo | Pantalla | Entrega |
| --- | --- | --- |
| `B01-hilo` | Inicio: el hilo con sugerencias y la cámara en el campo de texto | D2 |
| `B02-coincidencia` | Tarjeta de coincidencia tras un escaneo, con aviso de duplicado | D2 |
| `B03-mover-y-playlist` | Movimiento confirmado y tarjeta de playlist en el hilo | D2 |
| `B04-sesion-de-escaneo` | Varios discos seguidos apilados en una tarjeta de sesión | D2 |
| `B05-ediciones` | Hoja para elegir otra edición, con miniatura y solo lo que cambia | D2 |
| `B05b-detalle-edicion` | Detalle de una edición con coincidencias contra la foto | D2 si entra el endpoint nuevo |
| `B06-errores-y-tope` | Foto no reconocida, mensaje no enviado, sincronización cortada, tope alcanzado | D2 (errores), D6 (tope) |
| `B07-cuenta` | Cuenta: consumo, Discogs, carpeta de escaneo | D2 parcial, D6 |
| `B08-esperando-aprobacion` | Alta: esperando la aprobación del admin | D3 |
| `B09-primer-uso` | Primer uso: conectar Discogs y primera sincronización | D5 |
| `B10-queda-poco` | Saldo: aviso único al 80 % del tope | D6 |
| `B11-queda-muy-poco` | Saldo: cuenta regresiva al escanear | D6 |
| `B12-tope-en-sesion` | Saldo: tope alcanzado en medio de una sesión | D6 |

## Notas para quien implemente

- **Los datos de los bocetos son de ejemplo:** discos, cantidades por carpeta, montos,
  tope de US$ 5, usuarios y equivalencias ("12 escaneos o 20 preguntas").
- **El estilo visual es provisorio.** Tipografías (Inter, Space Grotesk) y colores se
  eligieron para discutir la experiencia; la identidad visual no está definida.
- **Los archivos de `reference/` no son código reutilizable.** Son artboards de una
  herramienta de diseño (`.dc.html`): el marcado y los estilos en línea se leen sin
  problema, pero no corren solos en un navegador porque dependen de un runtime externo
  (`support.js`). En `prototype.dc.html`, la clase `Component` al final del archivo
  contiene la máquina de estados del hilo (sesión de escaneo, tarjetas activas, plan
  de movimiento), que sí sirve como referencia de comportamiento.
- **Las pantallas PNG se renderizaron a partir de esas fuentes**, sin el runtime y con
  las tipografías instaladas localmente; pueden diferir en detalles mínimos de cómo se
  ven en la herramienta de diseño.
- **Hay una desviación respecto al roadmap** que debe asentarse antes de especificar:
  la dirección elegida no tiene pestañas, mientras que la sección 3.8 y la definición
  de D2 en `docs/collection_agent_distribution_roadmap.md` asumen paridad con la
  página de pestañas. Ver "Propósito y alcance" en el brief.

## Historia

Diciembre de 2026. Se exploraron tres direcciones (A: escanear primero, B: todo es
conversación, C: colección primero). Se eligió B y se detalló en dos rondas más un
prototipo navegable; las decisiones y sus motivos están en la sección "Decisiones
tomadas" del brief.
