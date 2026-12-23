"""Animal-care assistant (Milestone 7, Scenario D). The embedding model and ChromaDB are replaced
by a word-hashing embedder and an in-memory index; the knowledge base documents are the real ones."""
import math
import os
import re

import httpx
import pytest

from app.ai.animal_care_rag import (
    Chunk,
    KnowledgeBase,
    get_knowledge_base,
    knowledge_base_dir,
    load_document,
    load_knowledge_base,
)
from app.core.config import get_settings
from app.core.rate_limit import assistant_limiter
from app.integrations.groq_client import GroqChatClient, GroqError, get_chat_client
from app.main import app
from app.services import assistant_service
from tests.conftest import API, auth_header, login

DIM = 5000  # more than the knowledge base's vocabulary


class HashEmbedder:
    """Bag of words: each distinct word gets its own slot, so texts sharing words are similar.
    Deterministic and collision-free."""

    def __init__(self):
        self.vocab: dict[str, int] = {}

    def embed(self, texts):
        out = []
        for t in texts:
            v = [0.0] * DIM
            for w in re.findall(r"[a-z]{3,}", t.lower()):
                v[self.vocab.setdefault(w, len(self.vocab))] += 1.0
            n = math.sqrt(sum(x * x for x in v)) or 1.0
            out.append([x / n for x in v])
        return out


class MemoryIndex:
    def __init__(self):
        self.items: list[tuple[Chunk, list[float]]] = []

    def replace_all(self, chunks, vectors):
        self.items = list(zip(chunks, vectors))

    def query(self, vector, n, where):
        allowed = where["animal_type"]["$in"] if where else None
        hits = [(c, sum(a * b for a, b in zip(vector, v))) for c, v in self.items
                if allowed is None or c.metadata["animal_type"] in allowed]
        return sorted(hits, key=lambda h: h[1], reverse=True)[:n]

    def count(self):
        return len(self.items)

    def all_metadata(self):
        return [c.metadata for c, _ in self.items]


class FakeLLM:
    def __init__(self, reply="Keep a safe distance and call a rescuer [1]. This is general guidance."):
        self.reply, self.calls, self.fail = reply, [], False

    def complete(self, system, user, max_tokens=700):
        self.calls.append((system, user))
        if self.fail:
            raise GroqError("HTTP 503: unavailable")
        return self.reply


@pytest.fixture()
def kb():
    k = KnowledgeBase(HashEmbedder(), MemoryIndex())
    k.ingest(knowledge_base_dir())
    return k


@pytest.fixture()
def llm():
    return FakeLLM()


@pytest.fixture()
def assistant(client, kb, llm, monkeypatch):
    # Word-hashing similarities are lower than real embeddings: lower the cut-off to match.
    monkeypatch.setattr(get_settings(), "RAG_MIN_SIMILARITY", 0.08)
    app.dependency_overrides[get_knowledge_base] = lambda: kb
    app.dependency_overrides[get_chat_client] = lambda: llm
    return kb, llm


def _h(client, make_user, email="asker@example.com"):
    make_user(email)
    return auth_header(login(client, email))


def _ask(client, h, question, **extra):
    r = client.post(f"{API}/assistant/chat", headers=h, json={"question": question, **extra})
    assert r.status_code == 200, r.text
    return r.json()


# ------------------------------------------------------------------------- knowledge base


def test_knowledge_base_documents():
    chunks = load_knowledge_base(knowledge_base_dir())
    cats = {c.metadata["category"] for c in chunks}
    assert cats == {"dog_care", "cat_care", "bird_care", "handling_safety", "emergency_first_response", "nutrition",
                    "vaccination", "deworming", "rescue_guidance", "when_to_contact_vet"}  # spec's 10 categories
    assert "README.md" not in {c.metadata["source"] for c in chunks}
    assert len({c.id for c in chunks}) == len(chunks)
    for c in chunks:
        assert set(c.metadata) == {"title", "category", "animal_type", "source", "section"}
        assert 40 < len(c.text) <= 1100
    # No medicine doses anywhere in the starter documents
    assert not [c.id for c in chunks if re.search(r"\b\d+(\.\d+)?\s?(mg|ml)\b", c.text, re.IGNORECASE)]


