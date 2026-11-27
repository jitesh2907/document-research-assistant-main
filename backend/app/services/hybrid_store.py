from __future__ import annotations

import re
import threading
import uuid
from dataclasses import dataclass
from pathlib import Path

from qdrant_client import QdrantClient, models as qdrant_models
from rank_bm25 import BM25Okapi

from app.models import DocumentInfo, ParagraphChunk
from app.services.embeddings import EmbeddingService
from app.services.persistence import DatabaseManager


_BM25_TOKEN_RE = re.compile(r"[a-z0-9]+(?:[-_./][a-z0-9]+)*")


def tokenize_for_bm25(text: str) -> list[str]:
    return _BM25_TOKEN_RE.findall(text.lower())


@dataclass
class RetrievedChunk:
    chunk: ParagraphChunk
    dense_score: float = 0.0
    bm25_score: float = 0.0
    rrf_score: float = 0.0


class HybridStore:
    """Persistent hybrid retrieval engine backed by Qdrant, BM25, and SQLite."""

    def __init__(
        self,
        qdrant_path: Path,
        db: DatabaseManager,
        collection_name: str,
        embedder: EmbeddingService,
        qdrant_url: str = "",
    ) -> None:
        self.qdrant_path = qdrant_path
        self.qdrant_url = qdrant_url.strip()
        self.db = db
        self.collection_name = collection_name
        self.embedder = embedder
        self._lock = threading.RLock()

        if self.qdrant_url:
            self._client = QdrantClient(url=self.qdrant_url)
            self.qdrant_mode = f"qdrant-server:{self.qdrant_url}"
        else:
            self._client = QdrantClient(path=str(self.qdrant_path))
            self.qdrant_mode = "local-disk"

        self._documents: dict[str, DocumentInfo] = {}
        self._chunks: list[ParagraphChunk] = []
        self._chunk_by_id: dict[str, ParagraphChunk] = {}
        self._bm25: BM25Okapi | None = None
        self._tokenized_corpus: list[list[str]] = []

        self._load_state()
        self._ensure_collection()

    def _ensure_collection(self) -> None:
        collections = {c.name for c in self._client.get_collections().collections}
        if self.collection_name not in collections:
            self._client.create_collection(
                collection_name=self.collection_name,
                vectors_config=qdrant_models.VectorParams(
                    size=self.embedder.dimension,
                    distance=qdrant_models.Distance.COSINE,
                ),
            )

    def _load_state(self) -> None:
        docs = self.db.list_documents()
        self._documents = {d.doc_id: d for d in docs}
        self._chunks = self.db.load_all_chunks()
        self._chunk_by_id = {c.chunk_id: c for c in self._chunks}
        self._rebuild_bm25()

    def _rebuild_bm25(self) -> None:
        if not self._chunks:
            self._bm25 = None
            self._tokenized_corpus = []
            return
        self._tokenized_corpus = [tokenize_for_bm25(c.text) for c in self._chunks]
        self._bm25 = BM25Okapi(self._tokenized_corpus)

    def list_documents(self, workspace_id: str | None = None) -> list[DocumentInfo]:
        with self._lock:
            docs = list(self._documents.values())
            if workspace_id:
                docs = [d for d in docs if d.workspace_id == workspace_id]
            return sorted(docs, key=lambda d: d.uploaded_at, reverse=True)

    def get_document(self, doc_id: str) -> DocumentInfo | None:
        with self._lock:
            return self._documents.get(doc_id)

    def chunk_count(self) -> int:
        with self._lock:
            return len(self._chunks)

    def get_document_chunks(self, doc_id: str) -> list[ParagraphChunk]:
        with self._lock:
            return [c for c in self._chunks if c.doc_id == doc_id]

    def resolve_target_doc_ids(
        self,
        workspace_id: str | None = None,
        doc_ids: list[str] | None = None,
        only_active: bool = True,
    ) -> list[str] | None:
        with self._lock:
            if doc_ids:
                return [did for did in doc_ids if did in self._documents]
            if workspace_id:
                return [
                    d.doc_id
                    for d in self._documents.values()
                    if d.workspace_id == workspace_id and (not only_active or d.is_active)
                ]
            if only_active:
                active = [d.doc_id for d in self._documents.values() if d.is_active]
                return active if active else None
            return None

    def update_document_state(
        self,
        doc_id: str,
        is_active: bool | None = None,
        workspace_id: str | None = None,
    ) -> DocumentInfo | None:
        with self._lock:
            updated = self.db.update_document_state(
                doc_id=doc_id, is_active=is_active, workspace_id=workspace_id
            )
            if updated is None:
                return None
            self._documents[doc_id] = updated
            if workspace_id is not None:
                for c in self._chunks:
                    if c.doc_id == doc_id:
                        c.workspace_id = workspace_id
            return updated

    def ingest_document(self, doc_info: DocumentInfo, chunks: list[ParagraphChunk]) -> None:
        with self._lock:
            if doc_info.doc_id in self._documents:
                self.delete_document(doc_info.doc_id)

            for c in chunks:
                c.workspace_id = doc_info.workspace_id

            if chunks:
                vectors = self.embedder.embed_texts([c.text for c in chunks])
                self._ensure_collection()
                points = [
                    qdrant_models.PointStruct(
                        id=str(uuid.uuid5(uuid.NAMESPACE_URL, chunk.chunk_id)),
                        vector=vec,
                        payload=chunk.model_dump(),
                    )
                    for chunk, vec in zip(chunks, vectors, strict=True)
                ]
                self._client.upsert(collection_name=self.collection_name, points=points)
                self._chunks.extend(chunks)
                for c in chunks:
                    self._chunk_by_id[c.chunk_id] = c

            self._documents[doc_info.doc_id] = doc_info
            self.db.save_document(doc_info, chunks)
            self._rebuild_bm25()

    def delete_document(self, doc_id: str) -> bool:
        with self._lock:
            if doc_id not in self._documents:
                return False
            self._client.delete(
                collection_name=self.collection_name,
                points_selector=qdrant_models.FilterSelector(
                    filter=qdrant_models.Filter(
                        must=[
                            qdrant_models.FieldCondition(
                                key="doc_id",
                                match=qdrant_models.MatchValue(value=doc_id),
                            )
                        ]
                    )
                ),
            )
            self._chunks = [c for c in self._chunks if c.doc_id != doc_id]
            self._chunk_by_id = {c.chunk_id: c for c in self._chunks}
            del self._documents[doc_id]
            self.db.delete_document(doc_id)
            self._rebuild_bm25()
            return True

    def hybrid_search(
        self,
        query: str,
        doc_ids: list[str] | None = None,
        workspace_id: str | None = None,
        top_k_dense: int = 12,
        top_k_bm25: int = 12,
        top_k_fused: int = 8,
        rrf_k: int = 60,
    ) -> list[RetrievedChunk]:
        """Run dense Qdrant search + BM25 search and combine via Reciprocal Rank Fusion."""
        with self._lock:
            if not self._chunks:
                return []

            target_ids = self.resolve_target_doc_ids(
                workspace_id=workspace_id,
                doc_ids=doc_ids,
                only_active=True,
            )
            if target_ids is not None and len(target_ids) == 0:
                return []

            allowed_docs = set(target_ids) if target_ids else None
            qdrant_filter = None
            if allowed_docs:
                qdrant_filter = qdrant_models.Filter(
                    must=[
                        qdrant_models.FieldCondition(
                            key="doc_id",
                            match=qdrant_models.MatchAny(any=list(allowed_docs)),
                        )
                    ]
                )

            query_vec = self.embedder.embed_query(query)
            dense_response = self._client.query_points(
                collection_name=self.collection_name,
                query=query_vec,
                query_filter=qdrant_filter,
                limit=top_k_dense,
                with_payload=True,
            )

            dense_ranks: dict[str, tuple[int, float]] = {}
            for rank, pt in enumerate(dense_response.points, start=1):
                payload = pt.payload or {}
                cid = payload.get("chunk_id")
                if cid and cid in self._chunk_by_id:
                    dense_ranks[cid] = (rank, float(pt.score))

            bm25_ranks: dict[str, tuple[int, float]] = {}
            if self._bm25 is not None:
                q_tokens = tokenize_for_bm25(query)
                if q_tokens:
                    raw_scores = self._bm25.get_scores(q_tokens)
                    scored_indices: list[tuple[int, float]] = []
                    for idx, score in enumerate(raw_scores):
                        if score <= 0.0:
                            continue
                        chunk = self._chunks[idx]
                        if allowed_docs is not None and chunk.doc_id not in allowed_docs:
                            continue
                        scored_indices.append((idx, float(score)))
                    scored_indices.sort(key=lambda item: item[1], reverse=True)
                    for rank, (idx, score) in enumerate(scored_indices[:top_k_bm25], start=1):
                        cid = self._chunks[idx].chunk_id
                        bm25_ranks[cid] = (rank, score)

            candidate_ids = set(dense_ranks) | set(bm25_ranks)
            fused: list[RetrievedChunk] = []
            for cid in candidate_ids:
                chunk = self._chunk_by_id[cid]
                d_rank, d_score = dense_ranks.get(cid, (0, 0.0))
                b_rank, b_score = bm25_ranks.get(cid, (0, 0.0))
                rrf = 0.0
                if d_rank > 0:
                    rrf += 1.0 / (rrf_k + d_rank)
                if b_rank > 0:
                    rrf += 1.0 / (rrf_k + b_rank)
                fused.append(
                    RetrievedChunk(
                        chunk=chunk,
                        dense_score=round(d_score, 4),
                        bm25_score=round(b_score, 4),
                        rrf_score=round(rrf, 6),
                    )
                )

            fused.sort(
                key=lambda item: (item.rrf_score, item.dense_score, item.bm25_score),
                reverse=True,
            )
            return fused[:top_k_fused]

    def close(self) -> None:
        self._client.close()
