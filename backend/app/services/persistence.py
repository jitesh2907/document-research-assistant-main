from __future__ import annotations

import json
import sqlite3
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path

from app.models import (
    ChatMessageRecord,
    ConversationDetail,
    ConversationInfo,
    DocumentInfo,
    ParagraphChunk,
    QueryResponse,
    WorkspaceInfo,
)


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class DatabaseManager:
    """Thread-safe SQLite store for workspaces, documents, chunks, and persistent chat history."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._init_schema()

    def _init_schema(self) -> None:
        with self._lock:
            self._conn.execute("PRAGMA journal_mode=WAL;")
            self._conn.execute("PRAGMA foreign_keys=ON;")
            self._conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS workspaces (
                    workspace_id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    description TEXT NOT NULL DEFAULT '',
                    color TEXT NOT NULL DEFAULT 'indigo',
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS documents (
                    doc_id TEXT PRIMARY KEY,
                    workspace_id TEXT NOT NULL DEFAULT 'default',
                    filename TEXT NOT NULL,
                    title TEXT NOT NULL,
                    source_type TEXT NOT NULL DEFAULT 'pdf',
                    source_url TEXT,
                    page_count INTEGER NOT NULL,
                    chunk_count INTEGER NOT NULL,
                    file_size_bytes INTEGER NOT NULL,
                    is_sample INTEGER NOT NULL DEFAULT 0,
                    is_active INTEGER NOT NULL DEFAULT 1,
                    ocr_pages INTEGER NOT NULL DEFAULT 0,
                    table_count INTEGER NOT NULL DEFAULT 0,
                    uploaded_at TEXT NOT NULL,
                    FOREIGN KEY (workspace_id) REFERENCES workspaces(workspace_id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS chunks (
                    chunk_id TEXT PRIMARY KEY,
                    doc_id TEXT NOT NULL,
                    workspace_id TEXT NOT NULL DEFAULT 'default',
                    page_number INTEGER NOT NULL,
                    paragraph_index INTEGER NOT NULL,
                    payload_json TEXT NOT NULL,
                    FOREIGN KEY (doc_id) REFERENCES documents(doc_id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS conversations (
                    conversation_id TEXT PRIMARY KEY,
                    workspace_id TEXT NOT NULL DEFAULT 'default',
                    title TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    FOREIGN KEY (workspace_id) REFERENCES workspaces(workspace_id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS messages (
                    message_id TEXT PRIMARY KEY,
                    conversation_id TEXT NOT NULL,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    workflow_mode TEXT NOT NULL DEFAULT 'qa',
                    query_response_json TEXT,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (conversation_id) REFERENCES conversations(conversation_id) ON DELETE CASCADE
                );
                """
            )
            # Ensure default workspace exists.
            cur = self._conn.execute(
                "SELECT workspace_id FROM workspaces WHERE workspace_id = 'default'"
            )
            if cur.fetchone() is None:
                self._conn.execute(
                    "INSERT INTO workspaces (workspace_id, name, description, color, created_at) VALUES (?, ?, ?, ?, ?)",
                    (
                        "default",
                        "Research & Contracts",
                        "Default workspace for sample papers, financial reports, and legal SLAs",
                        "indigo",
                        _now_iso(),
                    ),
                )
            self._conn.commit()

    # --- Workspaces ---
    def list_workspaces(self) -> list[WorkspaceInfo]:
        with self._lock:
            rows = self._conn.execute(
                """
                SELECT w.*,
                       (SELECT COUNT(*) FROM documents d WHERE d.workspace_id = w.workspace_id) AS doc_cnt,
                       (SELECT COUNT(*) FROM conversations c WHERE c.workspace_id = w.workspace_id) AS conv_cnt
                FROM workspaces w
                ORDER BY CASE WHEN w.workspace_id = 'default' THEN 0 ELSE 1 END, w.created_at ASC
                """
            ).fetchall()
            return [
                WorkspaceInfo(
                    workspace_id=r["workspace_id"],
                    name=r["name"],
                    description=r["description"],
                    color=r["color"],
                    document_count=r["doc_cnt"],
                    conversation_count=r["conv_cnt"],
                    created_at=r["created_at"],
                )
                for r in rows
            ]

    def get_workspace(self, workspace_id: str) -> WorkspaceInfo | None:
        for ws in self.list_workspaces():
            if ws.workspace_id == workspace_id:
                return ws
        return None

    def create_workspace(self, name: str, description: str = "", color: str = "indigo") -> WorkspaceInfo:
        with self._lock:
            ws_id = f"ws_{uuid.uuid4().hex[:10]}"
            now = _now_iso()
            self._conn.execute(
                "INSERT INTO workspaces (workspace_id, name, description, color, created_at) VALUES (?, ?, ?, ?, ?)",
                (ws_id, name.strip(), description.strip(), color, now),
            )
            self._conn.commit()
            return WorkspaceInfo(
                workspace_id=ws_id,
                name=name.strip(),
                description=description.strip(),
                color=color,
                created_at=now,
            )

    def update_workspace(
        self,
        workspace_id: str,
        name: str | None = None,
        description: str | None = None,
        color: str | None = None,
    ) -> WorkspaceInfo | None:
        with self._lock:
            existing = self.get_workspace(workspace_id)
            if existing is None:
                return None
            new_name = name.strip() if name is not None else existing.name
            new_desc = description.strip() if description is not None else existing.description
            new_color = color if color is not None else existing.color
            self._conn.execute(
                "UPDATE workspaces SET name = ?, description = ?, color = ? WHERE workspace_id = ?",
                (new_name, new_desc, new_color, workspace_id),
            )
            self._conn.commit()
            return self.get_workspace(workspace_id)

    def delete_workspace(self, workspace_id: str) -> list[str]:
        """Delete workspace (not 'default') and return doc_ids removed so Qdrant/files can clean up."""
        if workspace_id == "default":
            raise ValueError("Cannot delete the default workspace.")
        with self._lock:
            rows = self._conn.execute(
                "SELECT doc_id FROM documents WHERE workspace_id = ?", (workspace_id,)
            ).fetchall()
            doc_ids = [r["doc_id"] for r in rows]
            self._conn.execute("DELETE FROM workspaces WHERE workspace_id = ?", (workspace_id,))
            self._conn.commit()
            return doc_ids

    # --- Documents & Chunks ---
    def save_document(self, doc: DocumentInfo, chunks: list[ParagraphChunk]) -> None:
        with self._lock:
            # Ensure target workspace exists.
            if self.get_workspace(doc.workspace_id) is None:
                self._conn.execute(
                    "INSERT OR IGNORE INTO workspaces (workspace_id, name, description, color, created_at) VALUES (?, ?, ?, ?, ?)",
                    (doc.workspace_id, doc.workspace_id, "", "indigo", _now_iso()),
                )
            self._conn.execute("DELETE FROM documents WHERE doc_id = ?", (doc.doc_id,))
            self._conn.execute(
                """
                INSERT INTO documents (
                    doc_id, workspace_id, filename, title, source_type, source_url,
                    page_count, chunk_count, file_size_bytes, is_sample, is_active,
                    ocr_pages, table_count, uploaded_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    doc.doc_id,
                    doc.workspace_id,
                    doc.filename,
                    doc.title,
                    doc.source_type,
                    doc.source_url,
                    doc.page_count,
                    doc.chunk_count,
                    doc.file_size_bytes,
                    1 if doc.is_sample else 0,
                    1 if doc.is_active else 0,
                    doc.ocr_pages,
                    doc.table_count,
                    doc.uploaded_at,
                ),
            )
            self._conn.executemany(
                """
                INSERT INTO chunks (chunk_id, doc_id, workspace_id, page_number, paragraph_index, payload_json)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        c.chunk_id,
                        c.doc_id,
                        doc.workspace_id,
                        c.page_number,
                        c.paragraph_index,
                        c.model_dump_json(),
                    )
                    for c in chunks
                ],
            )
            self._conn.commit()

    def _row_to_doc(self, r: sqlite3.Row) -> DocumentInfo:
        return DocumentInfo(
            doc_id=r["doc_id"],
            workspace_id=r["workspace_id"],
            filename=r["filename"],
            title=r["title"],
            source_type=r["source_type"],
            source_url=r["source_url"],
            page_count=r["page_count"],
            chunk_count=r["chunk_count"],
            file_size_bytes=r["file_size_bytes"],
            is_sample=bool(r["is_sample"]),
            is_active=bool(r["is_active"]),
            ocr_pages=r["ocr_pages"],
            table_count=r["table_count"],
            uploaded_at=r["uploaded_at"],
        )

    def list_documents(self, workspace_id: str | None = None) -> list[DocumentInfo]:
        with self._lock:
            if workspace_id:
                rows = self._conn.execute(
                    "SELECT * FROM documents WHERE workspace_id = ? ORDER BY uploaded_at DESC",
                    (workspace_id,),
                ).fetchall()
            else:
                rows = self._conn.execute(
                    "SELECT * FROM documents ORDER BY uploaded_at DESC"
                ).fetchall()
            return [self._row_to_doc(r) for r in rows]

    def get_document(self, doc_id: str) -> DocumentInfo | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT * FROM documents WHERE doc_id = ?", (doc_id,)
            ).fetchone()
            return self._row_to_doc(row) if row else None

    def update_document_state(
        self,
        doc_id: str,
        is_active: bool | None = None,
        workspace_id: str | None = None,
    ) -> DocumentInfo | None:
        with self._lock:
            doc = self.get_document(doc_id)
            if doc is None:
                return None
            new_active = doc.is_active if is_active is None else is_active
            new_ws = doc.workspace_id if workspace_id is None else workspace_id
            self._conn.execute(
                "UPDATE documents SET is_active = ?, workspace_id = ? WHERE doc_id = ?",
                (1 if new_active else 0, new_ws, doc_id),
            )
            self._conn.execute(
                "UPDATE chunks SET workspace_id = ? WHERE doc_id = ?",
                (new_ws, doc_id),
            )
            self._conn.commit()
            return self.get_document(doc_id)

    def delete_document(self, doc_id: str) -> bool:
        with self._lock:
            cur = self._conn.execute("DELETE FROM documents WHERE doc_id = ?", (doc_id,))
            self._conn.commit()
            return cur.rowcount > 0

    def load_all_chunks(self) -> list[ParagraphChunk]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT payload_json FROM chunks ORDER BY doc_id, page_number, paragraph_index"
            ).fetchall()
            return [ParagraphChunk.model_validate_json(r["payload_json"]) for r in rows]

    def get_document_chunks(self, doc_id: str) -> list[ParagraphChunk]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT payload_json FROM chunks WHERE doc_id = ? ORDER BY page_number, paragraph_index",
                (doc_id,),
            ).fetchall()
            return [ParagraphChunk.model_validate_json(r["payload_json"]) for r in rows]

    # --- Conversations & Messages ---
    def create_conversation(self, workspace_id: str = "default", title: str = "New Research Thread") -> ConversationInfo:
        with self._lock:
            conv_id = f"conv_{uuid.uuid4().hex[:12]}"
            now = _now_iso()
            self._conn.execute(
                "INSERT INTO conversations (conversation_id, workspace_id, title, created_at, updated_at) VALUES (?, ?, ?, ?, ?)",
                (conv_id, workspace_id, title[:120], now, now),
            )
            self._conn.commit()
            return ConversationInfo(
                conversation_id=conv_id,
                workspace_id=workspace_id,
                title=title[:120],
                message_count=0,
                created_at=now,
                updated_at=now,
            )

    def list_conversations(self, workspace_id: str | None = None) -> list[ConversationInfo]:
        with self._lock:
            query = """
                SELECT c.*, (SELECT COUNT(*) FROM messages m WHERE m.conversation_id = c.conversation_id) AS msg_cnt
                FROM conversations c
            """
            params: tuple = ()
            if workspace_id:
                query += " WHERE c.workspace_id = ?"
                params = (workspace_id,)
            query += " ORDER BY c.updated_at DESC"
            rows = self._conn.execute(query, params).fetchall()
            return [
                ConversationInfo(
                    conversation_id=r["conversation_id"],
                    workspace_id=r["workspace_id"],
                    title=r["title"],
                    message_count=r["msg_cnt"],
                    created_at=r["created_at"],
                    updated_at=r["updated_at"],
                )
                for r in rows
            ]

    def get_conversation(self, conversation_id: str) -> ConversationDetail | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT * FROM conversations WHERE conversation_id = ?", (conversation_id,)
            ).fetchone()
            if row is None:
                return None
            msg_rows = self._conn.execute(
                "SELECT * FROM messages WHERE conversation_id = ? ORDER BY created_at ASC",
                (conversation_id,),
            ).fetchall()
            messages = [
                ChatMessageRecord(
                    message_id=m["message_id"],
                    conversation_id=m["conversation_id"],
                    role=m["role"],
                    content=m["content"],
                    workflow_mode=m["workflow_mode"],
                    query_response=(
                        QueryResponse.model_validate_json(m["query_response_json"])
                        if m["query_response_json"]
                        else None
                    ),
                    created_at=m["created_at"],
                )
                for m in msg_rows
            ]
            return ConversationDetail(
                conversation_id=row["conversation_id"],
                workspace_id=row["workspace_id"],
                title=row["title"],
                message_count=len(messages),
                created_at=row["created_at"],
                updated_at=row["updated_at"],
                messages=messages,
            )

    def delete_conversation(self, conversation_id: str) -> bool:
        with self._lock:
            cur = self._conn.execute(
                "DELETE FROM conversations WHERE conversation_id = ?", (conversation_id,)
            )
            self._conn.commit()
            return cur.rowcount > 0

    def append_turn(
        self,
        conversation_id: str | None,
        workspace_id: str,
        user_text: str,
        response: QueryResponse,
    ) -> str:
        """Persist a user + assistant Q&A turn in SQLite, creating a thread if needed."""
        with self._lock:
            if not conversation_id or self.get_conversation(conversation_id) is None:
                conv = self.create_conversation(
                    workspace_id=workspace_id,
                    title=user_text.strip()[:72] or "Research Thread",
                )
                conversation_id = conv.conversation_id

            now = _now_iso()
            user_msg_id = f"msg_{uuid.uuid4().hex[:12]}"
            asst_msg_id = f"msg_{uuid.uuid4().hex[:12]}"

            self._conn.execute(
                """
                INSERT INTO messages (message_id, conversation_id, role, content, workflow_mode, query_response_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (user_msg_id, conversation_id, "user", user_text, response.workflow_mode, None, now),
            )
            self._conn.execute(
                """
                INSERT INTO messages (message_id, conversation_id, role, content, workflow_mode, query_response_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    asst_msg_id,
                    conversation_id,
                    "assistant",
                    response.answer,
                    response.workflow_mode,
                    response.model_dump_json(),
                    _now_iso(),
                ),
            )
            self._conn.execute(
                "UPDATE conversations SET updated_at = ? WHERE conversation_id = ?",
                (_now_iso(), conversation_id),
            )
            self._conn.commit()
            return conversation_id

    def count_conversations(self) -> int:
        with self._lock:
            row = self._conn.execute("SELECT COUNT(*) AS c FROM conversations").fetchone()
            return int(row["c"]) if row else 0

    def close(self) -> None:
        with self._lock:
            self._conn.close()
