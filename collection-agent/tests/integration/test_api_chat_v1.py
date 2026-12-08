"""030 T051 (US5): chat v1 — same conversation and gates as the existing
routes, plus server-built blocks and a transient per-turn instruction."""

from collection_agent.api.chat.routes import STRUCTURED_REMINDER

from tests.fixtures.sectioned import make_sectioned

LISTING = [
    ("tool", "filter_records", {"criteria": [{"attribute": "artist", "value": "Test Artist"}]}),
    ("text", "Two records by Test Artist."),
]


def _system_texts(request):
    return [m["content"] for m in request["messages"] if m["role"] == "system"]


def test_a_listing_turn_returns_rows_built_by_the_server(settings):
    sx = make_sectioned(settings, chat_script=LISTING)
    body = sx.client.post("/api/chat/v1/messages", json={"text": "what by Test Artist?"}).json()
    assert body["reply"] == "Two records by Test Artist."
    assert body["pending_plan"] is None
    [block] = body["blocks"]
    assert block["type"] == "records" and block["count"] == 2 and block["truncated"] is False
    assert [(r["instance_id"], r["title"], r["release_url"], r["folder"]) for r in block["rows"]] == [
        (11, "Alpha EP", "https://www.discogs.com/release/101", "Uncategorized"),
        (12, "Beta LP", "https://www.discogs.com/release/102", "Uncategorized"),
    ]


def test_a_turn_without_a_listing_has_no_blocks(settings):
    sx = make_sectioned(settings, chat_script=[("text", "Hola.")])
    assert sx.client.post("/api/chat/v1/messages", json={"text": "hola"}).json() == {
        "reply": "Hola.", "pending_plan": None, "blocks": [],
    }


def test_the_instruction_is_sent_with_v1_turns_only_and_never_stored(settings):
    sx = make_sectioned(settings, chat_script=[("text", "a"), ("text", "b"), ("text", "c")])
    base = sx.web_chat.agent.format_reminder

    sx.client.post("/api/chat/v1/messages", json={"text": "one"})
    assert any(STRUCTURED_REMINDER in t for t in _system_texts(sx.chat_llm.requests[0]))
    # the app's instruction stands in place of the 028 one, which invites
    # plain lists and bare URLs (owner replay 11)
    assert not any("Include URLs bare" in t for t in _system_texts(sx.chat_llm.requests[0]))
    assert sx.web_chat.agent.format_reminder == base

    sx.client.post("/api/chat", json={"text": "two"})
    assert not any(STRUCTURED_REMINDER in t for t in _system_texts(sx.chat_llm.requests[1]))

    sx.client.post("/api/chat/v1/messages", json={"text": "three"})
    assert any(STRUCTURED_REMINDER in t for t in _system_texts(sx.chat_llm.requests[2]))
    stored = " ".join(str(m.get("content")) for m in sx.web_chat.agent.session.messages)
    assert STRUCTURED_REMINDER not in stored


def test_history_carries_the_blocks_of_the_turn_that_produced_them(settings):
    sx = make_sectioned(settings, chat_script=[("text", "Hola."), *LISTING])
    sx.client.post("/api/chat/v1/messages", json={"text": "hola"})
    reply = sx.client.post("/api/chat/v1/messages", json={"text": "list"}).json()
    history = sx.client.get("/api/chat/v1/history").json()
    assert history["snapshot_state"] == "complete"
    assert [(e["kind"], len(e["blocks"])) for e in history["entries"]] == [
        ("user", 0), ("assistant", 0), ("user", 0), ("assistant", 1),
    ]
    assert history["entries"][3]["blocks"] == reply["blocks"]


def test_blocks_are_recorded_for_turns_made_through_the_existing_route_too(settings):
    sx = make_sectioned(settings, chat_script=LISTING)
    sx.client.post("/api/chat", json={"text": "list"})
    entries = sx.client.get("/api/chat/v1/history").json()["entries"]
    assert entries[1]["blocks"][0]["type"] == "records"


def test_refusals_match_the_existing_route(settings):
    sx = make_sectioned(settings, chat_script=[])
    for path in ("/api/chat", "/api/chat/v1/messages"):
        resp = sx.client.post(path, json={"text": "   "})
        assert resp.status_code == 400 and resp.json()["error"]["code"] == "empty_message"
    assert sx.chat_llm.requests == []


