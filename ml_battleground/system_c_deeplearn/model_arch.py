"""
GRU-Attention architecture for System C: "The Neural Net".
Input: 200 bars x 16 features x 2 timeframes (15m and 1h)
Output: entry_prob (sigmoid), tp_dist (linear, min 0.5 ATR), sl_dist (linear, min 0.5 ATR)

Architecture:
  - GRU(128, 2 layers, dropout=0.3) per timeframe
  - Multi-Head Self-Attention (4 heads) on concatenated hidden states
  - 3 output heads: entry probability, TP distance, SL distance
"""
try:
    import torch
    import torch.nn as nn
    TORCH_AVAILABLE = True
except ImportError:
    TORCH_AVAILABLE = False
    # Provide stub so the module can be imported without PyTorch
    class _StubModule:
        pass
    class nn:  # type: ignore[no-redef]
        Module = _StubModule


class GRUAttentionModel(nn.Module):
    """
    Dual-timeframe GRU with multi-head self-attention and 3 output heads.

    Parameters
    ----------
    input_size : int
        Number of features per bar (default 16).
    hidden_size : int
        GRU hidden dimension (default 128).
    num_layers : int
        Number of stacked GRU layers (default 2).
    n_heads : int
        Number of attention heads (default 4).
    dropout : float
        Dropout rate (default 0.3).
    """

    def __init__(
        self,
        input_size: int = 16,
        hidden_size: int = 128,
        num_layers: int = 2,
        n_heads: int = 4,
        dropout: float = 0.3,
    ):
        if not TORCH_AVAILABLE:
            raise ImportError(
                "PyTorch is required for System C. Install with: pip install torch>=2.1.0"
            )

        super().__init__()

        self.input_size = input_size
        self.hidden_size = hidden_size
        self.num_layers = num_layers
        self.n_heads = n_heads

        # GRU encoder for 15-minute timeframe
        self.gru_15m = nn.GRU(
            input_size,
            hidden_size,
            num_layers,
            batch_first=True,
            dropout=dropout if num_layers > 1 else 0.0,
        )

        # GRU encoder for 1-hour timeframe
        self.gru_1h = nn.GRU(
            input_size,
            hidden_size,
            num_layers,
            batch_first=True,
            dropout=dropout if num_layers > 1 else 0.0,
        )

        # Multi-head self-attention on concatenated hidden states
        self.attention = nn.MultiheadAttention(
            embed_dim=hidden_size * 2,
            num_heads=n_heads,
            dropout=dropout,
            batch_first=True,
        )
        self.layer_norm = nn.LayerNorm(hidden_size * 2)

        # Shared trunk after attention
        self.fc = nn.Sequential(
            nn.Linear(hidden_size * 2, 64),
            nn.ReLU(),
            nn.Dropout(dropout),
        )

        # Output heads
        self.head_entry = nn.Linear(64, 1)   # sigmoid -> entry probability
        self.head_tp = nn.Linear(64, 1)      # linear -> TP distance in ATR units
        self.head_sl = nn.Linear(64, 1)      # linear -> SL distance in ATR units

    def forward(self, x_15m, x_1h):
        """
        Forward pass through dual-timeframe GRU-Attention.

        Parameters
        ----------
        x_15m : torch.Tensor
            Shape (batch, seq_len, input_size) -- 200 bars of 15m data.
        x_1h : torch.Tensor
            Shape (batch, seq_len, input_size) -- 200 bars of 1h data.

        Returns
        -------
        entry_prob : torch.Tensor
            Shape (batch,) -- probability of a valid entry (0 to 1).
        tp_dist : torch.Tensor
            Shape (batch,) -- take-profit distance in ATR units (min 0.5).
        sl_dist : torch.Tensor
            Shape (batch,) -- stop-loss distance in ATR units (min 0.5).
        attn_weights : torch.Tensor
            Attention weight matrix for diagnostics.
        """
        # Encode each timeframe through its GRU
        out_15m, _ = self.gru_15m(x_15m)   # (batch, seq, hidden)
        out_1h, _ = self.gru_1h(x_1h)      # (batch, seq, hidden)

        # Take last hidden state from each sequence
        h_15m = out_15m[:, -1, :]   # (batch, hidden)
        h_1h = out_1h[:, -1, :]     # (batch, hidden)

        # Concatenate timeframe representations
        combined = torch.cat([h_15m, h_1h], dim=-1)  # (batch, hidden*2)
        combined = combined.unsqueeze(1)  # (batch, 1, hidden*2) for attention

        # Self-attention with residual connection + layer norm
        attn_out, attn_weights = self.attention(combined, combined, combined)
        combined = self.layer_norm(combined + attn_out)
        combined = combined.squeeze(1)  # (batch, hidden*2)

        # Shared feature extraction trunk
        features = self.fc(combined)

        # Three output heads
        entry_prob = torch.sigmoid(self.head_entry(features))
        tp_dist = torch.relu(self.head_tp(features)) + 0.5   # minimum 0.5 ATR
        sl_dist = torch.relu(self.head_sl(features)) + 0.5   # minimum 0.5 ATR

        return (
            entry_prob.squeeze(-1),
            tp_dist.squeeze(-1),
            sl_dist.squeeze(-1),
            attn_weights,
        )


def build_model(device: str = "cpu", **kwargs) -> "GRUAttentionModel":
    """
    Factory function to create and initialize the model.

    Parameters
    ----------
    device : str
        Target device ("cpu" or "cuda").
    **kwargs
        Passed to GRUAttentionModel constructor.

    Returns
    -------
    GRUAttentionModel on the specified device.
    """
    if not TORCH_AVAILABLE:
        raise ImportError(
            "PyTorch is required for System C. Install with: pip install torch>=2.1.0"
        )

    model = GRUAttentionModel(**kwargs)
    model = model.to(device)
    return model


def count_parameters(model) -> int:
    """Count total trainable parameters."""
    return sum(p.numel() for p in model.parameters() if p.requires_grad)
