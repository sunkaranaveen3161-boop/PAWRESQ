"""CLIP image embeddings + ChromaDB vector index for Lost & Found photo matching.

- CLIP (`openai/clip-vit-base-patch32`) turns a photo into a 512-number vector. Photos of the
  same animal give vectors pointing in similar directions (high cosine similarity).
- ChromaDB stores those vectors with metadata (report id, LOST/FOUND, animal type, status) in the
  collection `animal_image_embeddings`. It is a search index only: MySQL stays the source of
  truth, and `scripts/reindex_lost_found.py` rebuilds the index from MySQL.

Heavy libraries (torch, transformers, chromadb) are imported only when first used, so the API
starts fast and tests can run with fakes.
"""
import io
import logging
import threading
from functools import lru_cache
from typing import Any, Protocol

from app.core.config import get_settings

log = logging.getLogger(__name__)

COLLECTION = "animal_image_embeddings"


class ImageMatchingError(Exception):
    pass


class ImageEmbedder(Protocol):
    def embed(self, images: list[bytes]) -> list[list[float]]: ...


class VectorIndex(Protocol):
    def upsert(self, ids: list[str], vectors: list[list[float]], metadatas: list[dict[str, Any]]) -> None: ...

    def query(self, vector: list[float], where: dict[str, Any], n: int) -> list[tuple[str, float, dict]]:
        """Most similar items as (id, cosine similarity, metadata), best first."""
        ...

    def delete_report(self, report_id: int) -> None: ...

    def clear(self) -> None: ...


# ------------------------------------------------------------------------------------ CLIP


class ClipEmbedder:
    def __init__(self, model_name: str):
        self.model_name = model_name
        self._lock = threading.Lock()
        self._model = None
        self._processor = None

    def _load(self) -> None:
        if self._model is not None:
            return
        import torch  # noqa: F401  (fail early with a clear error if missing)
        from transformers import CLIPModel, CLIPProcessor

        log.info("Loading CLIP model %s (first use; downloads ~600 MB once)", self.model_name)
        self._model = CLIPModel.from_pretrained(self.model_name).eval()
        import transformers

        # Same (PIL-based) preprocessing on transformers 4 and 5, so vectors stay comparable.
        if int(transformers.__version__.split(".")[0]) >= 5:
            self._processor = CLIPProcessor.from_pretrained(self.model_name, backend="pil")
        else:
            self._processor = CLIPProcessor.from_pretrained(self.model_name, use_fast=False)

    @staticmethod
    def _decode(data: bytes):
        from PIL import Image, ImageOps

        try:
            img = Image.open(io.BytesIO(data))
            img = ImageOps.exif_transpose(img)  # phone photos store rotation in EXIF
            return img.convert("RGB")
        except Exception as e:  # corrupt or unsupported image
            raise ImageMatchingError(f"cannot read image: {type(e).__name__}") from e

    def embed(self, images: list[bytes]) -> list[list[float]]:
        if not images:
            return []
        import torch

        pil_images = [self._decode(b) for b in images]
        with self._lock:  # one inference at a time: bounded CPU and memory
            self._load()
            inputs = self._processor(images=pil_images, return_tensors="pt")
            with torch.no_grad():
                features = self._model.get_image_features(**inputs)
        if not isinstance(features, torch.Tensor):  # transformers 5 returns an output object
            features = features.pooler_output
        features = features / features.norm(dim=-1, keepdim=True)  # unit length: dot product = cosine
        return features.tolist()


# ---------------------------------------------------------------------------------- Chroma


class ChromaImageIndex:
    def __init__(self, path: str):
        import chromadb
        from chromadb.config import Settings as ChromaSettings

        self._lock = threading.Lock()
        self._client = chromadb.PersistentClient(path=path, settings=ChromaSettings(anonymized_telemetry=False))
        self._collection = self._get_collection()

    def _get_collection(self):
        return self._client.get_or_create_collection(
            COLLECTION, metadata={"hnsw:space": "cosine"}, embedding_function=None
        )

    def upsert(self, ids, vectors, metadatas) -> None:
        if ids:
            with self._lock:
                self._collection.upsert(ids=ids, embeddings=vectors, metadatas=metadatas)

    def query(self, vector, where, n):
        with self._lock:
            total = self._collection.count()
            if total == 0:
                return []
            res = self._collection.query(
                query_embeddings=[vector], n_results=min(n, total), where=where,
                include=["distances", "metadatas"],
            )
        ids, dists, metas = res["ids"][0], res["distances"][0], res["metadatas"][0]
        # Chroma's cosine distance is 1 - cosine similarity.
        return [(i, 1.0 - float(d), m) for i, d, m in zip(ids, dists, metas)]

    def delete_report(self, report_id: int) -> None:
        with self._lock:
            self._collection.delete(where={"report_id": report_id})

    def clear(self) -> None:
        with self._lock:
            self._client.delete_collection(COLLECTION)
            self._collection = self._get_collection()


# ------------------------------------------------------------------------------ dependency


class ImageMatcher:
    def __init__(self, embedder: ImageEmbedder, index: VectorIndex):
        self.embedder = embedder
        self.index = index


@lru_cache
def _default_matcher() -> ImageMatcher:
    s = get_settings()
    return ImageMatcher(ClipEmbedder(s.CLIP_MODEL_NAME), ChromaImageIndex(s.CHROMA_PATH))


def get_image_matcher() -> ImageMatcher | None:
    """None when image matching is switched off or can't start (reports are still saved).
    A dependency, so tests can use fakes."""
    if not get_settings().IMAGE_MATCHING_ENABLED:
        return None
    try:
        return _default_matcher()
    except Exception:
        log.exception("Image matching unavailable (are torch, transformers and chromadb installed?)")
        return None
