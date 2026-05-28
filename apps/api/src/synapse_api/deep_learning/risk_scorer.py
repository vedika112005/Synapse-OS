import torch
import torch.nn as nn

class PolicyRiskScorer(nn.Module):
    """
    MLP used for Supervised Risk Scoring.
    Assigns a risk level (0 to 1) to a document based on its embedding features.
    Used to flag high-liability or complex policies that require human overview.
    """
    def __init__(self, input_dim=384, hidden_dim=128):
        super(PolicyRiskScorer, self).__init__()
        
        self.network = nn.Sequential(
            nn.Linear(input_dim, hidden_dim),
            nn.LeakyReLU(0.2),
            nn.BatchNorm1d(hidden_dim),
            nn.Dropout(0.2),
            nn.Linear(hidden_dim, hidden_dim // 2),
            nn.LeakyReLU(0.2),
            nn.Linear(hidden_dim // 2, 1),
            nn.Sigmoid()  # Returns a score between 0 (Low Risk) and 1 (High Risk)
        )

    def forward(self, x):
        return self.network(x)