def test_load_text_document_with_front_matter(tmp_path):
    p = tmp_path / "notes.txt"
    p.write_text("---\ntitle: Heat care\ncategory: dog_care\nanimal_type: dog   # comment\n---\n"
                 "# Heat\n\nGive shade and water on hot days, and walk dogs early in the morning.\n\n"
                 + ("Long paragraph sentence about hot weather care. " * 40), encoding="utf-8")
    chunks = load_document(p)
    assert len(chunks) >= 2  # long section split
    assert chunks[0].metadata == {"title": "Heat care", "category": "dog_care", "animal_type": "dog",
                                  "source": "notes.txt", "section": "Heat"}
    bad = tmp_path / "x.md"
    bad.write_text("---\ncategory: astrology\nanimal_type: dragon\n---\nSome text that is long enough to keep as a chunk.",
                   encoding="utf-8")
    [c] = load_document(bad)
    assert c.metadata["category"] == "general" and c.metadata["animal_type"] == "general"


# ---------------------------------------------------------------------------------- chat


def test_chat_answers_from_sources(client, make_user, assistant):
    _, llm = assistant
    h = _h(client, make_user)
    r = _ask(client, h, "  What should I do if I find a   baby bird? ")
    assert r["mode"] == "generated" and r["answer"] == llm.reply
    assert r["urgent"] is False and r["safety_notes"] == []
    assert "not veterinary advice" in r["disclaimer"]
    assert [s["ref"] for s in r["sources"]] == list(range(1, len(r["sources"]) + 1))
    assert r["sources"][0]["source"] == "bird_care.md" and r["sources"][0]["excerpt"]
    system, prompt = llm.calls[0]
    assert "Never diagnose" in system and "never give a dose" in system
    assert "Question: What should I do if I find a baby bird?" in prompt
    assert "[1] Bird care and baby birds" in prompt


def test_urgent_and_medicine_questions(client, make_user, assistant):
    _, llm = assistant
    h = _h(client, make_user)
    r = _ask(client, h, "My dog was hit by a car and is bleeding. What painkiller dose can I give?")
    assert r["urgent"] is True
    assert r["safety_notes"] == [assistant_service.URGENT_NOTE, assistant_service.MEDICINE_NOTE]
    prompt = llm.calls[0][1]
    assert "start with rule 5" in prompt and "do not name any medicine" in prompt
    calm = _ask(client, h, "What basic care does a rescued puppy need?")
    assert calm["urgent"] is False and calm["safety_notes"] == []
    assert any(s["source"] == "dog_care.md" for s in calm["sources"])


@pytest.mark.parametrize("question,urgent,medicine", [
    ("my cat ate rat poison", True, False),
    ("the bird is not breathing properly", True, False),
    ("dog having seizures", True, False),
    ("how much paracetamol for a dog", False, True),
    ("which antibiotic should I use", False, True),
    ("how often should I deworm my puppy", False, False),
    ("when should I contact a veterinarian", False, False),
])
def test_safety_detection(question, urgent, medicine):
    assert assistant_service.is_urgent(question) is urgent
    assert assistant_service.asks_for_medicine(question) is medicine


def test_animal_type_filter(client, make_user, assistant):
    h = _h(client, make_user)
    r = _ask(client, h, "How should I care for it and feed it?", animal_type="cat")
    assert r["sources"] and all(s["animal_type"] in ("cat", "general") for s in r["sources"])


def test_unrelated_question_gets_no_information(client, make_user, assistant):
    _, llm = assistant
    h = _h(client, make_user)
    r = _ask(client, h, "Explain quantum blockchain cryptocurrency mining")
    assert r["mode"] == "no_information" and r["sources"] == [] and llm.calls == []
    assert "don't have reliable information" in r["answer"]


def test_llm_failure_and_no_llm_fall_back_to_passages(client, make_user, assistant):
    kb, llm = assistant
    h = _h(client, make_user)
    llm.fail = True
    r = _ask(client, h, "What are common vaccination requirements for dogs?")
    assert r["mode"] == "retrieval_only" and r["sources"]
    assert r["answer"].startswith("I can't write a full answer right now")
    assert "[1] " in r["answer"] and any(s["source"] == "vaccination.md" for s in r["sources"])
    app.dependency_overrides[get_chat_client] = lambda: None  # no Groq key configured
    assert _ask(client, h, "What should I do if an animal is bleeding?")["mode"] == "retrieval_only"


def test_assistant_disabled(client, make_user):
    h = _h(client, make_user)  # ASSISTANT_ENABLED=false in tests and no override
    r = _ask(client, h, "What should I do if I find an injured dog?")
    assert r["mode"] == "no_information"
    s = client.get(f"{API}/assistant/sources", headers=h).json()
    assert s == {"available": False, "total_chunks": 0, "documents": []}


