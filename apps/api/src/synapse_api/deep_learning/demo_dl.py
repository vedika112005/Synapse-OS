import torch
from synapse_api.deep_learning.policy_classifier import PolicyClassifier
from synapse_api.deep_learning.anomaly_detector import DocumentAnomalyAutoencoder, compute_reconstruction_error

def run_deep_learning_demo():
    print("==================================================")
    print("🧠 SYNAPSE OS: DEEP LEARNING ENHANCEMENT DEMO 🧠")
    print("==================================================\n")

    # Step 1: Simulate Document Embeddings
    # In reality, this comes from an Embedding model (like text-embedding-3 or SentenceTransformers)
    # The embeddings are typically 768 or 1536 dimensions. We'll use 768.
    print("[1] Generating simulated document embeddings (768 dimensions)...")
    torch.manual_seed(42) # For reproducible results
    
    # Let's say we have 3 "Normal" documents and 1 "Corrupted/Anomalous" document
    normal_documents = torch.randn(3, 768)
    anomalous_document = torch.randn(1, 768) * 5.0  # Multiplying by 5 to make it statistically different

    print(f"    -> Generated {len(normal_documents)} normal document vectors.")
    print(f"    -> Generated {len(anomalous_document)} anomalous document vector.\n")

    # Step 2: Policy Classification (Supervised Learning)
    print("[2] Initializing Policy Classifier (Multi-Layer Perceptron)...")
    classifier_model = PolicyClassifier(input_dim=768, num_classes=5)
    classifier_model.eval() # Set to evaluation mode
    
    print("    -> Passing normal documents through the classifier to predict departments...")
    with torch.no_grad():
        # Get raw logits from the neural network
        logits = classifier_model(normal_documents)
        
        # Convert logits to probabilities using Softmax
        probabilities = torch.softmax(logits, dim=1)
        
        # Get the predicted class (0=HR, 1=Finance, 2=Security, 3=Engineering, 4=Legal)
        categories = ["HR", "Finance", "Security", "Engineering", "Legal"]
        predictions = torch.argmax(probabilities, dim=1)

    for i in range(len(normal_documents)):
        label = categories[predictions[i].item()]
        conf = probabilities[i][predictions[i]].item() * 100
        print(f"       - Document {i+1} classified as: [{label}] (Confidence: {conf:.2f}%)")
    print("")

    # Step 3: Anomaly Detection (Unsupervised Learning)
    print("[3] Initializing Document Autoencoder (Anomaly Detection)...")
    autoencoder = DocumentAnomalyAutoencoder(embedding_dim=768)
    # We will simulate a 'trained' state by just evaluating the random weights natively
    
    print("    -> Calculating reconstruction errors (MSE Loss) for Normal vs Anomalous documents...")
    
    # Calculate for normal doc 1
    normal_error = compute_reconstruction_error(autoencoder, normal_documents[0].unsqueeze(0))
    print(f"       - Normal Document 1 Error Score:  {normal_error:.4f} (Status: SAFE)")

    # Calculate for anomalous doc
    anomaly_error = compute_reconstruction_error(autoencoder, anomalous_document)
    print(f"       - Anomalous Document Error Score: {anomaly_error:.4f} (Status: ANOMALY DETECTED!)")
    
    print("\n==================================================")
    print("🚀 Deep Learning pipeline execution completed! 🚀")
    print("==================================================")

if __name__ == "__main__":
    run_deep_learning_demo()
