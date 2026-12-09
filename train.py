"""
Step 1: train a tiny character-level GPT on Shakespeare.
One process, CPU only, no checkpointing yet (that's step 2).

Run:  python train.py
"""
import os
import time
import urllib.request

import torch
import torch.nn as nn
import torch.nn.functional as F

# ----------------------------------------------------------------------------
# Settings
# ----------------------------------------------------------------------------
SEED = 1337
BATCH_SIZE = 32      # how many text snippets per training step
BLOCK_SIZE = 64      # how many characters the model sees at once
N_EMBD = 128         # size of the vector that represents each character
N_HEAD = 4           # attention heads per layer
N_LAYER = 4          # number of transformer layers
LR = 3e-4            # learning rate: how big each nudge to the weights is
MAX_STEPS = 3000
EVAL_EVERY = 250
DATA_URL = "https://raw.githubusercontent.com/karpathy/char-rnn/master/data/tinyshakespeare/input.txt"

torch.manual_seed(SEED)  # makes the "random" numbers repeatable

# ----------------------------------------------------------------------------
# Data: turn text into numbers
# ----------------------------------------------------------------------------
if not os.path.exists("input.txt"):
    print("downloading Shakespeare...")
    urllib.request.urlretrieve(DATA_URL, "input.txt")

with open("input.txt", encoding="utf-8") as f:
    text = f.read()

chars = sorted(set(text))                 # every distinct character
vocab_size = len(chars)
stoi = {c: i for i, c in enumerate(chars)}  # char -> number
itos = {i: c for c, i in stoi.items()}      # number -> char

def encode(s):
    return [stoi[c] for c in s]

def decode(ids):
    return "".join(itos[i] for i in ids)

# A tensor is PyTorch's array type. This one holds the whole book as numbers.
data = torch.tensor(encode(text), dtype=torch.long)
split = int(0.9 * len(data))
train_data, val_data = data[:split], data[split:]  # 90% train, 10% held out

def get_batch(which):
    """Pick BATCH_SIZE random snippets. x = input chars, y = the next char at each position."""
    src = train_data if which == "train" else val_data
    starts = torch.randint(len(src) - BLOCK_SIZE - 1, (BATCH_SIZE,))
    x = torch.stack([src[s : s + BLOCK_SIZE] for s in starts])
    y = torch.stack([src[s + 1 : s + BLOCK_SIZE + 1] for s in starts])
    return x, y

# ----------------------------------------------------------------------------
# Model: a small GPT built from PyTorch's ready-made transformer layers
# ----------------------------------------------------------------------------
class TinyGPT(nn.Module):
    def __init__(self):
        super().__init__()
        self.tok_emb = nn.Embedding(vocab_size, N_EMBD)   # char id -> vector
        self.pos_emb = nn.Embedding(BLOCK_SIZE, N_EMBD)   # position -> vector
        layer = nn.TransformerEncoderLayer(
            d_model=N_EMBD,
            nhead=N_HEAD,
            dim_feedforward=4 * N_EMBD,
            dropout=0.0,
            batch_first=True,
            norm_first=True,
        )
        self.blocks = nn.TransformerEncoder(layer, num_layers=N_LAYER, enable_nested_tensor=False)
        self.ln_f = nn.LayerNorm(N_EMBD)
        self.head = nn.Linear(N_EMBD, vocab_size)          # vector -> score per char

    def forward(self, idx):
        B, T = idx.shape
        pos = torch.arange(T, device=idx.device)
        x = self.tok_emb(idx) + self.pos_emb(pos)
        # Causal mask: position i may only look at positions <= i (no peeking ahead).
        mask = torch.triu(torch.full((T, T), float("-inf"), device=idx.device), diagonal=1)
        x = self.blocks(x, mask=mask)
        return self.head(self.ln_f(x))                     # shape: (B, T, vocab_size)

def compute_loss(model, x, y):
    logits = model(x)
    return F.cross_entropy(logits.reshape(-1, vocab_size), y.reshape(-1))

@torch.no_grad()  # no gradients needed when we're only measuring
def estimate_loss(model):
    model.eval()
    out = {}
    for which in ("train", "val"):
        losses = [compute_loss(model, *get_batch(which)).item() for _ in range(20)]
        out[which] = sum(losses) / len(losses)
    model.train()
    return out

@torch.no_grad()
def generate(model, n_new):
    model.eval()
    idx = torch.zeros((1, 1), dtype=torch.long)  # start from character 0
    for _ in range(n_new):
        logits = model(idx[:, -BLOCK_SIZE:])
        probs = F.softmax(logits[:, -1, :], dim=-1)   # scores -> probabilities
        nxt = torch.multinomial(probs, num_samples=1)  # sample the next char
        idx = torch.cat([idx, nxt], dim=1)
    model.train()
    return decode(idx[0].tolist())

# ----------------------------------------------------------------------------
# Training loop: the six steps from our chat
# ----------------------------------------------------------------------------
model = TinyGPT()
optimizer = torch.optim.AdamW(model.parameters(), lr=LR)
n_params = sum(p.numel() for p in model.parameters())
print(f"vocab size {vocab_size}, model has {n_params:,} weights")

print("\nsample BEFORE training (random garbage):")
print(generate(model, 200))
print()

t0 = time.time()
for step in range(MAX_STEPS + 1):
    if step % EVAL_EVERY == 0:
        losses = estimate_loss(model)
        print(f"step {step:5d} | train loss {losses['train']:.3f} | "
              f"val loss {losses['val']:.3f} | {time.time() - t0:.0f}s")
    if step == MAX_STEPS:
        break

    x, y = get_batch("train")              # 1. grab a batch
    loss = compute_loss(model, x, y)       # 2-3. predict and measure how wrong
    optimizer.zero_grad(set_to_none=True)  #      clear last step's gradients
    loss.backward()                        # 4. work out which way to nudge each weight
    optimizer.step()                       # 5. nudge them (Adam updates its own state too)

print("\nsample AFTER training:")
print(generate(model, 500))
