# 🧠 SynapseOS

**A 100% Private, Zero-Trust Autonomous Enterprise Knowledge & Governance Pipeline**

SynapseOS is an advanced, local-first artificial intelligence application designed specifically to eliminate human mediation in corporate knowledge ingestion. By structurally combining large language model semantic filtering with vector math anomaly mechanics, SynapseOS operates as a fully independent "Glass Box" gateway.

## ✨ Core Features
*   **Fully Autonomous Vetos:** No manual review required. The orchestrator identifies policy overlaps, alien structures, or policy deviations and natively rejects/supercedes files without a human supervisor.
*   **Strict Structural Anomaly Engine:** Using Euclidean distance scanning within ChromaDB, any document that structurally deviates past a corporate baseline threshold is flagged and incinerated.
*   **100% Local Privacy:** Fully integrated with `Ollama` and localized models (`Mistral-7B`), ensuring zero corporate data ever leaves the host machine.
*   **Direct AI Policy Drafting Workspace:** Co-author documentation directly alongside an LLM compliance scanner. Once verified, the dashboard automatically outputs and indexes a raw, styled Corporate PDF via `FPDF`.
*   **Glass Box Transparency Dashboard:** Demystifies the Neural Engine. View dynamic Threshold sliders, live MSE drift, and transparent textual rationality tracing out exactly *why* the AI made the decisions it did.

---

## 🛠️ Tech Architecture Context
*   **Backend Interface:** Python 3.11, FastAPI, Langchain, Uvicorn, FPDF
*   **Vector Engine:** ChromaDB
*   **Machine Learning API:** Localized Ollama (`mistral`) & SentenceTransformers
*   **Frontend Engine:** Next.js, React, TailwindCSS, Framer Motion
*   **Databases:** SQLite3 (Audit Ledger, Persistent Rule Settings), ChromaDB (Vector Search / RAG)

---

## 🚀 Getting Started

### 1. Prerequisites
- Node.js (v18+)
- Python (v3.10+)
- [Ollama](https://ollama.com/) (Must have the `mistral` model pulled: `ollama pull mistral`)

### 2. Backend Initialization (FastAPI)
Navigate to the root directory and activate your Python environment:
```bash
# 1. Start your virtual environment
.\venv_311\Scripts\activate

# 2. Add API to the python-path
$env:PYTHONPATH="./apps/api/src"

# 3. Start the FastAPI development server
python -m uvicorn synapse_api.main:app --host 0.0.0.0 --port 8000 --reload
```

### 3. Frontend Initialization (Next.js)
Open a separate terminal window:
```bash
cd apps/web

# Install all JavaScript parameters explicitly
npm install

# Build and run the local staging server
npm run dev
```

### 4. Experience the Platform
Visit `http://localhost:3000` in your web browser. 
Log in using default administrator attributes to access the Neural Pipeline configuration interfaces. Upload a document (or generate one directly) to watch the semantic mapping unfold in real-time.

---
*Developed as an isolated, fully automated corporate environment.*
