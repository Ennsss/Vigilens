# backend/vigilens_core/processing/anomaly_detector.py
import torch
import torch.nn as nn
import numpy as np
import os
from config import BASE_DIR
from .model_architectures import GCAE, Shopformer

class Config:
    DEVICE = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    SEG_LEN = 12
    GCAE_IN_CHANNELS = 2
    GCAE_NUM_NODES = 17
    GCAE_TEMPORAL_KERNEL = 9
    GCAE_CHECKPOINT = os.path.join(BASE_DIR, 'models', 'gcae_tokenizer_v2.pth')
    GCAE_OUTPUT_CHANNELS = 64
    TOKEN_EMBEDDING_DIM = GCAE_OUTPUT_CHANNELS * GCAE_NUM_NODES
    TRANSFORMER_LAYERS = 4
    TRANSFORMER_HEADS = 4
    TRANSFORMER_FF_DIM = 128
    TRANSFORMER_CHECKPOINT = os.path.join(BASE_DIR, 'models', 'shopformer_v2.pth')
    ANOMALY_THRESHOLD = 0.015 

class AnomalyDetector:
    def __init__(self):
        self.config = Config()
        self.device = self.config.DEVICE
        print(f"AnomalyDetector using device: {self.device}")

        print("Loading GCAE Tokenizer model...")
        self.gcae = GCAE(self.config.GCAE_IN_CHANNELS, self.config.GCAE_NUM_NODES, self.config.GCAE_TEMPORAL_KERNEL)
        self.gcae.load_state_dict(torch.load(self.config.GCAE_CHECKPOINT, map_location=self.device))
        self.gcae.to(self.device).eval()
        self.gcae_encoder = self.gcae.encoder.eval()
        print("GCAE model loaded successfully.")

        print("Loading Shopformer Transformer model...")
        # --- THIS IS THE FINAL FIX ---
        # Use explicit keyword arguments that match the Shopformer class definition
        self.shopformer = Shopformer(
            token_embedding_dim=self.config.TOKEN_EMBEDDING_DIM,
            num_heads=self.config.TRANSFORMER_HEADS,
            num_layers=self.config.TRANSFORMER_LAYERS,
            feedforward_dim=self.config.TRANSFORMER_FF_DIM 
        )
        self.shopformer.load_state_dict(torch.load(self.config.TRANSFORMER_CHECKPOINT, map_location=self.device))
        self.shopformer.to(self.device).eval()
        print("Shopformer model loaded successfully.")

        self.loss_fn = nn.MSELoss()
        self.pose_sequence = []
        self.A_tensor = self._build_adjacency_matrix()

    def _build_adjacency_matrix(self):
        A = np.zeros((self.config.GCAE_NUM_NODES, self.config.GCAE_NUM_NODES))
        for i in range(self.config.GCAE_NUM_NODES): A[i, i] = 1
        skeleton_edges = [(0, 1), (0, 2), (1, 3), (2, 4), (5, 6), (5, 7), (7, 9), (6, 8), (8, 10), (11, 12), (5, 11), (6, 12), (11, 13), (13, 15), (12, 14), (14, 16)]
        for i, j in skeleton_edges: A[i, j] = A[j, i] = 1
        return torch.from_numpy(A).float().unsqueeze(0).to(self.device)

    def predict(self, keypoints):
        if keypoints is None: return False
        self.pose_sequence.append(keypoints)
        if len(self.pose_sequence) < self.config.SEG_LEN: return False
        if len(self.pose_sequence) > self.config.SEG_LEN: self.pose_sequence.pop(0)

        with torch.no_grad():
            input_array = np.stack(self.pose_sequence, axis=0)
            input_array = np.transpose(input_array, (2, 0, 1))
            input_tensor = torch.from_numpy(input_array).unsqueeze(0).float().to(self.device)
            tokens = input_tensor
            for layer in self.gcae_encoder:
                tokens, _ = layer(tokens, self.A_tensor)
            
            reconstructed_tokens = self.shopformer(tokens)
            
            # Reshape original tokens to match reconstructed for loss calculation
            n, c, t, v = tokens.size()
            tokens_for_loss = tokens.permute(0, 2, 1, 3).contiguous().view(n, t, -1)

            error = self.loss_fn(reconstructed_tokens, tokens_for_loss)
            anomaly_score = error.item()
            
            if anomaly_score > self.config.ANOMALY_THRESHOLD:
                print(f"!!! REAL ANOMALY DETECTED !!! Score: {anomaly_score:.4f}")
                self.pose_sequence.clear()
                return True
        return False