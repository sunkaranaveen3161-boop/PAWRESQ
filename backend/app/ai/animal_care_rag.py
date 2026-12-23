"""Animal-care knowledge base for the assistant (spec Module 6 and §14, collection 1).

- Documents (.md, .txt, .pdf) in knowledge_base/ are split into chunks of a few paragraphs,
  each keeping its document title and section heading.
- A text embedding model (all-MiniLM-L6-v2, 384 numbers per chunk; separate from CLIP, as the
  spec requires) turns chunks and questions into vectors.
- ChromaDB collection `animal_care_knowledge` stores chunk text, vector and metadata
  (source, title, category, animal_type, section/page).

Heavy libraries load on first use, so the API starts fast and tests can use fakes.
"""
import logging
import re
import threading
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any, Protocol

from app.core.config import get_settings

log = logging.getLogger(__name__)

COLLECTION = "animal_care_knowledge"
DOC_SUFFIXES = {".md", ".txt", ".pdf"}
CATEGORIES = {"dog_care", "cat_care", "bird_care", "handling_safety", "emergency_first_response", "nutrition",
              "vaccination", "deworming", "rescue_guidance", "when_to_contact_vet", "general"}
ANIMAL_TYPES = {"dog", "cat", "bird", "general"}
MAX_CHUNK_CHARS = 1000


def knowledge_base_dir() -> Path:
    configured = get_settings().KNOWLEDGE_BASE_PATH
    if configured:
        return Path(configured)
    return Path(__file__).resolve().parents[3] / "knowledge_base"  # PAWRESQ/knowledge_base


# ------------------------------------------------------------------------- documents


@dataclass
class Chunk:
    id: str
    text: str
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class Section:
    heading: str
    text: str


def _front_matter(text: str) -> tuple[dict[str, str], str]:
    if not text.startswith("---"):
        return {}, text
    end = text.find("\n---", 3)
    if end == -1:
        return {}, text
    meta = {}
    for line in text[3:end].splitlines():
        if ":" in line:
            key, value = line.split(":", 1)
            meta[key.strip()] = value.split("#")[0].strip()
    return meta, text[end + 4:]


def _markdown_sections(body: str) -> list[Section]:
    sections, heading, lines = [], "", []
    for line in body.splitlines():
        m = re.match(r"^(#{1,6})\s+(.*)", line)
        if m:
            if "\n".join(lines).strip():
                sections.append(Section(heading, "\n".join(lines).strip()))
            heading, lines = m.group(2).strip(), []
        else:
            lines.append(line)
    if "\n".join(lines).strip():
        sections.append(Section(heading, "\n".join(lines).strip()))
    return sections


def _pdf_sections(path: Path) -> list[Section]:
    from pypdf import PdfReader

    reader = PdfReader(str(path))
    return [Section(f"page {i}", text.strip()) for i, page in enumerate(reader.pages, start=1)
            if (text := page.extract_text() or "").strip()]


