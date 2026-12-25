# First external tester — what was observed (2026-12-18)

Input record for this feature. A second person ran their own copy of the app
(own Discogs account, own OpenAI key, local mode, iPhone on the home LAN) and
sent four screen recordings (about 11 minutes, no audio), two screenshots and
two voice notes. The recordings were reviewed frame by frame. Nothing here was
measured on the server: the tester's session journals were not available, so
every cause below is marked as **confirmed** (reproduced against the code),
**read from the screen**, or **inferred**.

The tester's Discogs collection was empty when they started. That is the first
time the app ran against an empty collection, and it matters for C1.

## What worked

Six records were identified from one photo and added (a 12" label, a CD back
cover, a handwritten-style sleeve, three labels with a printed catalog
number). Moving a just-added record to a folder worked five times out of
five, including creating the folder.

## Chat

| # | Observed | Cause |
|---|---|---|
| C1 | Header "4 discos · 4 sin sincronizar"; "¿Cuántos discos tengo?" → "Tienes 0 discos en tu colección". Repeated for every question. | **Confirmed.** With zero records in the local copy every chat tool answers "empty collection" and stops, before the "out of date" warning is attached — the records added by scanning are never mentioned. |
| C2 | After a sync, header "7 discos · al día hace 3 min"; four questions in a row still answered "no hay discos en tu colección". | **Confirmed** with the live model (default model, 2026-12-25; see below). The chat has no way to ask for the whole collection: the listing tool returns zero records when it is given no criterion, and the model, needing one, invents a folder ("all", "*", "none", "lista", "mis discos") that matches nothing. It then reports the zero as "no tenés discos". |

### C2 reproduced (2026-12-25)

Fake Discogs account, real model, the app's own chat route.

- **The tester's sequence** (empty collection → questions → sync brings five
  records → same questions): after the sync the model *did* look again, and
  the lookup returned zero. Two of three runs answered "0 discos" on the first
  question after the sync.
- **A healthy five-record collection, a fresh conversation each time, no
  sync involved**:

  | Question | Correct |
  |---|---|
  | "¿Cuántos discos tengo?" (one of the app's own suggestions) | 2 of 4 |
  | "Dame lista" | 0 of 4 |
  | "Mostrame todos mis discos" | 0 of 4 |

  The count is right only when the model happens to pick the status lookup
  instead of the listing one.

So C2 is not specific to an empty collection or to a sync. An earlier reading
of this case — that the model reused results from before the sync — is not
what the reproduction showed and is withdrawn.

## Scan — identification

| # | What was photographed | What the app did | Cause |
|---|---|---|---|
| S1 | Back sleeve, large clean print: title "Detroit On The Move Vol. 2", catalog "UAR 020", track list (twice) | Suggested a country CD whose catalog is "UARCD 1020" | **Read from the screen.** The catalog search returned a partial match and the app accepted it. The title it had read was not used to check the result. |
| S2 | The same record's label (same title and catalog) | Suggested a digital release (File, WAV) with catalog "Var 020", stating "Coincide el catálogo de tu foto" | **Inferred**: the catalog was read as "VAR 020". Same gap as S1: nothing else read from the photo agreed with the suggestion. |
| S3 | Front of a 12" (artist, title "Breakout 12\"", catalog "MEANT 030") | Suggested the digital release (File, MP3) under a different title; the vinyl was fourth in "Otras ediciones" | **Read from the screen.** No preference for a physical format when a physical record is being scanned. |
| S4 | A label's generic house sleeve (only the label's name and logo) | Suggested one release of that label as "Creo que es esta edición · Coincide el sello de tu foto"; "Otras ediciones (8)" listed eight other records of the label | **Read from the screen.** A label-only match is presented with the same confidence as a catalog match, and other search results are presented as editions. |
| S5 | Back cover of a CD compilation | Suggested an unofficial CD of an unrelated artist; the tester tapped "No es este" | **Read from the screen.** Not analysed further. |
| S6 | A label reading two artist names and the series name | Suggested the test pressing rather than the regular release | **Read from the screen.** |
| S7 | A white label with a sticker carrying the catalog number | Correct record. "Otras ediciones" listed releases on other labels | **Replayed: not a defect.** They are versions of the same master on Discogs. The first reading of this case was wrong. |
| S8 | Handwritten note: artist, title, label, catalog number, year | "Leí la foto pero no encontré el disco en Discogs" | **Read from the screen.** The note was read; the search found nothing. The card did not show what had been read, and the tester concluded the handwriting had not been interpreted at all. |
| S9 | The same record typed by hand; the phone's autocorrect changed one word of the title | "Busqué por nombre pero no encontré el disco en Discogs" | **Inferred.** The name search needs every word to match. |
| S10 | A record shop's printed sticker: artist, title, year, label | "Leí la foto pero no encontré" | Same as S8. |
| S11 | A sticker with a QR code | "No pude reconocer este disco" | The app does not decode QR codes. |
| S12 | A white label with almost no text (twice); a label side that is only a drawing | "No pude reconocer este disco" | Expected. |

