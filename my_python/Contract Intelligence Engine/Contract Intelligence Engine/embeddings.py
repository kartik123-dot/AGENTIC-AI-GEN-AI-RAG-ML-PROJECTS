"""STEP 8 - Sentence-transformer embeddings (normalised, so dot product == cosine)."""
import numpy as np
from config import EMBED_MODEL_NAME

_model = None


def _get_model():
    global _model
    if _model is None:
        from sentence_transformers import SentenceTransformer
        _model = SentenceTransformer(EMBED_MODEL_NAME)
    return _model


def embed_texts(texts, batch_size: int = 32) -> np.ndarray:
    vecs = _get_model().encode(texts, batch_size=batch_size, normalize_embeddings=True, show_progress_bar=False)
    return np.asarray(vecs, dtype=np.float32)


def embed_query(question: str) -> np.ndarray:
    return embed_texts([question])[0]


def to_blob(vec: np.ndarray) -> bytes:
    return vec.astype(np.float32).tobytes()


def from_blob(blob: bytes) -> np.ndarray:
    return np.frombuffer(blob, dtype=np.float32)