def _clean(text: str) -> str:
    text = re.sub(r"[ \t]+", " ", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def _split(text: str, limit: int = MAX_CHUNK_CHARS) -> list[str]:
    """Group paragraphs into pieces of at most `limit` characters (long paragraphs by sentence)."""
    pieces, current = [], ""
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    for para in paragraphs:
        parts = [para] if len(para) <= limit else re.split(r"(?<=[.!?])\s+", para)
        for part in parts:
            if current and len(current) + len(part) + 2 > limit:
                pieces.append(current)
                current = ""
            current = f"{current}\n\n{part}" if current else part
    if current:
        pieces.append(current)
    return pieces


def load_document(path: Path) -> list[Chunk]:
    if path.suffix.lower() == ".pdf":
        stem = path.stem
        category = stem.split("__")[0] if "__" in stem and stem.split("__")[0] in CATEGORIES else "general"
        meta = {"title": stem.replace("__", " - ").replace("_", " "), "category": category, "animal_type": "general"}
        sections = _pdf_sections(path)
    else:
        raw_meta, body = _front_matter(path.read_text(encoding="utf-8"))
        meta = {
            "title": raw_meta.get("title") or path.stem.replace("_", " "),
            "category": raw_meta.get("category", "general") if raw_meta.get("category") in CATEGORIES else "general",
            "animal_type": raw_meta.get("animal_type", "general")
            if raw_meta.get("animal_type") in ANIMAL_TYPES else "general",
        }
        sections = _markdown_sections(body)

    chunks = []
    for s_index, section in enumerate(sections):
        if section.heading == meta["title"] and s_index == 0 and len(section.text) < 40:
            continue
        for p_index, piece in enumerate(_split(_clean(section.text))):
            if len(piece) < 40:  # headings without content, page numbers
                continue
            heading = section.heading or meta["title"]
            chunks.append(Chunk(
                id=f"{path.name}#{s_index}.{p_index}",
                # The heading is embedded with the text: "Bleeding" sections match bleeding questions.
                text=f"{heading}\n{piece}",
                metadata={**meta, "source": path.name, "section": heading},
            ))
    return chunks


def load_knowledge_base(folder: Path) -> list[Chunk]:
    chunks = []
    for path in sorted(folder.iterdir()):
        if path.suffix.lower() in DOC_SUFFIXES and path.name.lower() != "readme.md":
            chunks.extend(load_document(path))
    return chunks


# --------------------------------------------------------------------- model and index


class TextEmbedder(Protocol):
    def embed(self, texts: list[str]) -> list[list[float]]: ...


class KnowledgeIndex(Protocol):
    def replace_all(self, chunks: list[Chunk], vectors: list[list[float]]) -> None: ...

    def query(self, vector: list[float], n: int, where: dict | None) -> list[tuple[Chunk, float]]:
        """Most similar chunks with cosine similarity, best first."""
        ...

    def count(self) -> int: ...

    def all_metadata(self) -> list[dict]: ...


class MiniLMEmbedder:
    def __init__(self, model_name: str):
        self.model_name = model_name
        self._lock = threading.Lock()
        self._model = None

    def embed(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        with self._lock:
            if self._model is None:
                from sentence_transformers import SentenceTransformer

                log.info("Loading text embedding model %s (first use; downloads ~90 MB once)", self.model_name)
                self._model = SentenceTransformer(self.model_name, device="cpu")
            vectors = self._model.encode(texts, normalize_embeddings=True, batch_size=32)
        return vectors.tolist()


class ChromaKnowledgeIndex:
    def __init__(self, path: str):
        import chromadb
        from chromadb.config import Settings as ChromaSettings

        self._lock = threading.Lock()
        self._client = chromadb.PersistentClient(path=path, settings=ChromaSettings(anonymized_telemetry=False))
        self._collection = self._get()

    def _get(self):
        return self._client.get_or_create_collection(COLLECTION, metadata={"hnsw:space": "cosine"},
                                                     embedding_function=None)

    def replace_all(self, chunks, vectors) -> None:
        with self._lock:
            self._client.delete_collection(COLLECTION)
            self._collection = self._get()
            for i in range(0, len(chunks), 200):
                batch = chunks[i:i + 200]
                self._collection.add(ids=[c.id for c in batch], documents=[c.text for c in batch],
                                     metadatas=[c.metadata for c in batch], embeddings=vectors[i:i + 200])

    def query(self, vector, n, where):
        with self._lock:
            total = self._collection.count()
            if total == 0:
                return []
            res = self._collection.query(query_embeddings=[vector], n_results=min(n, total), where=where or None,
                                         include=["documents", "metadatas", "distances"])
        return [(Chunk(i, d, m), 1.0 - float(dist))
                for i, d, m, dist in zip(res["ids"][0], res["documents"][0], res["metadatas"][0], res["distances"][0])]

    def count(self) -> int:
        with self._lock:
            return self._collection.count()

    def all_metadata(self) -> list[dict]:
        with self._lock:
            return self._collection.get(include=["metadatas"])["metadatas"]


@dataclass
class KnowledgeBase:
    embedder: TextEmbedder
    index: KnowledgeIndex

    def ingest(self, folder: Path) -> int:
        chunks = load_knowledge_base(folder)
        self.index.replace_all(chunks, self.embedder.embed([c.text for c in chunks]))
        return len(chunks)

    def search(self, question: str, n: int, animal_type: str | None = None) -> list[tuple[Chunk, float]]:
        where = {"animal_type": {"$in": [animal_type, "general"]}} if animal_type else None
        [vector] = self.embedder.embed([question])
        return self.index.query(vector, n, where)


@lru_cache
def _default_knowledge_base() -> KnowledgeBase:
    s = get_settings()
    return KnowledgeBase(MiniLMEmbedder(s.TEXT_EMBEDDING_MODEL), ChromaKnowledgeIndex(s.CHROMA_PATH))


def get_knowledge_base() -> KnowledgeBase | None:
    """None when the assistant is switched off or can't start. A dependency, so tests can fake it."""
    if not get_settings().ASSISTANT_ENABLED:
        return None
    try:
        return _default_knowledge_base()
    except Exception:
        log.exception("Animal-care knowledge base unavailable (are sentence-transformers and chromadb installed?)")
        return None
