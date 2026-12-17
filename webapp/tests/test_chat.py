"""Tests for the V2 chat assistant, conversation memory and chat API."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from webapp import chat_store, service
from webapp.app import app

REF_BIRTH = {
    "name": "Example",
    "date": "1970-04-04",
    "time": "23:18:20",
    "place": "Chennai",
    "ayanamsa": "lahiri",
    "nodes": "mean",
}

SECOND_BIRTH = {
    "name": "Second",
    "date": "1980-01-01",
    "time": "10:00:00",
    "place": "Delhi",
    "ayanamsa": "lahiri",
    "nodes": "mean",
}

CLIENT_A = "client-aaaa-1111-2222"
CLIENT_B = "client-bbbb-3333-4444"


@pytest.fixture()
def chat_client(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENJYOTISH_CHAT_DB", str(tmp_path / "chat.sqlite3"))
    chat_store.reset_store_cache()
    with TestClient(app) as client:
        yield client
    chat_store.reset_store_cache()


@pytest.fixture(scope="module")
def direct_chart():
    return service.build_chart(dict(REF_BIRTH))


def _headers(client_id: str | None = CLIENT_A) -> dict:
    if client_id is None:
        return {}
    return {"X-OJ-Client": client_id}


def _post_chat(client, message: str, *, headers=None, **extra):
    payload = {"message": message}
    payload.update(extra)
    return client.post("/api/chat", json=payload, headers=_headers(CLIENT_A) if headers is None else headers)


# ---------------------------------------------------------------------------
# Status, greeting and validation
# ---------------------------------------------------------------------------

def test_chat_status_reports_rule_based_engine(chat_client):
    response = chat_client.get("/api/chat/status")
    assert response.status_code == 200
    body = response.json()
    assert body["engine"]["engine"] == "rule-based"
    assert body["engine"]["llm_connected"] is False
    assert body["engine"]["provider"] == "built-in"
    assert body["limits"]["max_message_chars"] == 4000
    assert body["limits"]["max_conversations"] == 100
    assert body["limits"]["max_messages_per_conversation"] == 400


def test_chat_greeting_english_and_hindi(chat_client):
    response = _post_chat(chat_client, "hello", lang="en")
    assert response.status_code == 200
    body = response.json()
    assert body["intent"] == "greeting"
    assert body["needs_details"] is True
    assert "Namaste" in body["message"]["content"]
    assert body["engine"]["engine"] == "rule-based"
    assert body["chart"] is None
    assert body["conversation_id"]

    response = _post_chat(chat_client, "नमस्ते", lang="hi")
    assert response.status_code == 200
    body = response.json()
    assert body["intent"] == "greeting"
    assert "नमस्ते" in body["message"]["content"]
    assert any("\u0900" <= ch <= "\u097f" for ch in body["message"]["content"])


def test_chat_missing_birth_details_asks_conversationally(chat_client):
    response = _post_chat(chat_client, "Generate my Kundli", lang="en")
    assert response.status_code == 200
    body = response.json()
    assert body["intent"] == "kundli"
    assert body["needs_details"] is True
    assert body["chart"] is None
    content = body["message"]["content"]
    assert "Date of birth" in content
    assert "1970-04-04 23:18 Chennai" in content
    assert body["message"]["needs_details"] is True

    response = _post_chat(chat_client, "मेरी कुंडली बनाओ", lang="hi")
    assert response.status_code == 200
    body = response.json()
    assert body["needs_details"] is True
    assert "जन्म तिथि" in body["message"]["content"]


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"message": ""},
        {"message": "   "},
        {"message": "x" * 4001},
        {"message": "hi", "lang": "fr"},
        {"message": "hi", "birth": {"date": "1970-13-40"}},
        {"message": "hi", "birth": {"time": "25:99"}},
        {"message": "hi", "birth": {"nodes": "weird"}},
        {"message": "hi", "birth": {"latitude": 200}},
        {"message": "hi", "birth": {"unknown": 1}},
        {"message": "hi", "conversation_id": "bad id"},
        {"message": "hi", "conversation_id": "short"},
        {"message": "hi", "unknown": True},
    ],
)
def test_chat_validation_errors(chat_client, payload):
    response = chat_client.post("/api/chat", json=payload, headers=_headers(CLIENT_A))
    assert response.status_code == 422


def test_chat_unknown_conversation_and_bad_client(chat_client):
    response = _post_chat(
        chat_client,
        "hello",
        conversation_id="12345678-1234-1234-1234-123456789012",
    )
    assert response.status_code == 404

    response = chat_client.post(
        "/api/chat",
        json={"message": "hello"},
        headers={"X-OJ-Client": "short"},
    )
    assert response.status_code == 400
    assert response.json()["detail"] == "Invalid client identifier"


# ---------------------------------------------------------------------------
# Astrology engine integration
# ---------------------------------------------------------------------------

def test_chat_kundli_reference_chart(chat_client, direct_chart):
    response = _post_chat(
        chat_client,
        "Generate my Kundli",
        lang="en",
        birth=REF_BIRTH,
    )
    assert response.status_code == 200
    body = response.json()
    assert body["intent"] == "kundli"
    assert body["needs_details"] is False
    assert body["engine"]["engine"] == "rule-based"

    chart = body["chart"]
    assert chart["lagna"]["sign"] == "Sagittarius"
    assert chart["lagna"]["degree_dms"] == "1°15′44″"
    assert len(chart["planets"]) == 9
    planets = {item["key"]: item for item in chart["planets"]}
    assert planets["moon"]["sign"] == "Pisces"
    assert planets["sun"]["sign"] == "Pisces"
    assert chart["dasha_current"]["mahadasha"]["lord"] == "Venus"
    assert chart["dasha_current"]["antardasha"]["lord"] == "Jupiter"

    # Every calculated value in the card must equal the jhora service output.
    assert chart["lagna"]["degree_dms"] == direct_chart["lagna"]["degree_dms"]
    assert planets["moon"]["degree_dms"] == direct_chart["planets"][1]["degree_dms"]
    content = body["message"]["content"]
    assert "## Example birth chart" in content
    assert "Sagittarius" in content
    assert "Venus / Jupiter" in content
    assert "not a scientific prediction" in content
    assert len(body["suggestions"]) >= 2


def test_chat_hindi_chart_uses_same_astronomy(chat_client, direct_chart):
    response = _post_chat(
        chat_client,
        "मेरी कुंडली बनाओ",
        lang="hi",
        birth=REF_BIRTH,
    )
    assert response.status_code == 200
    body = response.json()
    assert body["intent"] == "kundli"
    content = body["message"]["content"]
    assert "धनु" in content
    assert "मीन" in content
    assert "विंशोत्तरी" in content
    assert body["chart"]["lagna"]["sign"] == direct_chart["lagna"]["sign"]
    assert body["chart"]["lagna"]["degree_dms"] == direct_chart["lagna"]["degree_dms"]
    assert any("\u0900" <= ch <= "\u097f" for ch in content)


def test_chat_extracts_birth_details_from_message(chat_client):
    response = _post_chat(
        chat_client,
        "meri kundli 1970-04-04 23:18:20 Chennai",
        lang="en",
    )
    assert response.status_code == 200
    body = response.json()
    assert body["needs_details"] is False
    assert body["chart"]["lagna"]["sign"] == "Sagittarius"
    assert body["chart"]["lagna"]["degree_dms"] == "1°15′44″"
    assert body["chart"]["meta"]["place"]["name"] == "Chennai"

    response = _post_chat(
        chat_client,
        "What is my Lagna? 1970-04-04 23:18:20 Chennai",
        lang="en",
    )
    assert response.status_code == 200
    body = response.json()
    assert body["intent"] == "lagna"
    assert "## Lagna (Ascendant)" in body["message"]["content"]
    assert "Sagittarius" in body["message"]["content"]


def test_chat_all_astrology_intents(chat_client, direct_chart):
    # Moon sign
    body = _post_chat(chat_client, "What is my moon sign?", birth=REF_BIRTH).json()
    assert body["intent"] == "moon"
    assert body["chart"]["planets"][1]["sign"] == direct_chart["planets"][1]["sign"]
    assert "## Moon sign" in body["message"]["content"]

    # Navamsa (D-9)
    body = _post_chat(chat_client, "Show my Navamsa chart", birth=REF_BIRTH).json()
    assert body["intent"] == "navamsa"
    assert body["chart"]["navamsa_lagna"]["sign"] == direct_chart["navamsa"]["lagna"]["sign"]
    assert "## Navamsa (D-9)" in body["message"]["content"]

    # Vimshottari dasha
    body = _post_chat(chat_client, "Vimshottari dasha", birth=REF_BIRTH).json()
    assert body["intent"] == "dasha"
    content = body["message"]["content"]
    assert "## Vimshottari dasha" in content
    assert direct_chart["dasha"]["current"]["mahadasha"]["lord"] in content
    for period in direct_chart["dasha"]["mahadashas"]:
        assert period["lord"] in content
    assert content.count("| ") >= len(direct_chart["dasha"]["mahadashas"])

    # Panchang
    body = _post_chat(chat_client, "Show Panchang", birth=REF_BIRTH).json()
    assert body["intent"] == "panchang"
    assert "## Panchang (birth day)" in body["message"]["content"]
    assert direct_chart["panchanga"]["tithi"] in body["message"]["content"]
    assert body["chart"]["panchanga"]["tithi"] == direct_chart["panchanga"]["tithi"]

    # Planetary positions
    body = _post_chat(chat_client, "Planetary positions", birth=REF_BIRTH).json()
    assert body["intent"] == "planets"
    content = body["message"]["content"]
    assert "## Planetary positions" in content
    for planet in direct_chart["planets"]:
        assert planet["name"] in content


def test_chat_compare_two_charts(chat_client, direct_chart):
    other = service.build_chart(dict(SECOND_BIRTH))

    body = _post_chat(
        chat_client,
        "Compare these two charts",
        birth=REF_BIRTH,
        compare_with=SECOND_BIRTH,
    ).json()
    assert body["intent"] == "compare"
    assert body["needs_details"] is False
    assert len(body["charts"]) == 2
    assert body["charts"][0]["lagna"]["sign"] == direct_chart["lagna"]["sign"]
    assert body["charts"][1]["lagna"]["sign"] == other["lagna"]["sign"]
    assert "## Chart comparison" in body["message"]["content"]
    assert direct_chart["lagna"]["sign"] in body["message"]["content"]
    assert other["lagna"]["sign"] in body["message"]["content"]

    # Compare details supplied in one chat message.
    body = _post_chat(
        chat_client,
        "compare 1970-04-04 23:18:20 Chennai vs 1980-01-01 10:00:00 Delhi",
    ).json()
    assert body["intent"] == "compare"
    assert body["needs_details"] is False
    assert len(body["charts"]) == 2
    assert body["charts"][0]["lagna"]["sign"] == direct_chart["lagna"]["sign"]
    assert body["charts"][1]["lagna"]["sign"] == other["lagna"]["sign"]


# ---------------------------------------------------------------------------
# Conversations, history and consent
# ---------------------------------------------------------------------------

def test_chat_conversation_lifecycle_and_scoping(chat_client):
    first = _post_chat(chat_client, "Generate my Kundli", birth=REF_BIRTH).json()
    conv_id = first["conversation_id"]

    listed = chat_client.get("/api/conversations", headers=_headers(CLIENT_A)).json()
    assert len(listed["conversations"]) == 1
    assert listed["conversations"][0]["id"] == conv_id
    assert listed["conversations"][0]["title"] == "Generate my Kundli"

    # Another browser must not see or modify this conversation.
    response = chat_client.get("/api/conversations", headers=_headers(CLIENT_B))
    assert response.status_code == 200
    assert response.json()["conversations"] == []
    url = f"/api/conversations/{conv_id}"
    assert chat_client.get(url, headers=_headers(CLIENT_B)).status_code == 404
    assert chat_client.patch(url, json={"title": "Stolen"}, headers=_headers(CLIENT_B)).status_code == 404
    assert chat_client.delete(url, headers=_headers(CLIENT_B)).status_code == 404
    assert chat_client.get("/api/conversations").json()["conversations"] == []

    # Owner can rename and read the stored history.
    response = chat_client.patch(url, json={"title": "  My birth   chart  "}, headers=_headers(CLIENT_A))
    assert response.status_code == 200
    assert response.json()["title"] == "My birth chart"
    conv = chat_client.get(url, headers=_headers(CLIENT_A)).json()
    assert conv["title"] == "My birth chart"
    assert [m["role"] for m in conv["messages"]] == ["user", "assistant"]
    assert conv["messages"][0]["content"] == "Generate my Kundli"
    assert conv["messages"][1]["chart"]["lagna"]["sign"] == "Sagittarius"

    # Rename validation.
    assert chat_client.patch(url, json={"title": "   "}, headers=_headers(CLIENT_A)).status_code == 422
    assert chat_client.patch(url, json={"title": "x" * 81}, headers=_headers(CLIENT_A)).status_code == 422

    # Delete one, then verify clear-all.
    response = chat_client.delete(url, headers=_headers(CLIENT_A))
    assert response.status_code == 200
    assert response.json()["deleted"] is True
    assert chat_client.get(url, headers=_headers(CLIENT_A)).status_code == 404

    _post_chat(chat_client, "hello one")
    _post_chat(chat_client, "hello two")
    cleared = chat_client.delete("/api/conversations", headers=_headers(CLIENT_A)).json()
    assert cleared["deleted"] == 2
    assert chat_client.get("/api/conversations", headers=_headers(CLIENT_A)).json()["conversations"] == []


def test_chat_history_regenerate_replaces_trailing_reply(chat_client):
    first = _post_chat(
        chat_client,
        "Generate my Kundli",
        birth=REF_BIRTH,
    ).json()
    conv_id = first["conversation_id"]

    second = _post_chat(
        chat_client,
        "show dasha",
        conversation_id=conv_id,
        lang="en",
    ).json()
    assert second["needs_details"] is True

    url = f"/api/conversations/{conv_id}"
    before = chat_client.get(url, headers=_headers(CLIENT_A)).json()["messages"]
    assert [m["role"] for m in before] == ["user", "assistant", "user", "assistant"]

    regenerated = _post_chat(
        chat_client,
        "show dasha",
        conversation_id=conv_id,
        lang="en",
        birth=REF_BIRTH,
        regenerate=True,
    ).json()
    assert regenerated["needs_details"] is False
    assert regenerated["intent"] == "dasha"
    assert "## Vimshottari dasha" in regenerated["message"]["content"]

    after = chat_client.get(url, headers=_headers(CLIENT_A)).json()["messages"]
    assert [m["role"] for m in after] == ["user", "assistant", "user", "assistant"]
    assert len([m for m in after if m["role"] == "user"]) == 2
    assert len([m for m in after if m["role"] == "assistant"]) == 2
    assert after[-1]["id"] != before[-1]["id"]
    assert after[-1]["content"] == regenerated["message"]["content"]


def test_chat_birth_details_consent_and_forgetting(chat_client):
    first = _post_chat(
        chat_client,
        "Generate my Kundli",
        birth=REF_BIRTH,
        remember_details=True,
    ).json()
    conv_id = first["conversation_id"]
    url = f"/api/conversations/{conv_id}"

    conv = chat_client.get(url, headers=_headers(CLIENT_A)).json()
    assert conv["remember_details"] is True
    assert conv["profile"]["date"] == "1970-04-04"
    assert conv["profile"]["time"] == "23:18:20"
    assert conv["profile"]["place"] == "Chennai"

    # A later turn without birth details reuses the consent-gated profile.
    follow = _post_chat(
        chat_client,
        "Moon sign",
        conversation_id=conv_id,
        lang="hi",
    ).json()
    assert follow["needs_details"] is False
    assert follow["chart"]["planets"][1]["sign"] == "Pisces"

    # Sending details with remember_details=false withdraws consent.
    withdrawal = _post_chat(
        chat_client,
        "Moon sign",
        conversation_id=conv_id,
        birth=REF_BIRTH,
        remember_details=False,
    ).json()
    assert withdrawal["needs_details"] is False
    conv = chat_client.get(url, headers=_headers(CLIENT_A)).json()
    assert conv["remember_details"] is False
    assert conv["profile"] is None
    ask = _post_chat(chat_client, "Moon sign", conversation_id=conv_id).json()
    assert ask["needs_details"] is True

    # Explicit forget endpoint clears a remembered profile.
    _post_chat(
        chat_client,
        "hello",
        conversation_id=conv_id,
        birth=REF_BIRTH,
        remember_details=True,
    )
    assert chat_client.get(url, headers=_headers(CLIENT_A)).json()["remember_details"] is True
    assert chat_client.delete(url + "/profile", headers=_headers(CLIENT_B)).status_code == 404
    response = chat_client.delete(url + "/profile", headers=_headers(CLIENT_A))
    assert response.status_code == 200
    assert response.json()["forgotten"] is True
    conv = chat_client.get(url, headers=_headers(CLIENT_A)).json()
    assert conv["remember_details"] is False
    assert conv["profile"] is None
    ask = _post_chat(chat_client, "Moon sign", conversation_id=conv_id).json()
    assert ask["needs_details"] is True


def test_chat_default_does_not_remember_birth_details(chat_client):
    body = _post_chat(chat_client, "Generate my Kundli", birth=REF_BIRTH).json()
    conv_id = body["conversation_id"]
    conv = chat_client.get(f"/api/conversations/{conv_id}", headers=_headers(CLIENT_A)).json()
    assert conv["remember_details"] is False
    assert conv["profile"] is None
    follow = _post_chat(chat_client, "Moon sign", conversation_id=conv_id).json()
    assert follow["needs_details"] is True


# ---------------------------------------------------------------------------
# Limits, input safety and headers
# ---------------------------------------------------------------------------

def test_store_limits_are_enforced(chat_client):
    store = chat_store.get_store()
    scope = "limit-test-scope"
    for index in range(chat_store.MAX_CONVERSATIONS_PER_CLIENT):
        store.create_conversation(scope, f"Chat {index}")
    with pytest.raises(chat_store.ChatLimitError):
        store.create_conversation(scope, "One too many")

    conv_id = store.create_conversation("message-limit-scope", "Long chat")
    for index in range(chat_store.MAX_MESSAGES_PER_CONVERSATION + 5):
        store.append_message(conv_id, "message-limit-scope", "user", f"message {index}")
    conv = store.get_conversation(conv_id, "message-limit-scope", include_messages=True)
    assert conv is not None
    assert len(conv["messages"]) <= chat_store.MAX_MESSAGES_PER_CONVERSATION
    assert conv["messages"][-1]["content"] == f"message {chat_store.MAX_MESSAGES_PER_CONVERSATION + 4}"
    assert conv["messages"][0]["content"] != "message 0"


def test_chat_does_not_execute_commands(chat_client, tmp_path):
    sentinel = tmp_path / "pwned.txt"
    payload = f"hello $(touch {sentinel}) `touch {sentinel}` ; touch {sentinel} #"
    response = _post_chat(chat_client, payload)
    assert response.status_code == 200
    body = response.json()
    assert body["needs_details"] is True
    assert not sentinel.exists(), "chat input must never be executed as a shell command"
    conv = chat_client.get(
        f"/api/conversations/{body['conversation_id']}",
        headers=_headers(CLIENT_A),
    ).json()
    assert conv["messages"][0]["content"] == payload


def test_chat_xss_payload_stays_json_and_untrusted(chat_client):
    payload = "<script>alert(1)</script><img src=x onerror=alert(1)>"
    response = _post_chat(chat_client, payload)
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("application/json")
    body = response.json()
    assert payload in body["user_message"]["content"]
    assert "<script>" not in body["message"]["content"]


def test_chat_endpoints_have_security_headers(chat_client):
    checks = [
        chat_client.get("/api/chat/status"),
        chat_client.get("/api/conversations", headers=_headers(CLIENT_A)),
        _post_chat(chat_client, "hello"),
    ]
    for response in checks:
        assert response.status_code == 200
        assert response.headers["cache-control"] == "no-store"
        assert response.headers["x-content-type-options"] == "nosniff"
        assert response.headers["x-frame-options"] == "DENY"
        assert response.headers["referrer-policy"] == "no-referrer"
        csp = response.headers["content-security-policy"]
        assert "default-src 'self'" in csp
        assert "script-src 'self'" in csp
        assert "unsafe-inline" not in csp
        assert "unsafe-eval" not in csp
