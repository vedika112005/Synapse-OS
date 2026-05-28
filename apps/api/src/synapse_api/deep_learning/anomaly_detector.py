import torch
import torch.nn as nn
import torch.optim as optim

class DocumentAnomalyAutoencoder(nn.Module):
    """
    Autoencoder for Unsupervised Anomaly Detection.
    By learning to reconstruct "normal" document embeddings, documents that 
    have a high reconstruction error can be flagged as anomalous (e.g., policy conflicts or corrupted data).
    Uses BAAI/bge-small-en embeddings (384 dimensions) from ChromaDB.
    """
    def __init__(self, embedding_dim=384, hidden_dim=128, bottleneck_dim=32):
        super(DocumentAnomalyAutoencoder, self).__init__()
        
        # Encoder: Compresses the embedding to a smaller latent space
        self.encoder = nn.Sequential(
            nn.Linear(embedding_dim, hidden_dim),
            nn.LeakyReLU(0.2),
            nn.BatchNorm1d(hidden_dim),
            nn.Dropout(0.2),
            nn.Linear(hidden_dim, bottleneck_dim),
            nn.LeakyReLU(0.2)
        )
        
        # Decoder: Reconstructs the original embedding from the latent space
        self.decoder = nn.Sequential(
            nn.Linear(bottleneck_dim, hidden_dim),
            nn.LeakyReLU(0.2),
            nn.BatchNorm1d(hidden_dim),
            nn.Dropout(0.2),
            nn.Linear(hidden_dim, embedding_dim),
            nn.Sigmoid() # Assumes embeddings are normalized between 0 and 1
        )

    def forward(self, x):
        latent = self.encoder(x)
        reconstructed = self.decoder(latent)
        return reconstructed

def compute_reconstruction_error(model, doc_embedding):
    """
    Evaluates the anomaly score of a document embedding based on reconstruction error (MSE).
    """
    model.eval()
    with torch.no_grad():
        reconstructed = model(doc_embedding)
        mse_loss = nn.MSELoss()(reconstructed, doc_embedding)
        
    return mse_loss.item()