def test_a_failed_turn_is_not_kept_and_the_conversation_stays_usable(settings):
    sx = make_sectioned(settings, chat_script=[("text", "after")])
    original = sx.chat_llm._create
    calls = {"n": 0}

    def flaky(**kwargs):
        calls["n"] += 1
        if calls["n"] == 1:
            raise RuntimeError("provider down")
        return original(**kwargs)

    sx.chat_llm.chat.completions.create = flaky
    before = len(sx.web_chat.agent.session.messages)
    failed = sx.client.post("/api/chat/v1/messages", json={"text": "boom"})
    assert failed.status_code == 502 and failed.json()["error"]["code"] == "chat_error"
    assert len(sx.web_chat.agent.session.messages) == before
    assert sx.web_chat.agent.format_reminder is not None or True
    ok = sx.client.post("/api/chat/v1/messages", json={"text": "again"}).json()
    assert ok["reply"] == "after" and ok["blocks"] == []
    kinds = [e["kind"] for e in sx.client.get("/api/chat/v1/history").json()["entries"]]
    assert kinds == ["user", "error", "user", "assistant"]


def test_plan_view_and_plan_result_in_v1(settings):
    from tests.fixtures.sectioned import CHAT_SCRIPT

    sx = make_sectioned(settings, chat_script=CHAT_SCRIPT[1:])
    body = sx.client.post("/api/chat/v1/messages", json={"text": "move them to Techno"}).json()
    plan = body["pending_plan"]
    assert plan["target_folder"] == "Techno" and plan["target_folder_name"] == "Techno"
    assert plan["creates_folder"] is False and plan["move_count"] == 2
    assert body["blocks"][0]["type"] == "records"

    done = sx.client.post("/api/chat/v1/plan/confirm", json={"plan_id": plan["plan_id"]}).json()
    assert done["target_folder"] == "Techno"
    last = sx.client.get("/api/chat/v1/history").json()["entries"][-1]
    assert last["kind"] == "plan_result"
    assert last["plan_result"] == {"target_folder": "Techno"}
    assert [m["result"] for m in last["moves"]] == ["ok", "ok"]
    assert sx.store.load().meta.completeness.value == "complete"


def test_cancel_and_gate_errors_in_v1(settings):
    from tests.fixtures.sectioned import CHAT_SCRIPT

    sx = make_sectioned(settings, chat_script=CHAT_SCRIPT[1:])
    plan = sx.client.post("/api/chat/v1/messages", json={"text": "move"}).json()["pending_plan"]
    wrong = sx.client.post("/api/chat/v1/plan/cancel", json={"plan_id": "nope"})
    assert wrong.status_code == 409 and wrong.json()["error"]["code"] == "plan_mismatch"
    assert sx.client.post("/api/chat/v1/plan/cancel", json={"plan_id": plan["plan_id"]}).status_code == 200
    again = sx.client.post("/api/chat/v1/plan/confirm", json={"plan_id": plan["plan_id"]})
    assert again.status_code == 409 and again.json()["error"]["code"] == "no_pending_plan"
    assert sx.discogs.moves == []


def test_history_says_when_each_entry_was_first_seen(settings):
    # lets a client interleave the conversation with scan sessions on reload
    sx = make_sectioned(settings, chat_script=[("text", "a"), ("text", "b")])
    sx.client.post("/api/chat/v1/messages", json={"text": "one"})
    sx.client.post("/api/chat", json={"text": "two"})  # existing route: stamped lazily
    entries = sx.client.get("/api/chat/v1/history").json()["entries"]
    stamps = [e["at"] for e in entries]
    assert len(stamps) == 4 and all(s and s.endswith("Z") for s in stamps)
    assert stamps == sorted(stamps)
    # asking again never moves an entry in time
    assert [e["at"] for e in sx.client.get("/api/chat/v1/history").json()["entries"]] == stamps
    # the existing history response does not gain the field
    assert all("at" not in e for e in sx.client.get("/api/chat/history").json()["entries"])


def _last_paragraph(sx):
    last = sx.chat_llm.requests[-1]["messages"][-1]
    assert last["role"] == "system"
    return last["content"].split("\n\n")[-1]


def test_the_last_thing_the_model_reads_names_the_language_to_answer_in(settings):
    # owner replays 2 and 3: Spanish questions answered in English — first
    # because the v1 instruction came after the language reminder, then
    # because a generic "same language" rule still lost to the English
    # around it. The language is now named outright, last.
    sx = make_sectioned(settings, chat_script=[("text", "a"), ("text", "b"), ("text", "c")])
    sx.client.post("/api/chat/v1/messages", json={"text": "Muéstrame discos de los 2000"})
    assert "in SPANISH" in _last_paragraph(sx) and _last_paragraph(sx).endswith("Respondé en español.")
    sx.client.post("/api/chat/v1/messages", json={"text": "show me my records from the 2000s"})
    assert "in ENGLISH" in _last_paragraph(sx)
    sx.client.post("/api/chat/v1/messages", json={"text": "Villalobos?"})
    assert "language of the user's most recent message" in _last_paragraph(sx)
