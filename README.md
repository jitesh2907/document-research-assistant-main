# 📑 Local Multi-Document Research Assistant with Citation Verification

<div align="center">

[![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-009688.svg?style=for-the-badge&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com)
[![Next.js](https://img.shields.io/badge/Next.js-15.1-black.svg?style=for-the-badge&logo=next.js&logoColor=white)](https://nextjs.org/)
[![React](https://img.shields.io/badge/React-19.0-61DAFB.svg?style=for-the-badge&logo=react&logoColor=black)](https://react.dev/)
[![LangGraph](https://img.shields.io/badge/LangGraph-Stateful_RAG-FF4B4B.svg?style=for-the-badge&logo=langchain&logoColor=white)](https://www.langchain.com/langgraph)
[![Qdrant](https://img.shields.io/badge/Qdrant-Vector_Search-DC2626.svg?style=for-the-badge&logo=qdrant&logoColor=white)](https://qdrant.tech/)
[![Live Demo](https://img.shields.io/badge/Live_Demo-Vercel-success?style=for-the-badge&logo=vercel&logoColor=white)](https://document-research-assistant-main-mauve.vercel.app/)
[![Vercel Deployment](https://img.shields.io/badge/Vercel-Deployed-black.svg?style=for-the-badge&logo=vercel&logoColor=white)](https://vercel.com/agentic-pro/document-research-assistant-main)
[![Docker](https://img.shields.io/badge/Docker-Ready-2496ED.svg?style=for-the-badge&logo=docker&logoColor=white)](https://www.docker.com/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg?style=for-the-badge)](https://opensource.org/licenses/MIT)

<p align="center">
  <strong>An enterprise-grade, privacy-first Retrieval-Augmented Generation (RAG) system with self-reflection citation verification, exact bounding-box document highlighting, and dual-mode (Local / BYOK Cloud) inference.</strong>
  <br />
  🌐 <strong>Live App:</strong> <a href="https://document-research-assistant-main-mauve.vercel.app/">document-research-assistant-main-mauve.vercel.app</a> • ⚡ <strong>Vercel Console:</strong> <a href="https://vercel.com/agentic-pro/document-research-assistant-main">agentic-pro/document-research-assistant-main</a>
</p>

[🗺️ Delivery Roadmap](#️-product-delivery-roadmap) •
[✨ Key Features](#-key-features) •
[🏛️ System Architecture](#️-system-architecture) •
[🚦 Visual Trust & Citation UX](#-visual-trust--citation-ux) •
[🚀 Quick Start](#-quick-start) •
[🛠️ Workflows & Tools](#️-workflows--tools) •
[📡 API Reference](#-api-reference) •
[⚙️ Configuration](#️-configuration)

</div>

---

## 🗺️ Product Delivery Roadmap

| Phase | Core Capabilities | Objective & Value Proposition |
| :--- | :--- | :--- |
| **Phase 1: Core MVP** | **Hybrid Search + LangGraph Verifier + Split PDF Viewer** | **Proves the core value proposition.** Fuses dense semantic vector embeddings (`FastEmbed BAAI/bge-small-en-v1.5`) with exact lexical matching (`rank-bm25`) via Reciprocal Rank Fusion (RRF). Executes a stateful LangGraph self-reflection pipeline to grade retrieved chunks and eliminate hallucinations before outputting to a synchronized side-by-side reading canvas. |
| **Phase 2: Trust UX** | **Bounding-Box PDF Highlights + Green/Amber/Red Badges** | **Makes the app visually impressive and immediately intuitive.** Extracts exact physical coordinates `(x0, y0, x1, y1)` for every paragraph, table, and quote. Overlays glowing translucent bounding boxes on the PDF canvas with floating confidence badges: **🟢 Green (Directly Verified)**, **🟡 Amber (Inferred Cross-Section)**, and **🔴 Red (Unsupported & Stripped)**. |
| **Phase 3: Universal Access** | **BYOK Cloud API Toggle + .docx/.pptx/OCR Support + Workspaces** | **Makes it useful for non-developers and messy real-world files.** Eliminates GPU hardware requirements with a 1-click toggle between 100% Private Local mode (Ollama) and Bring-Your-Own-Key Cloud mode (Groq, OpenAI, Gemini). Automatically runs RapidOCR on scanned PDFs/images and extracts `.docx`, `.pptx`, and `.xlsx` files into structured Markdown. Provides smart SQLite workspace folders to organize files. |
| **Phase 4: Distribution** | **Docker Compose + Pre-loaded Demo Docs + Export to PDF/Markdown** | **Turns it into a shareable, portfolio-ready product.** Launches the entire stack (FastAPI backend + Qdrant vector engine + Next.js frontend) in a single `docker compose up --build`. Pre-loads 3 built-in domain demo documents (Research Paper, Financial Report with ruled tables, and Enterprise SLA Contract) with 5-second starter queries. Exports verified findings and footnotes into clean `.pdf`, `.docx`, or `.md` reports. |

---

## 🌟 Why This Exists

Traditional RAG systems suffer from two fatal flaws:
1. **Robotic, unverifiable text citations**: Users are given a generic footnote like `[doc1_p4]` with no way to quickly locate the exact sentence on the physical page.
2. **Hallucination under pressure**: LLMs silently extrapolate or hallucinate numbers, dates, and contractual clauses when retrieving dense, technical documents.

**The Local Multi-Document Research Assistant solves this completely** through:
- **Exact Bounding-Box Overlays**: Every cited paragraph, clause, or table cell highlights with a translucent colored bounding box on the rendered document page when hovering or clicking footnotes.
- **Traffic-Light Claim Grading**: Every sentence in the generated output is graded by an independent self-reflection verification engine (`Green` = verified; `Amber` = inferred cross-section; `Red` = unsupported & stripped).
- **Hybrid Dense + BM25 Fusion**: Reciprocal Rank Fusion (RRF) combines semantic embeddings (`FastEmbed BAAI/bge-small-en-v1.5`) with exact lexical matching (`rank-bm25`).
- **Table & OCR Awareness**: Native markdown table parsing with PyMuPDF table finders + RapidOCR fallback for scanned PDFs and raw images.
- **Dual-Mode Inference**: Toggle seamlessly between **100% Private Local Mode** (Ollama on your machine) and **BYOK Cloud Mode** (Groq, OpenAI, Gemini).

---

## 🏛️ System Architecture

```mermaid
flowchart TD
    subgraph Ingestion ["1. Multi-Format Ingestion Pipeline"]
        A[File Upload / URL / Video] --> B{Format Detector}
        B -->|PDF| C[PyMuPDF Structure & Table Detection]
        B -->|Scan / Image| D[RapidOCR ONNX Engine]
        B -->|DOCX / PPTX| E[Universal Document Extractors]
        B -->|XLSX / CSV| F[Structured Table to Markdown]
        B -->|Web / YouTube| G[HTML Scraper / Subtitle Parser]
        C & D & E & F & G --> H[Semantic Chunking + Bounding Box Coordinates]
        H --> I[FastEmbed Dense Vector Generation]
        H --> J[BM25 Lexical Token Indexing]
        I & J --> K[(Qdrant Vector DB & SQLite Store)]
    end

    subgraph RAG_Engine ["2. LangGraph Self-Reflection Verification"]
        L[User Query] --> M[Query Decomposition & Rewrite]
        M --> N[Hybrid Search: Dense + BM25 via RRF]
        N --> O{Document Grader}
        O -->|Relevant| P[Context Assembly]
        O -->|Low Quality| M
        P --> Q[Answer Synthesis with Exact Footnotes]
        Q --> R[Claim-by-Claim Citation Verification]
        R --> S{Verification Classifier}
        S -->|Supported| T[Green Traffic Badge]
        S -->|Synthesized| U[Amber Traffic Badge]
        S -->|Unsupported| V[Stripped / Red Alert Notice]
    end

    subgraph Interactive_UI ["3. Synchronized React 19 Frontend"]
        T & U & V --> W[Token-by-Token SSE Live Streaming]
        W --> X[Split-Pane Document Workspace]
        X --> Y[Footnote Click / Hover Event]
        Y --> Z[Side-by-Side PDF Canvas Jumps to Page & Renders Bounding Box]
    end
```

---

## ✨ Key Features

### 1. 🛡️ Visual Trust & Citation UX (The "Killer Feature")
- **Bounding-Box Page Jumps**: Clicking any citation badge jumps the embedded PDF viewer directly to the source page and animates a translucent highlight box around the exact coordinates `(x0, y0, x1, y1)`.
- **Confidence & Hallucination Traffic Lights**:
  - <kbd>🟢 Directly Verified</kbd>: Strict textual match with source chunks.
  - <kbd>🟡 Inferred Synthesis</kbd>: Multi-hop inference synthesized across multiple sections or files.
  - <kbd>🔴 Unsupported / Stripped</kbd>: Hallucinations are actively detected, stripped from the response, and logged in the verification inspector.
- **Cross-Document Comparison View**: When querying multiple files, citations are aggregated by document so contradictions between contracts, reports, and notes can be spotted instantly.

### 2. ⚡ Zero-Setup Accessibility
- **Dual-Mode Inference**:
  - **Local Mode (100% Private)**: Runs via Ollama (`llama3.1`, `mistral`, `phi3`) or offline grounded extraction. Zero telemetry, zero external data transfer.
  - **BYOK Cloud Mode**: Bring Your Own API Key for instant responses on lightweight laptops (`Groq`, `OpenAI`, `Gemini`).
- **One-Command Docker Compose**: Complete orchestration of FastAPI, Qdrant, and Next.js in a single `docker compose up --build`.
- **Pre-loaded Sample Workspace**: Ships with 3 built-in domain documents (Research Paper, Q3 Financial Report with structured tables, and Enterprise SLA Contract) with starter prompts ready to test within 5 seconds.

### 3. 📂 Broad Multi-Format Ingestion
| Format | Ingestion Engine | Capabilities |
| :--- | :--- | :--- |
| **PDF** | PyMuPDF (`fitz`) | Coordinate extraction, ruled table parsing, multi-column reading order |
| **Scanned PDFs & Images** | `RapidOCR` (ONNX Runtime) | Automatic OCR fallback when page has zero selectable text |
| **Word (.docx)** | `python-docx` | Paragraph styles, embedded tables, list hierarchies |
| **Presentations (.pptx)** | `python-pptx` | Slide-by-slide chunking, presenter notes, shape text |
| **Spreadsheets (.xlsx, .csv)** | `openpyxl` / CSV | Columnar Markdown formatting with preserved table headers |
| **Web & Articles** | `BeautifulSoup4` + `httpx` | Main article extraction, boilerplate/nav removal |
| **YouTube Transcripts** | `youtube-transcript-api` | Timestamped transcript chunking with video jump links |

### 4. 💼 Practical Everyday Workflows
- **Smart Workspaces / Collections**: Create named folders (e.g., *"Q3 Audit"*, *"Legal Discovery"*, *"Semester 3 Thesis"*) and toggle specific files active/inactive.
- **One-Click Executive Summary**: Automatically synthesizes structured bullet points where every finding links directly to its source page.
- **Contradiction & Gap Finder**: Pinpoints conflicting dates, SLA guarantees, or financial figures across uploaded documents.
- **Export Verified Report**: Download complete research threads with verified citations into **Word (`.docx`)**, **PDF (`.pdf`)**, or **Markdown (`.md`)**.

---

## 🚦 Visual Trust & Citation UX

<div align="center">
  <table>
    <tr>
      <td width="33%" align="center">
        <h4 style="color:#16a34a">🟢 Directly Verified</h4>
        <p>Direct match verified against source document coordinates.</p>
      </td>
      <td width="33%" align="center">
        <h4 style="color:#d97706">🟡 Inferred Synthesis</h4>
        <p>Synthesized across multiple document paragraphs or sections.</p>
      </td>
      <td width="33%" align="center">
        <h4 style="color:#dc2626">🔴 Unsupported / Stripped</h4>
        <p>Flagged by self-reflection grader and stripped to prevent false trust.</p>
      </td>
    </tr>
  </table>
</div>

---

## 🚀 Quick Start

### Option A: Live Production App on Vercel (Cloud)

The frontend is live and deployed on Vercel:

- 🌐 **Live Web Application**: [https://document-research-assistant-main-mauve.vercel.app/](https://document-research-assistant-main-mauve.vercel.app/)
- ⚡ **Vercel Project Dashboard**: [https://vercel.com/agentic-pro/document-research-assistant-main](https://vercel.com/agentic-pro/document-research-assistant-main)

#### Deploy Your Own Copy (1-Click Cloud Deploy)

Deploy the Next.js React 19 frontend instantly to your own Vercel account:

[![Deploy with Vercel](https://vercel.com/button)](https://vercel.com/new/clone?repository-url=https%3A%2F%2Fgithub.com%2Fjitesh2907%2Fdocument-research-assistant-main&root-directory=frontend&project-name=citation-rag-assistant&repository-name=document-research-assistant-main&env=NEXT_PUBLIC_API_URL)

1. Click the **Deploy** button above, or import [`jitesh2907/document-research-assistant-main`](https://github.com/jitesh2907/document-research-assistant-main) in your [Vercel Dashboard](https://vercel.com/new).
2. **Crucial Setting (Root Directory)**: If importing manually in Vercel, set **Root Directory** to `frontend` (clicking the 1-Click button sets this automatically).
3. In **Environment Variables**, set `NEXT_PUBLIC_API_URL` to your backend URL (e.g., hosted on Render, Railway, or Fly.io; leave blank to connect to your local backend on port 8000).
4. Click **Deploy**. Vercel will automatically compile the Next.js application using [`frontend/vercel.json`](frontend/vercel.json).

---

### Option B: One-Command Docker Compose (Full Stack)

Run the entire stack (FastAPI Backend + Qdrant Vector Engine + Next.js Frontend):

```bash
# Clone the repository
git clone https://github.com/jitesh2907/document-research-assistant-main.git
cd document-research-assistant-main

# Launch all services
docker compose up --build
```

- **Frontend UI**: [http://localhost:3000](http://localhost:3000)
- **FastAPI Documentation**: [http://localhost:8000/docs](http://localhost:8000/docs)
- **Qdrant Vector Dashboard**: [http://localhost:6333/dashboard](http://localhost:6333/dashboard)

---

### Option C: Local Native Setup

<details open>
<summary><b>1. Backend Setup (Python 3.11+)</b></summary>

```bash
cd backend

# Create virtual environment and install dependencies
# Windows (PowerShell):
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install uv
uv sync --extra dev --no-install-project

# Linux / macOS:
python3 -m venv .venv
source .venv/bin/activate
pip install uv
uv sync --extra dev --no-install-project

# Start the FastAPI server
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

</details>

<details open>
<summary><b>2. Frontend Setup (Node.js 20+)</b></summary>

```bash
cd frontend

# Install dependencies
npm install

# Start Next.js development server
npm run dev
```

Open [http://localhost:3000](http://localhost:3000) in your browser.

</details>

<details>
<summary><b>3. Windows One-Click Script</b></summary>

A pre-configured PowerShell script is provided at the repository root:
```powershell
.\start-local.ps1
```
This script validates your Python and Node environments, launches both servers, and opens the application in your default browser.

</details>

---

## 🧪 Testing & Verification

The test suite validates the entire LangGraph workflow, hybrid store fusion, table extraction, and self-reflection grading:

```bash
cd backend
.\.venv\Scripts\python.exe -m pytest -v
```

<details>
<summary><b>View Test Suite Output</b></summary>

```text
============================= test session starts =============================
platform win32 -- Python 3.11.9, pytest-9.2.0, pluggy-1.6.0
collected 5 items

tests/test_rag_pipeline.py::test_sample_pdfs_generation_and_ingestion PASSED [ 20%]
tests/test_rag_pipeline.py::test_hybrid_retrieval_and_rrf PASSED             [ 40%]
tests/test_rag_pipeline.py::test_rag_graph_execution PASSED                 [ 60%]
tests/test_rag_pipeline.py::test_sample_workspace_endpoint PASSED           [ 80%]
tests/test_rag_pipeline.py::test_report_exporter PASSED                     [100%]

============================= 5 passed in 59.88s ==============================
```

</details>

---

## 🛠️ Workflows & Tools

### 1. Dual-Mode Inference Configuration
Click the **⚙️ Settings** icon in the top navigation bar to configure inference:

| Setting | Options | Description |
| :--- | :--- | :--- |
| **Inference Mode** | `100% Private Local` or `BYOK Cloud` | Toggle between offline local inference and cloud APIs |
| **Cloud Provider** | `Groq`, `OpenAI`, `Gemini` | Choose your preferred high-speed LLM provider |
| **Cloud API Key** | `gsk_...` / `sk-...` / `AIza...` | Stored securely in your browser's local session |
| **Local Ollama URL** | `http://127.0.0.1:11434` | Point to any local Ollama instance |
| **Local Model** | `llama3.1:8b`, `mistral`, `phi3` | Select any model installed in your local Ollama library |

### 2. Built-in One-Click Actions
- **📋 Executive Summary**: Select any document or workspace and click *Executive Summary*. The system automatically extracts key findings, metrics, and risks with linked citations.
- **🔍 Contradiction Finder**: Select multiple documents and run *Find Contradictions*. The assistant identifies discrepancies in numbers, dates, terms, and commitments.
- **📥 Verified Report Export**: Export verified Q&A threads as publication-ready **Markdown**, Microsoft **Word (.docx)**, or **PDF** files with structured footnotes and confidence ratings.

---

## 📡 API Reference

<details>
<summary><b>Expand REST & SSE API Endpoints</b></summary>

### Query & Streaming
- `POST /api/query/stream` — **SSE Streaming Endpoint**. Streams LLM tokens live, followed by parsed bounding-box citations and claim verification badges.
- `POST /api/query` — Synchronous multi-hop RAG query with self-reflection grading.
- `POST /api/workflows/executive-summary` — Generates a verified bulleted executive summary.
- `POST /api/workflows/contradictions` — Analyzes active documents for conflicting information.

### Workspace & Document Management
- `GET /api/workspaces` — List all workspaces and file counts.
- `POST /api/workspaces` — Create a new workspace collection.
- `GET /api/workspaces/{id}/documents` — List documents with active status and chunk statistics.
- `POST /api/upload` — Multi-format file uploader (`.pdf`, `.docx`, `.pptx`, `.xlsx`, `.csv`, `.md`, `.txt`, images).
- `POST /api/ingest/url` — Ingest web article or YouTube transcript.
- `POST /api/documents/{id}/toggle-active` — Toggle document inclusion in RAG context.
- `POST /api/workspaces/sample` — Pre-load sample research, financial, and legal documents.

### Document Viewer & Export
- `GET /api/documents/{id}/raw` — Serve raw document stream for the side-by-side viewer.
- `GET /api/documents/{id}/page/{page}/image` — Render a specific page as a high-resolution PNG.
- `POST /api/export` — Export verified findings as `.md`, `.docx`, or `.pdf`.

</details>

---

## ⚙️ Configuration & Environment Variables

Create a `.env` file in the `backend/` directory or pass environment variables:

```ini
# Inference Mode
LLM_PROVIDER=auto              # "auto" | "ollama" | "openai" | "gemini" | "groq" | "extractive"

# Local Ollama
OLLAMA_BASE_URL=http://127.0.0.1:11434
OLLAMA_MODEL=llama3.1:8b

# Cloud BYOK
GROQ_API_KEY=
OPENAI_API_KEY=
GEMINI_API_KEY=

# Storage & Vectors
QDRANT_URL=http://localhost:6333  # Leave blank for local on-disk storage
DATA_DIR=backend/data
```

---

## 📄 License

This research assistant project is available under the MIT License.

