"""Animal-care assistant (spec Module 6, Scenario D): retrieve passages, then ask the LLM to answer
only from them, with numbered source references and the spec's safety rules."""
import logging
import re
from collections import defaultdict

from app.ai.animal_care_rag import Chunk, KnowledgeBase
from app.core.config import get_settings
from app.integrations.groq_client import GroqChatClient, GroqError
from app.schemas.assistant import (
    ChatResponse,
    KnowledgeSource,
    SourceRef,
    SourcesResponse,
)

log = logging.getLogger(__name__)

SYSTEM_PROMPT = """You are the PAWRESQ animal-care assistant. You give general animal-care and rescue guidance to members of the public in India.

Rules (always follow them):
1. Use ONLY the numbered sources provided. Cite them like [1] or [2][3] after the sentences they support.
2. If the sources do not contain enough information to answer, say so plainly and suggest asking a veterinarian. Do not fill gaps from memory.
3. Never diagnose a disease or condition. Never name a medicine to give, and never give a dose or dosage, even if asked. Explain that only a veterinarian can do that.
4. You do not replace a veterinarian. Make clear that this is general guidance, not professional medical advice.
5. For serious injuries, heavy bleeding, breathing difficulty, poisoning, seizures, collapse or other urgent signs, tell the person first to contact a veterinarian or rescue organisation immediately (and that they can report an emergency in the PAWRESQ app).
6. Be practical and calm. Use short paragraphs or a short list, about 80 to 200 words. Do not invent phone numbers, organisations or facts."""

NO_INFO = ("I don't have reliable information about this in the PAWRESQ knowledge base, so I can't answer it "
           "safely. Please ask a veterinarian or a local animal rescue organisation.")
URGENT_NOTE = ("This may be an emergency. Contact a veterinarian or rescue organisation immediately, and report "
               "it in the PAWRESQ app so nearby rescuers are alerted.")
MEDICINE_NOTE = ("The assistant can't recommend medicines or doses. Only a veterinarian who examines the animal "
                 "can do that; never give human medicines to an animal.")

_URGENT = re.compile(
    r"\b(bleed\w*|blood|not breathing|can'?t breathe|cannot breathe|difficulty breathing|breathing (problem|difficult\w*)"
    r"|chok\w*|poison\w*|toxic|ate (rat|insect|chocolate|medicine|tablet)\w*|swallow\w*|seizure\w*|fit(s|ting)?\b|convuls\w*"
    r"|collaps\w*|unconscious|not moving|can'?t stand|cannot stand|hit by (a )?(car|vehicle|bike|truck|bus)|accident"
    r"|broken (leg|bone)|fracture\w*|burn\w*|heat ?stroke|drown\w*|electrocut\w*|snake ?bite|maggot\w*|deep wound)\b",
    re.IGNORECASE)
_MEDICINE = re.compile(
    r"\b(dose|dosage|how many (mg|ml|tablets?|pills?)|how much (medicine|paracetamol|ibuprofen)|which (medicine|drug|tablet|antibiotic)"
    r"|what (medicine|drug|tablet|antibiotic)|prescri\w*|antibiotic\w*|painkiller\w*|paracetamol|ibuprofen|aspirin|mg/kg)\b",
    re.IGNORECASE)


def is_urgent(question: str) -> bool:
    return bool(_URGENT.search(question))


def asks_for_medicine(question: str) -> bool:
    return bool(_MEDICINE.search(question))


def _excerpt(chunk: Chunk, limit: int = 300) -> str:
    body = chunk.text.split("\n", 1)[-1].strip()  # drop the heading line added for embedding
    body = " ".join(body.split())
    return body if len(body) <= limit else body[: limit - 1].rstrip() + "…"


def _sources(hits: list[tuple[Chunk, float]]) -> list[SourceRef]:
    return [SourceRef(ref=i, title=c.metadata.get("title", ""), source=c.metadata.get("source", ""),
                      section=c.metadata.get("section", ""), category=c.metadata.get("category", "general"),
                      animal_type=c.metadata.get("animal_type", "general"), excerpt=_excerpt(c), score=round(score, 3))
            for i, (c, score) in enumerate(hits, start=1)]


def _prompt(question: str, hits: list[tuple[Chunk, float]], urgent: bool, medicine: bool) -> str:
    context = "\n\n".join(f"[{i}] {c.metadata.get('title', '')} - {c.metadata.get('section', '')}\n"
                          f"{c.text.split(chr(10), 1)[-1].strip()}" for i, (c, _) in enumerate(hits, start=1))
    notes = []
    if urgent:
        notes.append("The question mentions possible emergency signs: start with rule 5.")
    if medicine:
        notes.append("The question asks about medicine or doses: follow rule 3 and do not name any medicine or dose.")
    return f"Sources:\n{context}\n\n" + ("\n".join(notes) + "\n\n" if notes else "") + f"Question: {question}"


_ODD_CITATION = re.compile(r"【\s*(\d+)[^】]*】")


def normalize_citations(text: str) -> str:
    """Some models (gpt-oss) cite as 【1】 or 【1†L2】; clients expect [1]."""
    return _ODD_CITATION.sub(r"[\1]", text)


def answer(question: str, kb: KnowledgeBase | None, llm: GroqChatClient | None,
           animal_type: str | None = None) -> ChatResponse:
    s = get_settings()
    urgent, medicine = is_urgent(question), asks_for_medicine(question)
    notes = ([URGENT_NOTE] if urgent else []) + ([MEDICINE_NOTE] if medicine else [])

    hits = []
    if kb is not None:
        hits = [(c, sim) for c, sim in kb.search(question, s.RAG_TOP_K, animal_type) if sim >= s.RAG_MIN_SIMILARITY]
    if not hits:
        return ChatResponse(answer=NO_INFO, mode="no_information", urgent=urgent, safety_notes=notes, sources=[])

    sources = _sources(hits)
    if llm is not None:
        try:
            text = normalize_citations(llm.complete(SYSTEM_PROMPT, _prompt(question, hits, urgent, medicine)))
            return ChatResponse(answer=text, mode="generated", urgent=urgent, safety_notes=notes, sources=sources)
        except GroqError as e:
            log.warning("Assistant LLM failed, returning passages only: %s", e)

    lines = ["I can't write a full answer right now, but these passages from the knowledge base look relevant:"]
    lines += [f"[{src.ref}] {src.title} – {src.section}: {src.excerpt}" for src in sources]
    return ChatResponse(answer="\n\n".join(lines), mode="retrieval_only", urgent=urgent, safety_notes=notes,
                        sources=sources)


def list_sources(kb: KnowledgeBase | None) -> SourcesResponse:
    if kb is None:
        return SourcesResponse(available=False, total_chunks=0, documents=[])
    metas = kb.index.all_metadata()
    counts: dict[str, int] = defaultdict(int)
    first: dict[str, dict] = {}
    for m in metas:
        counts[m["source"]] += 1
        first.setdefault(m["source"], m)
    docs = [KnowledgeSource(source=src, title=m.get("title", src), category=m.get("category", "general"),
                            animal_type=m.get("animal_type", "general"), chunks=counts[src])
            for src, m in sorted(first.items(), key=lambda x: (x[1].get("category", ""), x[0]))]
    return SourcesResponse(available=bool(docs), total_chunks=len(metas), documents=docs)
