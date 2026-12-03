from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

DEFAULT_KB_DIR = Path(__file__).resolve().parents[3] / "knowledge_base"
_TOKEN_RE = re.compile(r"[a-z0-9]+")


@dataclass(frozen=True)
class LegalPassage:
    """Retrieved legal knowledge passage with source citation and relevance score."""

    chunk_id: str
    source: str
    heading: str
    text: str
    score: float


def _tokenize(text: str) -> list[str]:
    return _TOKEN_RE.findall(text.lower())


class LegalRAGStore:
    """Markdown knowledge-base retriever (local vector/TF-IDF index, pgvector-compatible)."""

    def __init__(self, kb_dir: Path | None = None) -> None:
        self.kb_dir = kb_dir or DEFAULT_KB_DIR
        self.passages: list[LegalPassage] = []
        self._vectors: list[dict[str, float]] = []
        self._idf: dict[str, float] = {}
        self.ingest_directory(self.kb_dir)

    def ingest_directory(self, kb_dir: Path) -> int:
        """Load and chunk Markdown files into searchable passages."""
        self.passages.clear()
        self._vectors.clear()
        if not kb_dir.exists():
            return 0

        raw_chunks: list[tuple[str, str, str, str]] = []
        for md_path in sorted(kb_dir.glob("*.md")):
            content = md_path.read_text(encoding="utf-8")
            current_heading = md_path.stem
            buf: list[str] = []
            idx = 0
            for line in content.splitlines():
                if line.startswith("#"):
                    if buf:
                        text = "\n".join(buf).strip()
                        if text:
                            raw_chunks.append(
                                (f"{md_path.stem}#c{idx}", md_path.name, current_heading, text)
                            )
                            idx += 1
                        buf.clear()
                    current_heading = line.lstrip("# ").strip()
                else:
                    buf.append(line)
            if buf:
                text = "\n".join(buf).strip()
                if text:
                    raw_chunks.append(
                        (f"{md_path.stem}#c{idx}", md_path.name, current_heading, text)
                    )

        doc_freq: Counter[str] = Counter()
        tokenized_docs: list[list[str]] = []
        for _, _, heading, text in raw_chunks:
            toks = _tokenize(f"{heading} {text}")
            tokenized_docs.append(toks)
            for tok in set(toks):
                doc_freq[tok] += 1

        n_docs = max(len(raw_chunks), 1)
        self._idf = {tok: math.log((n_docs + 1) / (df + 1)) + 1.0 for tok, df in doc_freq.items()}

        for (cid, src, heading, text), toks in zip(raw_chunks, tokenized_docs, strict=True):
            tf = Counter(toks)
            vec = {t: (c / max(len(toks), 1)) * self._idf.get(t, 1.0) for t, c in tf.items()}
            self.passages.append(
                LegalPassage(chunk_id=cid, source=src, heading=heading, text=text, score=0.0)
            )
            self._vectors.append(vec)

        return len(self.passages)

    def search(self, query: str, top_k: int = 3) -> list[LegalPassage]:
        """Search legal knowledge passages by cosine similarity."""
        if not self.passages:
            return []
        q_toks = _tokenize(query)
        if not q_toks:
            return []
        q_tf = Counter(q_toks)
        q_vec = {t: (c / len(q_toks)) * self._idf.get(t, 1.0) for t, c in q_tf.items()}
        q_norm = math.sqrt(sum(v * v for v in q_vec.values())) or 1.0

        scored: list[LegalPassage] = []
        for passage, d_vec in zip(self.passages, self._vectors, strict=True):
            dot = sum(q_vec.get(t, 0.0) * w for t, w in d_vec.items())
            d_norm = math.sqrt(sum(w * w for w in d_vec.values())) or 1.0
            sim = dot / (q_norm * d_norm)
            if sim > 0.0:
                scored.append(
                    LegalPassage(
                        chunk_id=passage.chunk_id,
                        source=passage.source,
                        heading=passage.heading,
                        text=passage.text,
                        score=round(sim, 4),
                    )
                )

        scored.sort(key=lambda p: p.score, reverse=True)
        return scored[:top_k]


_DEFAULT_RAG: LegalRAGStore | None = None


def legal_rag_search(query: str, top_k: int = 3) -> list[LegalPassage]:
    """Retrieve top-k legal/format passages with citations."""
    global _DEFAULT_RAG
    if _DEFAULT_RAG is None:
        _DEFAULT_RAG = LegalRAGStore()
    return _DEFAULT_RAG.search(query, top_k=top_k)
