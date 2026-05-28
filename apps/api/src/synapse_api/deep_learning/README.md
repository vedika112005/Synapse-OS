# Deep Learning Enhancements for SynapseOS

This module introduces advanced Deep Learning capabilities into the SynapseOS Knowledge Management Engine without modifying the existing deterministic logic, conflict detection, or Multi-Agent Reasoning systems. These concepts bridge traditional RAG/Agentic architectures with custom-trained Neural Networks.

## Included Deep Learning Concepts

### 1. Document Policy Classification (PyTorch MLP)
**File:** `policy_classifier.py`
Instead of relying solely on rule-based heuristics or LLM inference for categorizing documents (e.g., HR, Security, Finance), the `PolicyClassifier` uses a Multi-Layer Perceptron (MLP) trained natively on the document embeddings.
*   **Concept:** Supervised Learning on Vector Embeddings.
*   **Benefit:** Orders of magnitude faster and significantly cheaper than calling an LLM (such as Llama-3.3 on Groq) just to classify a document. It can categorize thousands of documents in milliseconds natively via matrix multiplication.

### 2. Autoencoder for Document Anomaly Detection
**File:** `anomaly_detector.py`
The `DocumentAnomalyAutoencoder` learns the standard underlying distribution of enterprise policies by reconstructing input embeddings. If a newly uploaded document results in a high "Reconstruction Error" (MSE Loss), it implies that its semantic structure heavily deviates from known policies.
*   **Concept:** Unsupervised Representation Learning / Anomaly Detection.
*   **Benefit:** Instantly flags potential phishing attempts, maliciously injected knowledge, or highly conflicting data without relying purely on text-overlap via ChromaDB. It understands the latent structure of safe data.

## How to use (Future Integration)
These deep learning modules are currently modular and do not interfere with `apps/api/src/synapse_api/main.py`.

In a future iteration, you can integrate them by doing the following in your pipeline:
```python
from synapse_api.deep_learning import PolicyClassifier, compute_reconstruction_error

# Given an embedding of a document chunks from your TextSplitter:
embedding_tensor = torch.tensor(document_embedding)

# 1. Check for conceptual anomalies immediately
anomaly_score = compute_reconstruction_error(autoencoder_model, embedding_tensor)
if anomaly_score > THRESHOLD:
    trigger_conflict_hold(document) # Uses existing hold logic

# 2. Tag with department
department_logits = classifier_model(embedding_tensor)
department_index = torch.argmax(department_logits, dim=1)
```
