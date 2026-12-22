import json

import pytest
from fastapi.testclient import TestClient
from qdrant_client import QdrantClient

from app.answer import NOT_FOUND, answer
from app.main import create_app
from app.retrieval import bm25, search, tokens
from ingestion.index import build
from ingestion.parse import load_chunks

CHUNKS = load_chunks("sample_data")
WORDS = ["refund", "return", "battery", "password", "delivery", "warranty"]


def fake_embed(texts, kind):
    return [[1.0 + t.lower().count(w) for w in WORDS] for t in texts]


def fake_chat(reply):
    return lambda system, user, schema: json.dumps(reply)


@pytest.fixture
def client():
    qdrant = QdrantClient(":memory:")
    build(qdrant, CHUNKS, fake_embed)
    return qdrant


def test_chunks_keep_page_and_version():
    by_id = {(c.doc_id, c.location) for c in CHUNKS}
    assert ("warranty", "page 2") in by_id and ("returns-2025", "Return window") in by_id


def test_keyword_search_finds_exact_code():
    scores = bm25("What is E-22?", ["code E-14 overheating", "code E-22 speed sensor"])
    assert scores[1] > scores[0] and "e-22" in tokens("E-22")


@pytest.mark.parametrize("config", ["dense", "hybrid", "hybrid_current"])
def test_public_never_sees_staff_passages(client, config):
    found = search(client, "refund approval limits finance manager", "public", config, 50, fake_embed)
    assert found and all(p["audience"] == "public" for p in found)


def test_staff_can_see_staff_passages(client):
    found = search(client, "refund approval limits finance manager", "staff", "hybrid", 5, fake_embed)
    assert any(p["doc_id"] == "refund-approvals" for p in found)


def test_superseded_versions_are_dropped(client):
    found = search(client, "return window days", "public", "hybrid_current", 50, fake_embed)
    assert all(p["current"] for p in found)


def test_unknown_role_fails_closed(client):
    with pytest.raises(KeyError):
        search(client, "refund", "admin", embed_fn=fake_embed)


@pytest.mark.parametrize("reply", [
    {"answerable": True, "answer": "Yes", "citations": []},
    {"answerable": True, "answer": "Yes", "citations": [99]},
    {"answerable": False, "answer": "Maybe", "citations": [1]},
    {"nonsense": 1},
])
def test_unsupported_answers_are_withheld(reply):
    passages = [CHUNKS[0].to_dict()]
    assert answer("q?", passages, fake_chat(reply), style="decide_first")["answer"] == NOT_FOUND


def test_api(client, monkeypatch):
    monkeypatch.setenv("STAFF_TOKEN", "test-token")
    def chat(system, user, schema):  # quotes the first passage it was given
        quote = user.split("\n")[2]
        return json.dumps({"quote": quote, "citations": [1], "answer": "Stated.", "answerable": True})

    web = TestClient(create_app(client, fake_embed, chat))
    body = {"question": "What are the refund approval limits?"}
    public = web.post("/ask", json=body).json()
    assert public["sources"] and all(s["audience"] == "public" for s in public["sources"])
    assert web.post("/ask", json=body, headers={"X-Staff-Token": "wrong"}).status_code == 401
    assert web.post("/ask", json=body, headers={"X-Staff-Token": "test-token"}).status_code == 200
    assert web.post("/ask", json={**body, "role": "staff"}).status_code == 422
    assert web.get("/").status_code == 200


@pytest.mark.parametrize("quote, shown", [(CHUNKS[0].text, True), ("Invented sentence.", False), ("", False)])
def test_quote_must_appear_in_cited_passage(quote, shown):
    reply = {"quote": quote, "citations": [1], "answer": "A.", "answerable": True}
    result = answer("q?", [CHUNKS[0].to_dict()], fake_chat(reply), style="quote_first")
    assert result["answerable"] is shown
