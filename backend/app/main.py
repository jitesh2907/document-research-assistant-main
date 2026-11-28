from __future__ import annotations

import hashlib
import json
import mimetypes
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response, StreamingResponse

from app.config import Settings, get_settings
from app.models import (
    ConversationDetail,
    ConversationInfo,
    DocumentInfo,
    DocumentToggleRequest,
    ExportReportRequest,
    HealthResponse,
    ParagraphChunk,
    QueryRequest,
    QueryResponse,
    StarterQuestion,
    UrlIngestRequest,
    WorkflowRequest,
    WorkspaceCreate,
    WorkspaceInfo,
    WorkspaceUpdate,
)
from app.services.embeddings import EmbeddingService
from app.services.exporter import export_verified_report
from app.services.hybrid_store import HybridStore
from app.services.llm_client import LLMClient
from app.services.ocr_service import OCRService
from app.services.pdf_ingest import render_page_png
from app.services.persistence import DatabaseManager
from app.services.rag_graph import ResearchRAGGraph
from app.services.sample_workspace import STARTER_QUESTIONS, load_sample_workspace
from app.services.universal_ingest import (
    SUPPORTED_EXTENSIONS,
    ingest_file_by_extension,
    ingest_url_source,
)


class AppState:
    settings: Settings
    db: DatabaseManager
    embedder: EmbeddingService
    ocr: OCRService
    store: HybridStore
    llm: LLMClient
    rag: ResearchRAGGraph


state = AppState()


