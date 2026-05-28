# 🧠 SynapseOS Neural Architecture & Governance Workflow

This document explicitly outlines the entirely automated, "zero-human-trust", Glass-Box workflow driving SynapseOS's intelligence processing pipeline from document ingestion to neural retrieval.

---

## 🏗️ 1. Multi-Dimensional Ingestion Pipeline
When a user submits a corporate document (PDF, DOCX, TXT) to the SynapseOS portal, the backend **FastAPI Orchestrator** traps it in the `UPLOAD_STAGING_DIR`.
1. **Extraction**: Using deep Optical Character Recognition (OCR) fallback and PyPDF2 parsing algorithms, all raw text and visual metadata are extracted.
2. **Sanitization**: The text is strictly normalized to `latin-1` boundaries preventing catastrophic encoder crashes later in the execution phase.

---

## ⚖️ 2. Autonomous Governance & Semantic Guardrails
The raw text enters the **Hybrid Multi-Agent Flow**. Instead of querying standard APIs, the orchestration layer strictly routes queries to an on-device local engine (`Mistral-7B via Ollama`).
- **Semantic Classification**: The LLM operates under a specialized "System Directive" limiting input scope exclusively to *Legal Contracts* and *Corporate Policies*.
- **The Filter**: If the AI heuristically deduces the content is a casual email, recipe, or blog, it programmatically flags `"relevance": "irrelevant"`.
- **Action**: When flagged, the backend instantaneously intercepts the file, deletes it securely from the volume, and returns a UI feedback lock reporting exactly *why* the AI vetoed the data.

---

## 🧮 3. Distance Anomaly & Alien Artifact Rejection 
If the file tricks the semantic AI (e.g., a "Chocolate Cookie Policy"), it faces a mathematical gauntlet: the **Vector Latent Space**.
1. **Chunking**: The document is destructed into semantic 1000-character overlapping chunks.
2. **Embedding Matching**: Chunks are mathematically vectorized and projected into a multi-dimensional subspace alongside existing corporate documents securely held in **ChromaDB**.
3. **Anomaly Distance**: The engine searches for structural adjacency. If the newest document has a baseline topological match of **< 45%**, it is labeled an *Isolational Anomaly* (it conceptually looks nothing like traditional business policies).
4. **Action**: The upload is halted, classified `irrelevant`, and destroyed.

---

## ⚔️ 4. Overlap & Conflict Vetos
Assuming the document is valid and structurally corporate, it is scanned a second time against the absolute existing database topology. 
1. If the database calculates an L2-Distance equivalent to an **>85% cosine match** with an exact prevailing repository document, a **Conflict Exception** is thrown.
2. **Action**: The system enforces "Zero Replication" and rejects the document instantly, preventing data hallucinations and duplicate knowledge embeddings. 

---

## 📄 5. Dynamic FPDF Asset Generation
For custom policies composed physically inside the AI **Policy Draft Workspace**:
1. The user inputs their content directly. The local Mistral-7B LLM runs predictive compliance mapping: yielding High/Medium/Low systemic risks, identifying internal conflict hazards, and appending AI-recommended compliance suggestions.
2. Once the user clicks "Publish", the Python backend mechanically compiles a styled, official Corporate PDF object via `FPDF` and injects it dynamically into the Enterprise Storage vault. 

---

## 👁️ 6. The "Glass Box" Transparency Layer
SynapseOS solves the "Black Box" LLM problem by routing all internal variables out to visually comprehensible UI interfaces built in **Next.js & TailwindCSS**:
1. **Risk Scores**: Every file's specific liability scoring logic and standard deviation is mapped explicitly to qualitative phrases in the dashboard.
2. **Immutable Audit Ledger**: Administrators can expand any document historically to literally see the unadulterated neural rationale text confirming why the AI classified, rejected, or vetoed a file.
3. **Retrieval Access**: Users can query the overarching corporate brain. The LLM performs **RAG (Retrieval-Augmented Generation)**, absorbing contextual chunks from Vector space to generate purely deterministic, cited answers.