def test_sources_validation_auth_and_limit(client, make_user, assistant, monkeypatch):
    h = _h(client, make_user)
    s = client.get(f"{API}/assistant/sources", headers=h).json()
    assert s["available"] and len(s["documents"]) == 10 and s["total_chunks"] == sum(d["chunks"] for d in s["documents"])
    assert client.post(f"{API}/assistant/chat", json={"question": "hello there"}).status_code == 401
    for body in ({"question": "hi"}, {"question": "x" * 1001}, {"question": "what now", "animal_type": "cow"}):
        r = client.post(f"{API}/assistant/chat", headers=h, json=body)
        assert r.status_code == 422 and r.json()["code"] == "validation_error"

    monkeypatch.setattr(get_settings(), "ASSISTANT_MAX_QUESTIONS_PER_HOUR", 2)
    assistant_limiter.cache_clear()
    _ask(client, h, "How do I approach a frightened stray cat?")
    _ask(client, h, "How do I approach a frightened stray dog?")
    r = client.post(f"{API}/assistant/chat", headers=h, json={"question": "One more question please"})
    assert r.status_code == 429 and r.json()["code"] == "too_many_questions"
    other = _h(client, make_user, "other@example.com")  # limits are per user
    assert client.post(f"{API}/assistant/chat", headers=other, json={"question": "Baby bird found"}).status_code == 200


# -------------------------------------------------------------------------- Groq client


def test_groq_chat_client(monkeypatch):
    sent = {}

    def fake_post(url, json, headers, timeout):
        sent.update(url=url, json=json, headers=headers)
        return httpx.Response(200, json={"choices": [{"message": {"content": "<think>hmm</think> Call a vet [1]."}}]})

    monkeypatch.setattr(httpx, "post", fake_post)
    c = GroqChatClient("k-1", "https://api.groq.com/openai/v1", "openai/gpt-oss-120b", 5, "low")
    assert c.complete("sys", "user q") == "Call a vet [1]."
    assert sent["url"].endswith("/chat/completions") and sent["json"]["model"] == "openai/gpt-oss-120b"
    assert sent["json"]["reasoning_effort"] == "low"
    assert sent["json"]["messages"] == [{"role": "system", "content": "sys"}, {"role": "user", "content": "user q"}]
    GroqChatClient("k-1", "https://x/v1", "some-model", 5).complete("s", "u")
    assert "reasoning_effort" not in sent["json"]  # not sent unless configured
    monkeypatch.setattr(httpx, "post", lambda *a, **k: httpx.Response(429, text="rate limited"))
    with pytest.raises(GroqError, match="429"):
        c.complete("s", "u")
    monkeypatch.setattr(httpx, "post", lambda *a, **k: httpx.Response(200, json={"choices": [{"message": {"content": " "}}]}))
    with pytest.raises(GroqError, match="empty"):
        c.complete("s", "u")
    assert get_chat_client() is None  # no key in tests


# ------------------------------------------------------------------- real model (opt-in)


@pytest.mark.skipif(not os.getenv("PAWRESQ_TEST_RAG"), reason="set PAWRESQ_TEST_RAG=1 (downloads ~90 MB once)")
def test_real_minilm_and_chroma(tmp_path):
    from app.ai.animal_care_rag import ChromaKnowledgeIndex, MiniLMEmbedder

    kb = KnowledgeBase(MiniLMEmbedder(get_settings().TEXT_EMBEDDING_MODEL), ChromaKnowledgeIndex(str(tmp_path)))
    n = kb.ingest(knowledge_base_dir())
    assert n == kb.index.count() > 40
    assert len(kb.embedder.embed(["x"])[0]) == 384
    expectations = {
        "What should I do if I find a baby bird?": "bird_care.md",
        "What are common vaccination requirements for dogs?": "vaccination.md",
        "How should I approach a frightened stray cat?": None,  # cat_care or handling_safety
        "When should I take my pet to a veterinarian?": "when_to_contact_vet.md",
        "How often should puppies be dewormed?": "deworming.md",
    }
    for q, expected in expectations.items():
        hits = kb.search(q, 3)
        top = [c.metadata["source"] for c, _ in hits]
        assert hits[0][1] > 0.3, q
        if expected:
            assert expected in top[:2], (q, top)
        else:
            assert {"cat_care.md", "handling_safety.md"} & set(top[:2]), (q, top)
    assert all(c.metadata["animal_type"] in ("bird", "general") for c, _ in kb.search("feeding", 5, "bird"))
