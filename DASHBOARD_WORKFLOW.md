# 🖥️ SynapseOS Dashboard: Complete Visual Workflow

This document provides a highly detailed, step-by-step user journey through the **SynapseOS Next.js Web Dashboard**. It explains exactly what a user sees, clicks, and experiences across the platform's various modules.

---

## 🔐 1. The Entry Point: Authentication & Navigation
When a user launches `http://localhost:3000`, they are greeted by the secure perimeter of SynapseOS.

*   **Login Layer**: Users authenticate using their corporate credentials. The system determines their role (`user` vs. `admin`).
*   **The Global Sidebar**: Upon entry, a sleek, dark-themed navigation sidebar anchors the left side of the screen. It provides persistent, 1-click routing to the four major pillars of the platform:
    1. **Neural Chat / Search** (The Retrieval Engine)
    2. **Governance Audit** (File Uploads & History)
    3. **Deep Learning Lab** (The AI Control Center)
    4. **Policy Co-Pilot** (The Drafting Interface)

---

## 🎛️ 2. The Intelligence Core: Deep Learning Lab (`/deep-learning`)
This page is the "command center" reserved for administrators to monitor and tweak the AI's strictness.

*   **Top Row - Brain Health Monitor**: Three highly visual metric cards display live telemetry from the backend:
    *   *Active Vector Embeddings*: Shows exactly how many "chunks" of memory the AI currently holds.
    *   *Knowledge Base Volatility*: A percentage indicating how chaotic or anomalous the recent uploads have been.
    *   *System Status*: A glowing green indicator confirming the LLM and Vector databases are online.
*   **The Main Interactive Element - The Strictness Slider**: 
    *   In the center of the screen, administrators see a dynamic slider ranging from `1.0` to `3.0`. 
    *   *Action*: If an admin drags the slider down, the UI instantly updates to show that the AI will be "Strict & Unforgiving" (rejecting anything slightly abnormal). Dragging it up makes the AI "Forgiving" (allowing diverse document formats). Clicking **"Calibrate Engine"** securely locks this setting into the SQLite database.
*   **The Neural Trace Ledger**: Below the slider is a live, scrolling terminal window. It translates the AI's math into plain English natively in the browser, showing exactly which files had High/Low Mean Squared Errors (MSE) and why they were structurally accepted or isolated.

---

## 📂 3. Knowledge Ingestion: Uploads & Governance Audit
This hub is where physical documents (PDF, TXT, DOCX) cross the boundary from the real world into the AI brain.

*   **The Upload Modal**: 
    *   A massive, inviting drag-and-drop zone sits at the top of the interface. 
    *   *Action*: The user drops a file (e.g., `Cybersecurity_Policy.pdf`). 
    *   *Live Animations*: Immediately, the UI locks and triggers a sequence of glowing loading steps: *"Extracting Text" ➔ "Running Semantic Mistral Check" ➔ "Mapping to Latent Space"*.
*   **The Categorization Feedback Block**: 
    *   If the system accepts it, the UI flashes a massive **Green "✨ Categorized as Relevant"** banner.
    *   If the file is a recipe or duplicate, the UI violently flashes a **Yellow "👽 Document Flagged: Irrelevant"** banner, explicitly printing the AI's reasoning on the screen.
*   **The Read-Only Submissions Ledger**: 
    *   Below the upload zone is a clean, chronological table. It acts as an immutable audit log.
    *   *Action*: A user can hover over any filename in the list. The text illuminates blue, and a **"VIEW PDF ↗"** badge appears. Clicking it opens the legally ingested document directly retrieved from the backend. 

---

## ✍️ 4. The Policy Co-Pilot: Direct Policy Creator (`/new-policy`)
When a user needs to write a rule from scratch, they enter this split-pane workspace.

*   **The Left Pane (The Drafting Board)**: 
    *   Contains clean text-input fields for the Policy Title, Target Audience dropdown, and a large Markdown-supported text area.
    *   *Action*: The user types a rough draft of a rule.
*   **The Right Pane (The AI Auditor)**: 
    *   Empty at first. When the user clicks **"Verify Policy"** on the left pane, a spinning loading halo appears.
    *   *Action*: The right pane explosively populates with three distinct UI cards:
        1. **Risk Assessment Card**: Shows High/Medium/Low badges natively indicating legal or security flaws in the draft (e.g., *RED High Risk: No Password Expiry mentioned*).
        2. **Conflict Card**: Alerts if the draft contradicts any existing rules.
        3. **Improvement Suggestions Card**: Lists perfectly formatted clauses written by the AI to fix the risks.
*   **The 1-Click "Append" Button**: 
    *   *Action*: The user clicks a small "＋ Append Clause" underneath a suggestion. The UI instantly injects the AI's legal phrasing into the user's messy draft on the left.
*   **Publishing**: Pressing **"Publish Policy"** fires an animation. Milliseconds later, a green success banner appears revealing a link to **"📄 View Generated PDF"**, proving the AI successfully minted their text into an official PDF document.

---

## 💬 5. The Neural Query Engine: RAG Search (The Chatbot)
The primary way standard employees interact with the system once documents are ingested.

*   **The Chat Interface**: Looks similar to modern consumer text AIs, but bounded entirely by corporate rules.
*   **Querying**: 
    *   *Action*: The user types *"What is our policy on remote work equipment?"*
*   **Retrieval Animations**: The UI displays quick status badges *"Digging into ChromaDB..." ➔ "Analyzing Vectors"* showing the user exactly what the system is doing.
*   **The Output**: The system replies with a highly deterministic, cited answer. It does not hallucinate; if the answer isn't in the uploaded documents from Step 3 or Step 4, it politely states that corporate knowledge does not cover the topic.