def create_app(custom_settings: Settings | None = None) -> FastAPI:
    settings = custom_settings or get_settings()

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        state.settings = settings
        state.db = DatabaseManager(settings.db_path)
        state.embedder = EmbeddingService(model_name=settings.embedding_model)
        state.ocr = OCRService()
        state.store = HybridStore(
            qdrant_path=settings.qdrant_path,
            db=state.db,
            collection_name=settings.qdrant_collection,
            embedder=state.embedder,
            qdrant_url=settings.qdrant_url,
        )
        state.llm = LLMClient(settings=settings)
        state.rag = ResearchRAGGraph(
            settings=settings,
            store=state.store,
            llm=state.llm,
        )

        if settings.auto_load_samples and not state.store.list_documents():
            try:
                load_sample_workspace(settings, state.store, state.ocr)
            except Exception as exc:
                import logging

                logging.getLogger(__name__).exception(
                    "Failed to auto-load built-in sample workspace: %s", exc
                )

        try:
            yield
        finally:
            state.store.close()
            state.db.close()

    app = FastAPI(
        title=settings.app_name,
        version="0.3.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins + ["*"],
        allow_origin_regex=r"^https?://.*",
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.get("/api/health", response_model=HealthResponse)
    async def health() -> HealthResponse:
        _, llm_label, _ = await state.llm.resolve_provider()
        return HealthResponse(
            status="ok",
            document_count=len(state.store.list_documents()),
            chunk_count=state.store.chunk_count(),
            workspace_count=len(state.db.list_workspaces()),
            conversation_count=state.db.count_conversations(),
            embedding_backend=state.embedder.backend_name,
            llm_backend=llm_label,
            qdrant_mode=state.store.qdrant_mode,
            ocr_backend=state.ocr.backend_name,
        )

    # --- Workspaces ---
    @app.get("/api/workspaces", response_model=list[WorkspaceInfo])
    async def list_workspaces() -> list[WorkspaceInfo]:
        return state.db.list_workspaces()

    @app.post("/api/workspaces", response_model=WorkspaceInfo)
    async def create_workspace(payload: WorkspaceCreate) -> WorkspaceInfo:
        return state.db.create_workspace(
            name=payload.name,
            description=payload.description,
            color=payload.color,
        )

    @app.patch("/api/workspaces/{workspace_id}", response_model=WorkspaceInfo)
    async def update_workspace(workspace_id: str, payload: WorkspaceUpdate) -> WorkspaceInfo:
        updated = state.db.update_workspace(
            workspace_id=workspace_id,
            name=payload.name,
            description=payload.description,
            color=payload.color,
        )
        if updated is None:
            raise HTTPException(status_code=404, detail="Workspace not found.")
        return updated

    @app.delete("/api/workspaces/{workspace_id}")
    async def delete_workspace(workspace_id: str) -> dict[str, str]:
        if workspace_id == "default":
            raise HTTPException(status_code=400, detail="Cannot delete the default workspace.")
        if state.db.get_workspace(workspace_id) is None:
            raise HTTPException(status_code=404, detail="Workspace not found.")
        doc_ids = state.db.delete_workspace(workspace_id)
        for did in doc_ids:
            state.store.delete_document(did)
            for p in state.settings.upload_dir.glob(f"{did}.*"):
                p.unlink(missing_ok=True)
        return {"status": "deleted", "workspace_id": workspace_id}

    # --- Samples ---
    @app.get("/api/samples/starter-questions", response_model=list[StarterQuestion])
    async def get_starter_questions() -> list[StarterQuestion]:
        return STARTER_QUESTIONS

    @app.post("/api/samples/load", response_model=list[DocumentInfo])
    async def load_samples(workspace_id: str = Query(default="default")) -> list[DocumentInfo]:
        return load_sample_workspace(
            state.settings, state.store, state.ocr, workspace_id=workspace_id
        )

    # --- Documents ---
    @app.get("/api/documents", response_model=list[DocumentInfo])
    async def list_documents(workspace_id: str | None = None) -> list[DocumentInfo]:
        return state.store.list_documents(workspace_id=workspace_id)

    @app.post("/api/documents/upload", response_model=DocumentInfo)
    async def upload_document(
        file: UploadFile = File(...),
        workspace_id: str = Query(default="default"),
    ) -> DocumentInfo:
        filename = Path(file.filename or "document.pdf").name
        ext = Path(filename).suffix.lower()
        if ext not in SUPPORTED_EXTENSIONS:
            supported = ", ".join(sorted(SUPPORTED_EXTENSIONS))
            raise HTTPException(
                status_code=400,
                detail=f"Unsupported file type '{ext}'. Supported: {supported}",
            )

        raw_bytes = await file.read()
        if not raw_bytes:
            raise HTTPException(status_code=400, detail="Uploaded file is empty.")

        doc_id = hashlib.sha256(raw_bytes).hexdigest()[:16]
        stored_path = state.settings.upload_dir / f"{doc_id}{ext}"
        stored_path.write_bytes(raw_bytes)

        try:
            res = ingest_file_by_extension(
                file_path=stored_path,
                doc_id=doc_id,
                filename=filename,
                max_chars=state.settings.chunk_max_chars,
                min_chars=state.settings.chunk_min_chars,
                ocr_service=state.ocr,
            )
        except Exception as exc:
            stored_path.unlink(missing_ok=True)
            raise HTTPException(status_code=400, detail=f"Failed to parse {ext} file: {exc}") from exc

        doc_info = DocumentInfo(
            doc_id=doc_id,
            workspace_id=workspace_id,
            filename=filename,
            title=res.title,
            source_type=res.source_type,
            source_url=res.source_url,
            page_count=res.page_count,
            chunk_count=len(res.chunks),
            file_size_bytes=len(raw_bytes),
            is_active=True,
            ocr_pages=res.ocr_pages,
            table_count=res.table_count,
        )
        state.store.ingest_document(doc_info, res.chunks)
        return doc_info

    @app.post("/api/documents/ingest-url", response_model=DocumentInfo)
    async def ingest_url(payload: UrlIngestRequest) -> DocumentInfo:
        url = payload.url.strip()
        if not (url.startswith("http://") or url.startswith("https://")):
            raise HTTPException(status_code=400, detail="URL must start with http:// or https://")

        doc_id = hashlib.sha256(url.encode("utf-8")).hexdigest()[:16]
        try:
            res = await ingest_url_source(url=url, doc_id=doc_id, custom_title=payload.title)
        except Exception as exc:
            raise HTTPException(status_code=400, detail=f"Failed to ingest URL: {exc}") from exc

        if not res.chunks:
            raise HTTPException(status_code=400, detail="No readable text or transcript found at URL.")

        filename = res.chunks[0].filename
        doc_info = DocumentInfo(
            doc_id=doc_id,
            workspace_id=payload.workspace_id,
            filename=filename,
            title=res.title,
            source_type=res.source_type,
            source_url=url,
            page_count=res.page_count,
            chunk_count=len(res.chunks),
            file_size_bytes=sum(c.char_count for c in res.chunks),
            is_active=True,
            table_count=res.table_count,
        )
        state.store.ingest_document(doc_info, res.chunks)
        return doc_info

    @app.patch("/api/documents/{doc_id}", response_model=DocumentInfo)
    async def toggle_document(doc_id: str, payload: DocumentToggleRequest) -> DocumentInfo:
        updated = state.store.update_document_state(
            doc_id=doc_id,
            is_active=payload.is_active,
            workspace_id=payload.workspace_id,
        )
        if updated is None:
            raise HTTPException(status_code=404, detail="Document not found.")
        return updated

    @app.delete("/api/documents/{doc_id}")
    async def delete_document(doc_id: str) -> dict[str, str]:
        doc = state.store.get_document(doc_id)
        if doc is None:
            raise HTTPException(status_code=404, detail="Document not found.")
        state.store.delete_document(doc_id)
        for p in state.settings.upload_dir.glob(f"{doc_id}.*"):
            p.unlink(missing_ok=True)
        return {"status": "deleted", "doc_id": doc_id}

    @app.get("/api/documents/{doc_id}/chunks", response_model=list[ParagraphChunk])
    async def get_document_chunks(doc_id: str) -> list[ParagraphChunk]:
        if state.store.get_document(doc_id) is None:
            raise HTTPException(status_code=404, detail="Document not found.")
        return state.store.get_document_chunks(doc_id)

    @app.get("/api/documents/{doc_id}/pdf")
    async def get_document_pdf(doc_id: str) -> FileResponse:
        doc = state.store.get_document(doc_id)
        if doc is None:
            raise HTTPException(status_code=404, detail="Document not found.")
        pdf_path = state.settings.upload_dir / f"{doc_id}.pdf"
        if not pdf_path.exists():
            raise HTTPException(status_code=404, detail="PDF binary not found on disk.")
        return FileResponse(
            path=pdf_path,
            media_type="application/pdf",
            filename=doc.filename,
            headers={"Content-Disposition": f'inline; filename="{doc.filename}"'},
        )

    @app.get("/api/documents/{doc_id}/file")
    async def get_document_raw_file(doc_id: str) -> FileResponse:
        doc = state.store.get_document(doc_id)
        if doc is None:
            raise HTTPException(status_code=404, detail="Document not found.")
        matches = list(state.settings.upload_dir.glob(f"{doc_id}.*"))
        if not matches:
            raise HTTPException(status_code=404, detail="Source file not found on disk.")
        file_path = matches[0]
        media_type, _ = mimetypes.guess_type(doc.filename)
        return FileResponse(
            path=file_path,
            media_type=media_type or "application/octet-stream",
            filename=doc.filename,
        )

    @app.get("/api/documents/{doc_id}/pages/{page_number}/image")
    async def get_page_image(doc_id: str, page_number: int, dpi: int = 150) -> Response:
        doc = state.store.get_document(doc_id)
        if doc is None:
            raise HTTPException(status_code=404, detail="Document not found.")
        pdf_path = state.settings.upload_dir / f"{doc_id}.pdf"
        if pdf_path.exists():
            try:
                png_bytes = render_page_png(pdf_path, page_number, dpi=max(72, min(dpi, 300)))
            except ValueError as exc:
                raise HTTPException(status_code=400, detail=str(exc)) from exc
            return Response(content=png_bytes, media_type="image/png")

        if doc.source_type == "image" and page_number == 1:
            matches = list(state.settings.upload_dir.glob(f"{doc_id}.*"))
            if matches:
                media_type, _ = mimetypes.guess_type(matches[0].name)
                return Response(
                    content=matches[0].read_bytes(),
                    media_type=media_type or "image/png",
                )
        raise HTTPException(status_code=404, detail="Rendered page image unavailable for this format.")

    # --- Conversations ---
    @app.get("/api/conversations", response_model=list[ConversationInfo])
    async def list_conversations(workspace_id: str | None = None) -> list[ConversationInfo]:
        return state.db.list_conversations(workspace_id=workspace_id)

    @app.post("/api/conversations", response_model=ConversationInfo)
    async def create_conversation(
        workspace_id: str = Query(default="default"),
        title: str = Query(default="New Research Thread"),
    ) -> ConversationInfo:
        return state.db.create_conversation(workspace_id=workspace_id, title=title)

    @app.get("/api/conversations/{conversation_id}", response_model=ConversationDetail)
    async def get_conversation(conversation_id: str) -> ConversationDetail:
        conv = state.db.get_conversation(conversation_id)
        if conv is None:
            raise HTTPException(status_code=404, detail="Conversation not found.")
        return conv

    @app.delete("/api/conversations/{conversation_id}")
    async def delete_conversation(conversation_id: str) -> dict[str, str]:
        if not state.db.delete_conversation(conversation_id):
            raise HTTPException(status_code=404, detail="Conversation not found.")
        return {"status": "deleted", "conversation_id": conversation_id}

    # --- Query, Workflows & Streaming ---
    def _validate_active_docs(workspace_id: str, doc_ids: list[str] | None) -> None:
        targets = state.store.resolve_target_doc_ids(
            workspace_id=workspace_id, doc_ids=doc_ids, only_active=True
        )
        if not targets:
            raise HTTPException(
                status_code=400,
                detail="No active documents in this workspace. Upload or toggle on at least one document.",
            )

    @app.post("/api/query", response_model=QueryResponse)
    async def query_documents(request: QueryRequest) -> QueryResponse:
        ws_id = request.workspace_id or "default"
        _validate_active_docs(ws_id, request.doc_ids)
        result = await state.rag.run(
            question=request.question,
            workspace_id=ws_id,
            conversation_id=request.conversation_id,
            doc_ids=request.doc_ids,
            top_k=request.top_k,
            workflow_mode=request.workflow_mode,
            inference_mode=request.inference_mode,
            provider_override=request.llm_provider,
            api_key=request.api_key,
            ollama_base_url=request.ollama_base_url,
            model_override=request.model,
        )
        conv_id = state.db.append_turn(
            conversation_id=request.conversation_id,
            workspace_id=ws_id,
            user_text=request.question,
            response=result,
        )
        return result.model_copy(update={"conversation_id": conv_id})

    @app.post("/api/query/stream")
    async def stream_query_documents(request: QueryRequest) -> StreamingResponse:
        ws_id = request.workspace_id or "default"
        _validate_active_docs(ws_id, request.doc_ids)

        async def event_generator():
            async for evt in state.rag.stream_run(
                question=request.question,
                workspace_id=ws_id,
                conversation_id=request.conversation_id,
                doc_ids=request.doc_ids,
                top_k=request.top_k,
                workflow_mode=request.workflow_mode,
                inference_mode=request.inference_mode,
                provider_override=request.llm_provider,
                api_key=request.api_key,
                ollama_base_url=request.ollama_base_url,
                model_override=request.model,
            ):
                if evt["event"] == "done":
                    resp_obj = QueryResponse(**evt["data"])
                    conv_id = state.db.append_turn(
                        conversation_id=request.conversation_id,
                        workspace_id=ws_id,
                        user_text=request.question,
                        response=resp_obj,
                    )
                    resp_obj = resp_obj.model_copy(update={"conversation_id": conv_id})
                    payload = resp_obj.model_dump()
                else:
                    payload = evt["data"]
                yield f"event: {evt['event']}\ndata: {json.dumps(payload)}\n\n"

        return StreamingResponse(
            event_generator(),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
                "X-Accel-Buffering": "no",
            },
        )

    @app.post("/api/workflows/executive-summary", response_model=QueryResponse)
    async def run_executive_summary(payload: WorkflowRequest) -> QueryResponse:
        _validate_active_docs(payload.workspace_id, payload.doc_ids)
        prompt = (
            f"Generate an Executive Summary Brief focused on: {payload.focus_topic}"
            if payload.focus_topic
            else "Generate an Executive Summary Brief across all active documents"
        )
        result = await state.rag.run(
            question=prompt,
            workspace_id=payload.workspace_id,
            conversation_id=payload.conversation_id,
            doc_ids=payload.doc_ids,
            top_k=10,
            workflow_mode="executive_summary",
            inference_mode=payload.inference_mode,
            provider_override=payload.llm_provider,
            api_key=payload.api_key,
            ollama_base_url=payload.ollama_base_url,
            model_override=payload.model,
        )
        conv_id = state.db.append_turn(
            conversation_id=payload.conversation_id,
            workspace_id=payload.workspace_id,
            user_text=prompt,
            response=result,
        )
        return result.model_copy(update={"conversation_id": conv_id})

    @app.post("/api/workflows/contradiction-finder", response_model=QueryResponse)
    async def run_contradiction_finder(payload: WorkflowRequest) -> QueryResponse:
        _validate_active_docs(payload.workspace_id, payload.doc_ids)
        prompt = (
            f"Find contradictions, conflicting numbers, dates, or coverage gaps regarding: {payload.focus_topic}"
            if payload.focus_topic
            else "Find contradictions, conflicting metrics, dates, or coverage gaps across active documents"
        )
        result = await state.rag.run(
            question=prompt,
            workspace_id=payload.workspace_id,
            conversation_id=payload.conversation_id,
            doc_ids=payload.doc_ids,
            top_k=10,
            workflow_mode="contradiction_finder",
            inference_mode=payload.inference_mode,
            provider_override=payload.llm_provider,
            api_key=payload.api_key,
            ollama_base_url=payload.ollama_base_url,
            model_override=payload.model,
        )
        conv_id = state.db.append_turn(
            conversation_id=payload.conversation_id,
            workspace_id=payload.workspace_id,
            user_text=prompt,
            response=result,
        )
        return result.model_copy(update={"conversation_id": conv_id})

    # --- Export Verified Report ---
    @app.post("/api/export/report")
    async def export_report(payload: ExportReportRequest) -> Response:
        responses = list(payload.responses)
        ws_name = "Research Workspace"

        if payload.conversation_id:
            conv = state.db.get_conversation(payload.conversation_id)
            if conv is None:
                raise HTTPException(status_code=404, detail="Conversation not found.")
            ws = state.db.get_workspace(conv.workspace_id)
            if ws:
                ws_name = ws.name
            responses = [
                m.query_response
                for m in conv.messages
                if m.role == "assistant" and m.query_response is not None
            ]
        elif payload.workspace_id:
            ws = state.db.get_workspace(payload.workspace_id)
            if ws:
                ws_name = ws.name

        if not responses:
            raise HTTPException(
                status_code=400,
                detail="No verified Q&A responses available to export.",
            )

        report_title = payload.title or "CitationRAG Verified Research Report"
        file_bytes, media_type, ext = export_verified_report(
            fmt=payload.format,
            title=report_title,
            responses=responses,
            workspace_name=ws_name,
        )
        safe_name = "citationrag_verified_report"
        return Response(
            content=file_bytes,
            media_type=media_type,
            headers={
                "Content-Disposition": f'attachment; filename="{safe_name}.{ext}"'
            },
        )

    return app


app = create_app()
