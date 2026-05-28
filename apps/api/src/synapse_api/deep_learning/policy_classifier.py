import torch
import torch.nn as nn
import torch.optim as optim
from torch.utils.data import DataLoader, Dataset
import torch.nn.functional as F

class DocumentClassificationDataset(Dataset):
    def __init__(self, embeddings, labels):
        """
        Args:
            embeddings (list of torch.Tensor): The document embeddings (e.g., from Chroma / Llama).
            labels (list of int): The category labels for the documents.
        """
        self.embeddings = embeddings
        self.labels = labels

    def __len__(self):
        return len(self.embeddings)

    def __getitem__(self, idx):
        return self.embeddings[idx], self.labels[idx]

class PolicyClassifier(nn.Module):
    """
    A deep learning model for classifying policy documents into different categories
    (e.g., HR, Finance, IT Security) using their vector embeddings.
    Uses BAAI/bge-small-en embeddings (384 dimensions) from ChromaDB.
    """
    def __init__(self, input_dim=384, hidden_dim=256, num_classes=5, dropout_rate=0.3):
        super(PolicyClassifier, self).__init__()
        
        # Multi-layer perceptron (MLP) for classification
        self.fc1 = nn.Linear(input_dim, hidden_dim)
        self.bn1 = nn.BatchNorm1d(hidden_dim)
        self.dropout1 = nn.Dropout(dropout_rate)
        
        self.fc2 = nn.Linear(hidden_dim, hidden_dim // 2)
        self.bn2 = nn.BatchNorm1d(hidden_dim // 2)
        self.dropout2 = nn.Dropout(dropout_rate)
        
        self.fc3 = nn.Linear(hidden_dim // 2, num_classes)

    def forward(self, x):
        # Layer 1 with ReLU activation and Batch Normalization
        x = self.fc1(x)
        x = F.relu(x)
        x = self.bn1(x)
        x = self.dropout1(x)
        
        # Layer 2
        x = self.fc2(x)
        x = F.relu(x)
        x = self.bn2(x)
        x = self.dropout2(x)
        
        # Output layer
        x = self.fc3(x)
        return x

def train_model(model, dataloader, epochs=10, learning_rate=0.001):
    """
    Standard PyTorch training loop for the PolicyClassifier.
    """
    criterion = nn.CrossEntropyLoss()
    optimizer = optim.Adam(model.parameters(), lr=learning_rate)
    
    model.train()
    for epoch in range(epochs):
        running_loss = 0.0
        for inputs, labels in dataloader:
            # Zero the parameter gradients
            optimizer.zero_grad()

            # Forward pass
            outputs = model(inputs)
            loss = criterion(outputs, labels)

            # Backward pass and optimize
            loss.backward()
            optimizer.step()

            running_loss += loss.item()
            
        print(f"Epoch {epoch+1}/{epochs}, Loss: {running_loss/len(dataloader):.4f}")
    
    return model
