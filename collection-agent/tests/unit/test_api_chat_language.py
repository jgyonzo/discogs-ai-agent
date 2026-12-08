"""Language guess for the chat's last-word instruction (owner replay 3)."""

import pytest

from collection_agent.api.chat.language import detect, language_rule


@pytest.mark.parametrize("text", [
    "Muéstrame discos de los 2000",
    "Cuantos discos de los 90 tengo",
    "Y de los 2000?",
    "Cuáles son",
    "Armar una playlist con estos",
    "Antes me dijiste que tenía 262 por qué ahora solo tengo 16",
    "Discos de Charly Garcia",
    "mové mis discos de Perlon a Techno",
    "¿Qué puedo escuchar hoy?",
])
def test_spanish(text):
    assert detect(text) == "es"


@pytest.mark.parametrize("text", [
    "show me my records from the 2000s",
    "how many records do I have",
    "what are my rarest records?",
    "move these to the Techno folder",
    "make a playlist with those",
])
def test_english(text):
    assert detect(text) == "en"


@pytest.mark.parametrize("text", ["Villalobos?", "Perlon", "2000", "ok", ""])
def test_not_enough_to_tell(text):
    assert detect(text) is None
    assert "language of the user's most recent message" in language_rule(text)


def test_rules_name_the_language():
    assert "SPANISH" in language_rule("cuántos tengo")
    assert "ENGLISH" in language_rule("how many do I have")


def test_the_turn_instruction_does_not_ask_for_the_sync_reminder_every_time():
    """Owner replay 8 (2026-12-08): every reply ended recommending a sync —
    the instruction itself asked for it, and the header already shows it."""
    from collection_agent.api.chat.routes import STRUCTURED_REMINDER

    assert "do NOT recommend syncing" in STRUCTURED_REMINDER
    assert "The only exceptions" in STRUCTURED_REMINDER
    assert "never 'stale', 'snapshot' or 'partial'" in STRUCTURED_REMINDER
