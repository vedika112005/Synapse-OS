# 🗺️ SynapseOS System Architecture & Workflow Diagram

This document contains the complete, detailed visualization of the SynapseOS autonomous pipeline. It maps the exact data flow from the moment a user interacts with the dashboard down to the deepest neural processing clusters.

> **Note:** This diagram is written in **Mermaid.js**. If viewing this on GitHub, it will automatically render as a beautiful, interactive flowchart. If your markdown viewer does not support Mermaid natively, you can copy the code block below into [Mermaid Live Editor](https://mermaid.live) to view the graph.

```mermaid
graph TD
    %% Base Styling
    classDef user fill:#2563eb,stroke:#1e3a8a,stroke-width:2px,color:#fff,font-weight:bold
    classDef frontend fill:#0f172a,stroke:#334155,stroke-width:2px,color:#fff
    classDef backend fill:#059669,stroke:#047857,stroke-width:2px,color:#fff
    classDef ai fill:#7c3aed,stroke:#5b21b6,stroke-width:2px,color:#fff
    classDef db fill:#d97706,stroke:#b45309,stroke-width:2px,color:#fff
    classDef danger fill:#dc2626,stroke:#991b1b,stroke-width:2px,color:#fff

    %% Actors
    Employee((Employee)):::user
    Admin((Administrator)):::user

    %% UI Next.js
    subgraph UI [SynapseOS Frontend Interface - Next.js]
        Upload[1. Knowledge Upload Zone]:::frontend
        Draft[2. Direct Policy Co-Pilot]:::frontend
        Chat[3. Neural Query Chatbot]:::frontend
        Lab[4. Deep Learning Lab Dashboard]:::frontend
    end

    Employee --> Upload
    Employee --> Draft
    Employee --> Chat
    Admin --> Lab
    Admin -. Calibrates Strictness .-> DB Settings

    %% Backend Routing
    subgraph BackendSys [FastAPI Orchestrator Layer]
        Extract[Text Extraction & Formatting]:::backend
        VetoLogic{Autonomous Governance Engine}:::backend
        PDF[Dynamic PDF Generator FPDF]:::backend
    end

    Upload -- Raw Document --> Extract
    Extract -- Raw Text --> VetoLogic

    %% AI Checking
    subgraph AIEngine [Local Intelligence Engines]
        Mistral[Mistral-7B: Semantic Classifier]:::ai
        ChromaMath[ChromaDB: Vector Anomaly Math]:::ai
    end

    VetoLogic -- 1. Asks for Meaning --> Mistral
    Mistral -. Classifies Valid/Irrelevant .-> VetoLogic
    
    VetoLogic -- 2. Asks for Structure --> ChromaMath
    ChromaMath -. Returns L2 Distance / Conflict Status .-> VetoLogic

    %% The Decisions
    VetoLogic -- "Failed Rules (Irrelevant, Anomaly, Duplicate)" --> Reject[INCINERATE: Auto-Delete File]:::danger
    VetoLogic -- "Passed Security Protocols" --> Accept[ASSIMILATE: Accept the File]:::backend
    
    Accept --> PDF
    
    %% Direct Policy Workflow
    Draft -- "Submit Draft" --> Mistral
    Mistral -. "Suggests Fixes / Highlights Risks" .-> Draft
    Draft -- "Publish Policy Command" --> PDF

    %% Memory
    subgraph StorageLayer [Enterprise Database Layer]
        Chroma[ChromaDB: Knowledge Graph]:::db
        SQL[SQLite: Audit Ledger]:::db
        Settings((DB Settings)):::db
        Vault[Disk: /enterprise_storage]:::db
    end

    PDF -- Save .PDF File --> Vault
    Accept -- Inject Vectors --> Chroma
    Reject -- Log the Rejection Trace --> SQL
    Accept -- Log Success & File Link --> SQL

    %% Chat Workflow
    Chat -- "Ask Question" --> Chroma
    Chroma -. "Retrieves Corporate Context" .-> Mistral
    Mistral -. "Generates Cited Answer" .-> Chat

    %% Dashboard Telemetry
    Lab -. "Reads Analytics" .-> SQL
    Lab -. "Reads Vector Volume" .-> Chroma
```

---

### 📖 How to Read This Diagram

1. **Top Container (Blue & Slate):** Represents the human interactions and the Next.js visual dashboard.
2. **Left Flow (Ingestion):** Follow the lines from `Knowledge Upload` down into the `FastAPI Orchestrator`. Here, it faces the diamond `Autonomous Governance Engine`.
3. **The Interrogation Loop (Purple):** The engine talks back and forth with `Mistral-7B` and `ChromaDB`. If the document fails the semantic or structural tests, it diverts securely to the red `INCINERATE` box.
4. **The Assimilation Route (Green):** If approved, the data flows through completely automated asset generation (`FPDF`) and settles permanently into the database containers (`ChromaDB`, `SQLite`, and `Vault`).
5. **The Retrieval Loop:** Observe how the `Neural Query Chatbot` accesses the `ChromaDB` (Memory) to pull context and feed it directly back to Mistral to instantly answer the employee's original question!
