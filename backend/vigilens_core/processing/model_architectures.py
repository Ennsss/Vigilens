# backend/vigilens_core/processing/model_architectures.py
import torch
import torch.nn as nn

# These classes are an EXACT REPLICA of the definitions in Cell 4
# of the provided transformer_shoplifting.ipynb file.

class ConvTemporalGraphical(nn.Module):
    def __init__(self, in_channels, out_channels, kernel_size, t_kernel_size=1, t_stride=1, t_padding=0, t_dilation=1, bias=True):
        super().__init__()
        self.kernel_size = kernel_size
        self.conv = nn.Conv2d(in_channels, out_channels * kernel_size, kernel_size=(t_kernel_size, 1), padding=(t_padding, 0), stride=(t_stride, 1), dilation=(t_dilation, 1), bias=bias)

    def forward(self, x, A):
        assert A.size(0) == self.kernel_size, f"Adjacency matrix partition size ({A.size(0)}) does not match GCN kernel size ({self.kernel_size})"
        x = self.conv(x)
        n, kc, t, v = x.size()
        x = x.view(n, self.kernel_size, kc // self.kernel_size, t, v)
        x = torch.einsum('nkctv,kvw->nctw', (x, A))
        return x.contiguous(), A

class st_gcn(nn.Module):
    def __init__(self, in_channels, out_channels, kernel_size, stride=1, residual=True):
        super().__init__()
        assert len(kernel_size) == 2 and kernel_size[0] % 2 == 1
        padding = ((kernel_size[0] - 1) // 2, 0)
        self.gcn = ConvTemporalGraphical(in_channels, out_channels, kernel_size[1])
        self.tcn = nn.Sequential(
            nn.BatchNorm2d(out_channels), 
            nn.ReLU(inplace=True), 
            nn.Conv2d(out_channels, out_channels, (kernel_size[0], 1), (stride, 1), padding), 
            nn.BatchNorm2d(out_channels)
        )
        if not residual: 
            self.residual = lambda x: 0
        elif in_channels == out_channels and stride == 1: 
            self.residual = lambda x: x
        else: 
            self.residual = nn.Sequential(
                nn.Conv2d(in_channels, out_channels, 1, (stride, 1)), 
                nn.BatchNorm2d(out_channels)
            )
        self.relu = nn.ReLU(inplace=True)

    def forward(self, x, A):
        res = self.residual(x)
        x, A = self.gcn(x, A)
        x = self.tcn(x) + res
        return self.relu(x), A

class GCAE(nn.Module):
    def __init__(self, in_channels, num_nodes, temporal_kernel_size):
        super(GCAE, self).__init__()
        graph_kernel_size = 1
        self.encoder_layer1 = st_gcn(in_channels, 16, (temporal_kernel_size, graph_kernel_size), residual=False)
        self.encoder_layer2 = st_gcn(16, 32, (temporal_kernel_size, graph_kernel_size))
        self.encoder_layer3 = st_gcn(32, 64, (temporal_kernel_size, graph_kernel_size))
        self.decoder_layer1 = st_gcn(64, 32, (temporal_kernel_size, graph_kernel_size))
        self.decoder_layer2 = st_gcn(32, 16, (temporal_kernel_size, graph_kernel_size))
        self.decoder_layer3 = st_gcn(16, in_channels, (temporal_kernel_size, graph_kernel_size), residual=False)
        self.encoder = nn.ModuleList([self.encoder_layer1, self.encoder_layer2, self.encoder_layer3])

    def forward(self, x, A):
        x1, _ = self.encoder_layer1(x, A)
        x2, _ = self.encoder_layer2(x1, A)
        tokens, _ = self.encoder_layer3(x2, A)
        x4, _ = self.decoder_layer1(tokens, A)
        x5, _ = self.decoder_layer2(x4, A)
        reconstructed_x, _ = self.decoder_layer3(x5, A)
        return reconstructed_x, tokens

class Shopformer(nn.Module):
    def __init__(self, token_embedding_dim, num_heads, num_layers, feedforward_dim):
        super(Shopformer, self).__init__()
        encoder_layer = nn.TransformerEncoderLayer(
            d_model=token_embedding_dim, 
            nhead=num_heads, 
            dim_feedforward=feedforward_dim, 
            batch_first=True, 
            activation='gelu'
        )
        self.transformer_encoder = nn.TransformerEncoder(encoder_layer, num_layers=num_layers)
        self.decoder = nn.Linear(token_embedding_dim, token_embedding_dim)

    def forward(self, tokens):
        # The reshape logic from the old file was more robust, let's use that
        n, c, t, v = tokens.size()
        tokens = tokens.permute(0, 2, 1, 3).contiguous().view(n, t, -1)
        return self.decoder(self.transformer_encoder(tokens))