## Scan — replayed on 2026-12-25

Two replays, both against the live Discogs search, read-only, with a test
account.

**1. The search alone, given what is legible in the recordings** (typed by
hand, so the reading is perfect):

| Case | Result |
|---|---|
| S1, catalog "UAR 020" | The right record is first and second (two pressings). |
| S2, catalog read as "VAR 020" | "Sam Ball – Lip Service · Var 020 · File, WAV" first — exactly what the tester saw. |
| S3 | Three digital releases first, the vinyl fourth — exactly what the tester saw. |
| S8, the handwritten note | Found, by artist and title. |
| S10, the shop sticker | Found, by artist and title. |
| S9, the typed name with one word mangled | Nothing. The artist alone returns the record third. |
| Title alone, "Detroit On The Move Vol. 2" | The right record is first and second. |

So with a perfect reading the search finds every one of these records. The
failures come from the reading being slightly off, and from the search having
no tolerance for that.

**2. The whole pipeline on frames cut from the recordings** (real reading
with the default model, three runs each; the frames are lower resolution than
the original photos):

| Frame | What was read | What was suggested |
|---|---|---|
| S1 back sleeve | Title right 3 of 3. Catalog split into label "UAR" + number "020" (2 runs) or label "UAR" + "UAR 020" (1 run) | A Chinese-language LP (2 runs); the country CD the tester saw, "UARCD 1020" (1 run). Wrong 3 of 3. |
| S2 label | Title right 3 of 3. Catalog read "URR 020" | "Code-20 – Progressiv Attack · URR 020". Wrong 3 of 3, each with an exact catalog match. |
| S3 front | Artist and title right 3 of 3; label and catalog vary | Digital release (1 run); the vinyl (2 runs — only because a misread label made the catalog search fail). |
| S8 note | Artist right 3 of 3; title "Da Kingpe D'mazda" in 2 runs (one letter) | Nothing in 2 runs; the right record in 1. |
| S10 sticker | Artist "Pavel Iuding" 3 of 3 (one letter); title and label right | Nothing, 3 of 3. |

Over the 15 runs: a confident wrong record 6 times, a wrong edition once,
nothing 5 times, the right record 3 times.

What the replays establish:

- **The title was read correctly in every failing run and never used.** A
  catalog search that returns anything ends the search, whatever the title
  says.
- **One wrong letter in one value ends the search.** Each way of searching
  needs all of its values to match exactly; nothing is tried with fewer.
- **A label value that is really a fragment of the catalog number** narrows
  the catalog search onto unrelated releases (S1).
- **Digital releases come first** when they share the catalog number (S3).
- A side observation on the open question from 029: the first authenticated
  request made with a brand-new token reported 51 of 60 requests already used
  in the window. That fits a limit counted per source address, shared with
  whatever else leaves from the same address. It is one observation, not a
  test.

## Scan — reading failures

| # | Observed | Cause |
|---|---|---|
| R1 | "No pude leer la foto. Probá de nuevo o escribí artista y título." three times, each within about ten seconds of sending the photo, each time on a photo taken shortly after another one. A retry of the same record worked. | **Unknown.** The server returns the reason to the app, which does not show it, and writes nothing to the session journal for this case. It is not the 45-second cut-off. |
| R2 | In that state the thread shows two cards, one above the other: the error with "Reintentar", and "¿Cómo lo buscamos?" | **Read from the screen.** |

## Interaction

| # | Observed |
|---|---|
| I1 | "No pude comprobar si ya la tenés: tu colección no está al día." on every match card after the first add of a session. |
| I2 | The tester adds a record and moves it to a folder straight away, one by one. Each record produces its own session card and its own "Moví 1 disco" card; the move takes three taps. |
| I3 | "Moverlo a una carpeta" stays on the session card of a record that was already moved. |
| I4 | Some match cards have no cover image, and the label line lists every company of the release over several lines. |

## What the tester asked for (voice notes, paraphrased)

- Two explicit ways in: scan the barcode (direct, precise), or take a photo.
- For a photo, tell the person what to photograph: the label first, the cover
  second — covers of different pressings look alike, labels do not.
- Read shop stickers when the record itself is a white label.
- Read handwriting (see S8 and the replay: it was read, with one letter
  wrong in two runs of three, and that one letter was enough to find nothing).
- The tester believed the app compares the photo with the pictures Discogs
  has. It does not; it reads text. The app never says so.
- A photo taken at an angle was not recognised (not in the recordings).
- Barcodes were not tried.
