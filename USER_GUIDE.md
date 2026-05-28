# 📖 SynapseOS Simple User Guide

Welcome to SynapseOS! This document is a step-by-step instruction manual outlining exactly how to operate the dashboard. By following these steps, any user can upload documents, create policies, adjust the AI, and chat with corporate knowledge.

---

## 🔑 1. Getting Started
1. Open your web browser and go to `http://localhost:3000`.
2. Login using your assigned email and password. (Depending on your role, you are either a standard user or an Admin).
3. Once logged in, you will see the **Main Sidebar** on the left. You will use this sidebar to navigate between everything in the system.

---

## 📤 2. How to Upload a Document
*Use this feature when you already have a completed corporate file (PDF, TXT, DOCX) that you want to teach the AI.*

1. Click on **"Governance Audit"** in the left sidebar.
2. At the top of the page, click on the **Upload Knowledge** drag-and-drop zone.
3. Select the file from your computer (e.g., `HR_Policy.pdf`). 
4. Click **Confirm Upload**.
5. **Wait for the AI:** The screen will show spinning steps as the AI reads and categorizes your file.
    *   ✅ **If Green (Categorized as Relevant):** The document was officially approved by the AI and saved to the database.
    *   ❌ **If Yellow (Flagged Irrelevant/Conflict):** The document was rejected (e.g., it was a duplicate policy, or not a policy at all). Read the red text to see exactly why the AI blocked it.
6. Scroll down to the **Submissions History Table** to see a permanent list of all uploaded documents. Click any filename here to view the PDF.

---

## ✍️ 3. How to Create a New Policy from Scratch
*Use this feature if you don't have a file, but want to write a new rule using the AI's help.*

1. Click on **"Policy Co-Pilot"** in the left sidebar.
2. In the left panel, type a **Policy Title** (e.g., "Company Dress Code").
3. Select who should see this policy from the dropdown (General, User, or Admin).
4. Type your rough draft into the **Policy Body** text box. Don't worry about making it perfect.
5. Click the **"Verify Policy"** button.
6. Look at the **Right Panel**. The AI will now act like a lawyer and audit your text. It will show you:
    *   Any Legal/Security Risks (High, Medium, Low).
    *   Whether your draft conflicts with any older rules.
    *   A list of **Improvement Suggestions**.
7. If you like a suggestion, click **"＋ Append Clause"**. It will automatically format and inject that professional rule into your draft on the left.
8. When you are finished, click **"Publish Policy"**.
9. The system will flash a success message and automatically generate a polished PDF. You can click "View Generated PDF" to download it immediately!

---

## 💬 4. How to Ask the AI Questions (Chat)
*Use this feature when you want answers based ONLY on the approved documents in the database.*

1. Click on **"Neural Chat"** (or Search) in the left sidebar.
2. Type a business question into the text bar (e.g., *"What is our policy on remote work expenses?"*).
3. Hit Enter.
4. The AI will search the knowledge graph and type out a detailed response. It will only answer using verified company data, ensuring you get safe and accurate information.

---

## 🎛️ 5. How to Adjust the AI's Strictness (Admins Only)
*Use this feature if you want to see the health of the system or change how strictly the AI rejects documents.*

1. Click on **"Deep Learning Lab"** in the left sidebar.
2. **Check System Health:** At the top of the screen, you will see three stats: how many memories the AI holds, the anomaly volatility, and the system connection status.
3. **Change Strictness:** In the middle of the screen, you will see a slider.
    *   Drag the slider **UP** to make the system **Forgiving** (allows slightly messy or uncommon document styles).
    *   Drag the slider **DOWN** to make the system **Strict** (rejects anything that isn't a perfect corporate document).
4. Click **"Calibrate Engine"** to lock your choice into the database.
5. Scroll to the bottom of the page to read the live **Neural Trace**—a scrolling terminal showing the math and logic behind the AI's recent decisions.
