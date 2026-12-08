"""Which language a chat message is written in — a cheap, dependency-free
guess used for one thing only: telling the model, as the last words of the
request, which language to answer in.

Owner replays 2 and 3 (2026-12-07): a generic "answer in the user's
language" rule kept losing to the English around it (instructions, tool
results). Naming the language outright does not leave it to the model.
Unsure ⇒ None, and the generic rule is sent instead.
"""

from __future__ import annotations

import re

_ES_MARKS = set("¿¡ñáéíóúü")
_ES = frozenset(
    "el la los las un una unos unas de del al y o que qué en con por para mi mis "
    "tu tus es son tengo tenés tienes tiene hay cuántos cuantos cuántas cuantas "
    "cuál cual cuáles cuales cómo como dónde donde discos disco década decada año "
    "años mostrame muéstrame muestrame mostrá dame decime dime armá arma armar "
    "mové mueve mover carpeta colección coleccion estos esos más mas sí no hola "
    "gracias quiero querés puedes podés antes ahora solo".split()
)
_EN = frozenset(
    "the a an of and or that which in with for my your is are do does did have "
    "has how many much what where when show me give list make move folder "
    "collection records record these those more yes hello hi thanks please i "
    "want can could you from by all any their it this".split()
)
_WORD = re.compile(r"[a-záéíóúüñ]+")


def detect(text: str) -> str | None:
    """'es', 'en' or None when the message does not say enough."""
    lowered = text.lower()
    words = _WORD.findall(lowered)
    es = sum(1 for w in words if w in _ES) + 2 * sum(1 for ch in lowered if ch in _ES_MARKS)
    en = sum(1 for w in words if w in _EN)
    if es > en:
        return "es"
    if en > es:
        return "en"
    return None


_GENERIC = (
    "Write the whole reply in the language of the user's most recent "
    "message: a Spanish message gets a Spanish answer, an English message "
    "an English answer. These instructions being in English does not "
    "change that."
)
_RULES = {
    "es": (
        "The user's most recent message is in SPANISH. Write the whole reply "
        "in Spanish — every sentence, including caveats. Tool results and "
        "these instructions being in English does not change that. "
        "Respondé en español."
    ),
    "en": (
        "The user's most recent message is in ENGLISH. Write the whole reply "
        "in English."
    ),
}


def language_rule(text: str) -> str:
    return _RULES.get(detect(text) or "", _GENERIC)


# The agent's "ran out of rounds" answer is fixed English text with an
# internal term in it. The app's reader gets it in their language, in plain
# words (owner replay 5, 2026-12-07).
_GAVE_UP = {
    "es": "No pude resolver ese pedido. Probá decirlo de otra manera.",
    "en": "I could not work that one out. Try asking it another way.",
}


def plain_reply(reply: str, user_text: str) -> str:
    """`reply` as the person should read it; only the fixed text changes."""
    from collection_agent.agent import TOOL_BUDGET_REPLY

    if reply != TOOL_BUDGET_REPLY:
        return reply
    return _GAVE_UP[detect(user_text) or "es"]


def without_listing(reply: str, blocks) -> str:
    """Drop the lines of `reply` that repeat, record by record, what the
    app already shows as cards (owner replay 11, 2026-12-08: a ten-line
    list with page links above the same ten cards). Enforcement, not
    steering: a line goes only when the turn HAS a records block and the
    line carries a record page URL — every such URL is one the cards
    already link. Anything else is left exactly as written."""
    if not any(getattr(block, "type", None) == "records" for block in blocks or []):
        return reply
    kept = [line for line in reply.split("\n") if "/release/" not in line]
    if len(kept) == len(reply.split("\n")):
        return reply
    text = "\n".join(kept).strip()
    while "\n\n\n" in text:
        text = text.replace("\n\n\n", "\n\n")
    return text or reply
