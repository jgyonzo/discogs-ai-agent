// Every text the person can read lives here (Spanish, "vos"). No internal
// term and no error code may appear in a value — guard-tested.
export const es = {
  'app.title': 'Mi colección',
  'app.loading': 'Cargando…',

  'shell.offline.title': 'No puedo conectarme con el servidor',
  'shell.offline.body': 'Revisá que estés en la misma red y probá de nuevo.',
  'shell.retry': 'Reintentar',
  'shell.update': 'Hay una versión nueva',
  'shell.reload': 'Recargar',
  'shell.chunk': 'Recargá para actualizar',
  'shell.sectionDown': 'Esta parte no está disponible ahora.',

  'header.account': 'Abrir mi cuenta',
  'account.title': 'Cuenta',
  'account.back': 'Volver',
  'account.reload': 'Recargar la app',
  'account.reloadHint': 'Vuelve a cargar la pantalla. Tu conversación y tus discos no se pierden.',

  'thread.greeting.title': 'Hola. ¿Qué hacemos con tu colección?',
  'thread.greeting.body': 'Podés escanear un disco, hacerme una pregunta o pedirme que ordene.',
  'composer.placeholder': 'Preguntá o pedí algo…',
  'composer.search': 'O escribí artista y título…',
  'composer.send': 'Enviar',

  'scan.camera': 'Sacar una foto de un disco',
  'scan.photoAlt': 'La foto que sacaste',
  'scan.reading': 'Leyendo la foto y buscando en Discogs…',
  'scan.searching': 'Buscando en Discogs…',
  'scan.match.lead': 'Creo que es esta edición:',
  'scan.match.leadUnverified': 'Puede ser esta edición:',
  'scan.match.unverified': 'No pude comprobarlo con tu foto. Miralo antes de agregarlo.',
  'scan.match.coverAlt': 'Tapa de la edición',
  'scan.match.add': 'Agregar a mi colección',
  'scan.match.addCopy': 'Agregar otra copia',
  'scan.match.adding': 'Agregando…',
  'scan.match.others': 'Otras ediciones',
  'scan.match.othersCount': 'Otras ediciones ({n})',
  'scan.match.notThis': 'No es este',
  'scan.match.seeOnDiscogs': 'Ver en Discogs',
  'scan.match.owned.one': 'Ya la tenés · 1 copia',
  'scan.match.owned.many': 'Ya la tenés · {n} copias',
  'scan.match.ownedThisSession': 'Ya la tenés · la agregaste recién',
  'scan.match.ownershipUnknown': 'No pude comprobar si ya la tenés: tu colección no está al día.',
  'scan.match.expired': 'Esta búsqueda venció porque empezaste otra. Volvé a escanear el disco.',
  'scan.match.more': 'Hay más resultados; si no es ninguno, probá con otra foto o con el nombre.',
  'scan.why.catno': 'Coincide el catálogo de tu foto',
  'scan.why.label': 'Coincide el sello de tu foto',
  'scan.why.both': 'Coinciden el catálogo y el sello de tu foto',
  'scan.why.matchesPhoto': 'coincide con tu foto',

  'scan.how.notThis': '¿Cómo lo buscamos?',
  'scan.how.notRecognized': 'No pude reconocer este disco. ¿Cómo lo buscamos?',
  'scan.how.nothingFound': 'Leí la foto pero no encontré el disco en Discogs. ¿Cómo lo buscamos?',
  'scan.how.searchEmpty': 'Busqué por nombre pero no encontré el disco en Discogs. ¿Cómo lo buscamos?',
  'scan.how.photo': 'Sacar otra foto',
  'scan.how.photoHint': 'Probá con la contratapa, la etiqueta o el código de barras.',
  'scan.how.type': 'Escribir artista y título',
  'scan.how.later': 'Dejar este disco para después',
  'scan.how.searchPlaceholder': 'Artista y título',
  'scan.how.search': 'Buscar',
  'scan.later.done': 'Listo, lo dejamos para después.',

  'scan.session.open': 'Sesión de escaneo',
  'scan.session.closed': 'Sesión terminada',
  'scan.session.summary': '{added} · {skipped}',
  'scan.session.added.one': '1 agregado',
  'scan.session.added.many': '{n} agregados',
  'scan.session.skipped.one': '1 salteado',
  'scan.session.skipped.many': '{n} salteados',
  'scan.session.extraCopy': 'copia extra',
  'scan.session.move.one': 'Moverlo a una carpeta',
  'scan.session.move.many': 'Moverlos a una carpeta',
  'scan.session.addedMark': 'Agregado',

  'scan.editions.allOnDiscogs': 'Ver todas las ediciones en Discogs',
  'scan.editions.title': 'Otras ediciones',
  'scan.editions.loading': 'Buscando otras ediciones…',
  'scan.editions.showing': 'Mostrando {n} de {total}',
  'scan.editions.allShown': 'No hay más ediciones que las que ya te mostré.',
  'scan.editions.none': 'No encontré otras ediciones de este disco.',
  'scan.editions.failed': 'No pude traer las otras ediciones.',
  'scan.editions.add': 'Agregar esta edición',
  'scan.editions.addCopy': 'Agregar otra copia de esta edición',
  'scan.editions.close': 'Cerrar',
  'scan.editions.suggested': 'La que te sugerí',
  'scan.editions.choose': 'Elegir esta edición',
  'scan.editions.unknown': 'Sin datos que la distingan',

  'chat.thinking': 'Pensando…',
  'chat.unsent': 'No se envió: sin conexión',
  'chat.retry': 'Reintentar',
  'chat.suggest.scan': 'Escanear un disco',
  'chat.suggest.count': '¿Cuántos discos tengo?',
  'chat.suggest.genres': '¿Qué géneros tengo más?',
  'chat.suggest.rare': '¿Cuáles son mis discos más raros?',
  'chat.suggest.playlist': 'Armame una playlist con mis discos de techno',
  'chat.follow.move': 'Mover estos a una carpeta',
  'chat.follow.playlist': 'Armar una playlist con estos',
  'chat.rows.showing': 'Mostrando {n} de {total}',
  'chat.rows.notListed.one': 'Hay 1 disco más que coincide y no está en esta lista.',
  'chat.rows.notListed.many': 'Hay {n} discos más que coinciden y no están en esta lista.',
  'chat.rows.more': 'Ver {n} más',
  'chat.rows.coverAlt': 'Tapa',
  'chat.rows.noYear': 'sin año',
  'chat.playlist.fallbackName': 'Playlist',
  'chat.playlist.summary': '{records} · {videos}',
  'chat.playlist.videos.one': '1 video',
  'chat.playlist.videos.many': '{n} videos',
  'chat.playlist.allParts': 'Ver las {n} partes',
  'chat.playlist.play': 'Reproducir en YouTube',
  'chat.playlist.playPart': 'Reproducir parte {n} en YouTube',
  'chat.playlist.skipped.one': 'Quedó afuera 1 disco que no tiene videos.',
  'chat.playlist.skipped.many': 'Quedaron afuera {n} discos que no tienen videos.',
  'chat.playlist.saveHint': 'Se abre como lista temporal; guardala desde YouTube si la querés conservar.',

  'plan.title': 'Mover {discos} a «{folder}»',
  'plan.titleNew': 'Mover {discos} a una carpeta nueva, «{folder}»',
  'plan.nothingYet': 'Todavía no se movió nada.',
  'plan.confirm': 'Mover {discos}',
  'plan.cancel': 'Cancelar',
  'plan.moving': 'Moviendo…',
  'plan.result': 'Moví {ok} de {total} discos a «{folder}»',
  'plan.resultAll.one': 'Moví 1 disco a «{folder}»',
  'plan.resultAll.many': 'Moví {n} discos a «{folder}»',
  'plan.failed.gone': 'ya no está en tu colección',
  'plan.failed.generic': 'no se pudo mover; probá de nuevo más tarde',
  'plan.failedMark': 'No se movió',
  'plan.cancelled': 'Cancelado. No se movió nada.',
  'plan.more': 'y {n} más',

  'folders.title': 'Elegir carpeta',
  'folders.loading': 'Buscando tus carpetas…',
  'folders.new': 'Carpeta nueva',
  'folders.newPlaceholder': 'Nombre de la carpeta',
  'folders.create': 'Usar esta carpeta',
  'folders.count.one': '1 disco',
  'folders.count.many': '{n} discos',
  'folders.close': 'Cerrar',
  'folders.uncategorized': 'Sin categoría',

  'coll.current': '{discos} · al día {ago}',
  'coll.pending.one': '{discos} · 1 sin sincronizar',
  'coll.pending.many': '{discos} · {k} sin sincronizar',
  'coll.pendingUnknown': '{discos} · hay cambios sin sincronizar',
  'coll.incomplete': '{discos} · sincronización incompleta',
  'coll.changed': '{discos} · entró un cambio mientras sincronizaba',
  'coll.missing': 'Todavía no traje tu colección',
  'coll.syncing': 'Sincronizando · {done} de {total}',
  'coll.syncingStart': 'Sincronizando…',
  'coll.syncingReading': 'Sincronizando · buscando tus discos en Discogs…',
  'coll.line.interrupted': 'La sincronización se cortó en {done} de {total}.',
  'coll.line.unfinished': 'La sincronización llegó al final, pero quedaron discos sin completar. Retomala para terminar.',
  'coll.line.interruptedNoCount': 'La sincronización se cortó antes de terminar.',
  'coll.line.changed': 'Entró un cambio mientras sincronizaba, así que puede faltar algo.',
  'coll.line.missing': 'Para responder sobre tus discos primero tengo que traer tu colección de Discogs.',
  'coll.resume': 'Retomar',
  'coll.syncAgain': 'Sincronizar de nuevo',
  'coll.sync': 'Sincronizar',
  'coll.account.connected': 'Conectada como {user}',
  'coll.account.heading': 'Tu colección en Discogs',
  'coll.account.scanFolder': 'Carpeta para lo que escaneo',
  'coll.account.scanFolderUnknown': 'No pude leerla ahora',
  'coll.account.open': 'Ver mi colección en Discogs',

  'time.now': 'hace un momento',
  'time.minutes': 'hace {n} min',
  'time.hours': 'hace {n} h',
  'time.days.one': 'hace 1 día',
  'time.days.many': 'hace {n} días',

  'count.discos.one': '1 disco',
  'count.discos.many': '{n} discos',

  'error.generic': 'Algo salió mal. Probá de nuevo.',
  'error.network': 'No hay conexión con el servidor. Revisá la red y probá de nuevo.',
  'error.chatBusy': 'Todavía estoy respondiendo lo anterior. Esperá un momento y probá de nuevo.',
  'error.chatFailed': 'No pude responder esa pregunta. No quedó registrada; probá de nuevo.',
  'error.emptyMessage': 'El mensaje está vacío. Escribí algo antes de enviar.',
  'error.scanExpired': 'Esa búsqueda ya venció. Volvé a escanear el disco.',
  'error.notSaved': 'No pude dejar registrado ese paso, así que no lo hice. Probá de nuevo.',
  'error.syncRunning': 'Ya hay una sincronización en marcha. Podés seguir usando la app mientras termina.',
  'error.planGone': 'Ese pedido de mover discos ya no está vigente. Pedímelo de nuevo.',
  'error.folderNotFound': 'No encontré esa carpeta. Elegí otra o creá una nueva.',
  'error.folderInvalid': 'Esa carpeta no puede recibir discos. Elegí otra.',
  'error.nothingToMove': 'No encontré discos de esa sesión para mover. Sincronizá y pedímelo por chat.',
  'error.discogs': 'Discogs no respondió. Esperá un momento y probá de nuevo.',
  'error.sectionDisabled': 'Esta parte no está habilitada para tu cuenta. Podés seguir usando el resto.',
  'error.photoNotRead': 'No pude leer la foto. Probá de nuevo o escribí artista y título.',
  'error.notAPhoto': 'Eso no parece una foto. Sacá una con la cámara.',
  'error.photoTooBig': 'La foto es demasiado pesada. Sacala de nuevo con menos resolución.',
  'error.emptySearch': 'La búsqueda está vacía. Escribí artista y título para buscar.',
  'error.addFailed': 'No pude agregar el disco a tu colección. Probá de nuevo.',
  'error.retry': 'Reintentar',
  'error.searchByName': 'Escribir artista y título',
} as const;

export type TextKey = keyof typeof es;
export type Vars = Record<string, string | number>;

export function t(key: TextKey, vars: Vars = {}): string {
  return es[key].replace(/\{(\w+)\}/g, (_match, name: string) =>
    name in vars ? String(vars[name]) : '',
  );
}

/** Pick `<base>.one` / `<base>.many` by count. */
export function plural(base: string, n: number, vars: Vars = {}): string {
  const key = `${base}.${n === 1 ? 'one' : 'many'}` as TextKey;
  return t(key, { n, ...vars });
}

export function discos(n: number): string {
  return plural('count.discos', n);
}

export function ago(iso: string | null | undefined, now: number = Date.now()): string {
  const then = iso ? Date.parse(iso) : NaN;
  if (Number.isNaN(then)) return '';
  const minutes = Math.max(0, Math.floor((now - then) / 60000));
  if (minutes < 2) return t('time.now');
  if (minutes < 60) return t('time.minutes', { n: minutes });
  const hours = Math.floor(minutes / 60);
  if (hours < 24) return t('time.hours', { n: hours });
  return plural('time.days', Math.floor(hours / 24));
}
