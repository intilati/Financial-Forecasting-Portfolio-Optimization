"""V2 neural encoders trained on sequences of twelve published monthly observations."""

import torch
from torch import nn
from sklearn.preprocessing import StandardScaler
from .book import H


class Causal(nn.Module):
    def __init__(self, width, dilation):
        super().__init__()
        self.conv = nn.Conv1d(width, width, 3, dilation=dilation)
        self.pad = 2 * dilation
        self.norm = nn.LayerNorm(width)

    def forward(self, x):
        z = self.conv(nn.functional.pad(x.transpose(1, 2), (self.pad, 0)))
        return self.norm(x + nn.functional.gelu(z.transpose(1, 2)))


class Temporal(nn.Module):
    def __init__(self, n, variant, width=16):
        super().__init__()
        self.input = nn.Linear(n, width)
        self.body = (
            nn.Sequential(*(Causal(width, k) for k in [1, 2, 4, 8]))
            if variant == "tcn"
            else Fusion(n, width)
        )
        self.output = nn.Linear(width, len(H))
        self.variant = variant
        if variant != "tcn":
            self.input = nn.Identity()

    def forward(self, x):
        z = self.body(self.input(x))
        return self.output(z[:, -1])


class Fusion(nn.Module):
    """Compact TFT-inspired encoder. No known-future covariates or decoder."""

    def __init__(self, n, width):
        super().__init__()
        self.select = nn.Linear(n, n)
        self.proj = nn.Linear(n, width)
        self.local = nn.LSTM(width, width, batch_first=True)
        self.attn = nn.MultiheadAttention(width, 2, batch_first=True)
        self.gate = nn.Sequential(nn.Linear(width, 2 * width), nn.GLU())
        self.norm = nn.LayerNorm(width)

    def forward(self, x):
        z = self.proj(x * (x.shape[-1] * self.select(x).softmax(-1)))
        hidden = self.local(z)[0]
        # Last query attends only to inputs at or before the decision.
        a, _ = self.attn(hidden[:, -1:], hidden, hidden, need_weights=False)
        return self.norm(hidden[:, -1:] + self.gate(a) + z[:, -1:])


def neural(x, b, y, name, seed):
    torch.set_num_threads(1)
    torch.manual_seed(seed)
    torch.use_deterministic_algorithms(True)
    scale = StandardScaler().fit(x.reshape(-1, x.shape[-1]))

    def encode(a):
        return torch.tensor(
            scale.transform(a.reshape(-1, a.shape[-1])).reshape(a.shape),
            dtype=torch.float32,
        )

    X, B = encode(x), encode(b)
    Y = torch.tensor(y, dtype=torch.float32)
    net = Temporal(x.shape[-1], name)
    opt = torch.optim.AdamW(net.parameters(), lr=0.002, weight_decay=0.02)
    for _ in range(2):
        for i in range(0, len(X), 320):
            loss = (net(X[i : i + 320]) - Y[i : i + 320]).square().mean()
            opt.zero_grad()
            loss.backward()
            nn.utils.clip_grad_norm_(net.parameters(), 1)
            opt.step()
    with torch.inference_mode():
        return net.eval()(B).numpy()
