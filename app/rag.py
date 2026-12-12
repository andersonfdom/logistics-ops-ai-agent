"""RAG layer: chunking + TF-IDF hybrid retrieval, with an optional dense
embedding provider behind a clean interface.

Default mode is fully offline and dependency-free (pure Python TF-IDF).
Dense embeddings are opt-in only: set RAG_EMBEDDINGS=1 and install
sentence-transformers. If the library is missing, retrieval falls back
to TF-IDF instead of crashing.
"""
from __future__ import annotations

import math
import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol

STOPWORDS = {
    "the", "a", "an", "and", "or", "of", "to", "in", "on", "for", "with",
    "is", "are", "was", "were", "be", "by", "at", "as", "it", "its", "this",
    "that", "when", "whenever", "how", "what", "why", "do", "does", "did",
    "not", "no", "if", "then", "than", "from", "into", "over", "under",
    "after", "before", "more", "most", "only", "also", "can", "will",
}

TOKEN_RE = re.compile(r"[a-z0-9]+")


def tokenize(text: str) -> list[str]:
    return [t for t in TOKEN_RE.findall(text.lower()) if t not in STOPWORDS]


@dataclass
class Citation:
    runbook_id: str
    section: str
    excerpt: str
    score: float


@dataclass
class Chunk:
    runbook_id: str
    section: str
    text: str
    tokens: list[str] = field(default_factory=list)


def _chunk_tokens(runbook_id: str, text: str) -> list[str]:
    """Section tokens plus the runbook's own name tokens (e.g. 'kafka',
    'rollback'), so a query naming a runbook topic matches its chunks.
    The excerpt shown to users is unchanged."""
    name_tokens = [t for t in runbook_id.replace("-", " ").split() if t not in {"rb"} and len(t) > 2]
    return tokenize(text) + name_tokens


def load_runbooks(runbooks_dir: Path | str) -> list[Chunk]:
    """Parse every ``*.md`` runbook into one chunk per ``##`` section."""
    chunks: list[Chunk] = []
    for path in sorted(Path(runbooks_dir).glob("*.md")):
        runbook_id = path.stem
        current_section = "Overview"
        buf: list[str] = []
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.startswith("## "):
                if buf:
                    text = " ".join(buf).strip()
                    if text:
                        chunks.append(Chunk(runbook_id, current_section, text, _chunk_tokens(runbook_id, text)))
                current_section = line[3:].strip()
                buf = []
            elif line.startswith("# "):
                continue
            else:
                buf.append(line)
        if buf:
            text = " ".join(buf).strip()
            if text:
                chunks.append(Chunk(runbook_id, current_section, text, _chunk_tokens(runbook_id, text)))
    return chunks


class EmbeddingProvider(Protocol):
    name: str

    def embed(self, texts: list[str]) -> list[list[float]]: ...


class SentenceTransformerProvider:
    """Optional dense embeddings. Import is lazy so the module never
    crashes when sentence-transformers is not installed."""

    name = "sentence-transformers"

    def __init__(self, model: str = "all-MiniLM-L6-v2"):
        from sentence_transformers import SentenceTransformer  # type: ignore

        self._model = SentenceTransformer(model)

    def embed(self, texts: list[str]) -> list[list[float]]:
        return [list(map(float, v)) for v in self._model.encode(texts, normalize_embeddings=True)]


def get_embedding_provider() -> EmbeddingProvider | None:
    if os.environ.get("RAG_EMBEDDINGS") != "1":
        return None
    try:
        return SentenceTransformerProvider()
    except Exception:
        return None


class Retriever:
    """Hybrid TF-IDF retrieval (default). Dense retrieval is used only
    when a provider is supplied and works; otherwise TF-IDF is used."""

    def __init__(self, chunks: list[Chunk], embedding_provider: EmbeddingProvider | None = None):
        self.chunks = chunks
        self.embedding_provider = embedding_provider
        self._doc_freq: dict[str, int] = {}
        for chunk in chunks:
            for tok in set(chunk.tokens):
                self._doc_freq[tok] = self._doc_freq.get(tok, 0) + 1
        self._n = max(len(chunks), 1)
        self._tfidf: list[dict[str, float]] = [self._tfidf_vec(c.tokens) for c in chunks]
        self._dense: list[list[float]] | None = None
        if embedding_provider is not None:
            try:
                self._dense = embedding_provider.embed([c.text for c in chunks])
            except Exception:
                self._dense = None

    def _idf(self, tok: str) -> float:
        return math.log((self._n + 1) / (self._doc_freq.get(tok, 0) + 0.5)) + 1.0

    def _tfidf_vec(self, tokens: list[str]) -> dict[str, float]:
        vec: dict[str, float] = {}
        for tok in tokens:
            vec[tok] = vec.get(tok, 0.0) + 1.0
        for tok, count in list(vec.items()):
            vec[tok] = (1.0 + math.log(count)) * self._idf(tok)
        norm = math.sqrt(sum(v * v for v in vec.values())) or 1.0
        return {tok: v / norm for tok, v in vec.items()}

    @staticmethod
    def _cosine(a: dict[str, float], b: dict[str, float]) -> float:
        return sum(a.get(k, 0.0) * v for k, v in b.items())

    def search(self, query: str, top_k: int = 3) -> list[Citation]:
        query_tokens = tokenize(query)
        if not query_tokens:
            return []
        qvec = self._tfidf_vec(query_tokens)
        qset = set(query_tokens)
        scored: list[tuple[float, Chunk]] = []
        for chunk, vec in zip(self.chunks, self._tfidf):
            cos = self._cosine(qvec, vec)
            overlap = len(qset & set(chunk.tokens)) / max(len(qset), 1)
            score = 0.7 * cos + 0.3 * overlap
            # Small dense bonus when embeddings are available.
            if self._dense is not None:
                idx = self.chunks.index(chunk)
                try:
                    q_dense = self.embedding_provider.embed([query])[0]  # type: ignore
                    dense_cos = sum(a * b for a, b in zip(q_dense, self._dense[idx]))
                    score = 0.5 * score + 0.5 * max(dense_cos, 0.0)
                except Exception:
                    pass
            scored.append((score, chunk))
        scored.sort(key=lambda item: item[0], reverse=True)
        out: list[Citation] = []
        for score, chunk in scored[:top_k]:
            if score <= 0:
                continue
            excerpt = chunk.text[:240] + ("..." if len(chunk.text) > 240 else "")
            out.append(Citation(chunk.runbook_id, chunk.section, excerpt, round(float(score), 4)))
        return out


def default_retriever(runbooks_dir: Path | str | None = None) -> Retriever:
    base = Path(runbooks_dir) if runbooks_dir else Path(__file__).resolve().parent.parent / "data" / "runbooks"
    return Retriever(load_runbooks(base), embedding_provider=get_embedding_provider())
