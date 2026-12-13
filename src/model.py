import os
import urllib.request

import torch
import torch.nn.functional as F

DATA_URL = "https://raw.githubusercontent.com/karpathy/char-rnn/master/data/tinyshakespeare/input.txt"
DATA_FILE = "input.txt"

CONTEXT_LEN = 64
EMBED_DIM = 128
NUM_HEADS = 4
NUM_LAYERS = 4
LEARNING_RATE = 3e-4


# data
def load_text():
    if not os.path.exists(DATA_FILE):
        print("downloading Shakespeare...")
        urllib.request.urlretrieve(DATA_URL, DATA_FILE)
    with open(DATA_FILE, encoding="utf-8") as f:
        return f.read()
def make_tokenizer(text):
    chars = sorted(set(text))
    char_to_id = {c: i for i, c in enumerate(chars)}

    def encode(s):
        return [char_to_id[c] for c in s]

    def decode(ids):
        return "".join(chars[i] for i in ids)

    return encode, decode, len(chars)


# weights
def init_weights(vocab_size):
    """Random starting weights. Same torch seed -> same weights on every node."""
    d = EMBED_DIM

    def weight(*shape):
        return (torch.randn(*shape) * 0.02).requires_grad_()

    def zeros(*shape):
        return torch.zeros(*shape).requires_grad_()

    def ones(*shape):
        return torch.ones(*shape).requires_grad_()

    def layer():
        return {
            "norm1_w": ones(d), "norm1_b": zeros(d),
            "qkv_w": weight(3 * d, d), "qkv_b": zeros(3 * d),
            "proj_w": weight(d, d), "proj_b": zeros(d),
            "norm2_w": ones(d), "norm2_b": zeros(d),
            "ff1_w": weight(4 * d, d), "ff1_b": zeros(4 * d),
            "ff2_w": weight(d, 4 * d), "ff2_b": zeros(d),
        }

    return {
        "char_emb": weight(vocab_size, d),
        "pos_emb": weight(CONTEXT_LEN, d),
        "layers": [layer() for _ in range(NUM_LAYERS)],
        "final_norm_w": ones(d), "final_norm_b": zeros(d),
        "out_w": weight(vocab_size, d), "out_b": zeros(vocab_size),
    }
def parameters(weights):
    """Every weight tensor in one flat list, always in the same order."""
    tensors = [weights["char_emb"], weights["pos_emb"]]
    for layer in weights["layers"]:
        tensors.extend(layer.values())
    tensors += [weights["final_norm_w"], weights["final_norm_b"], weights["out_w"], weights["out_b"]]
    return tensors


# model
def attention(x, p):
    """Each position gathers information from itself and earlier positions."""
    batch, length, d = x.shape
    q, k, v = F.linear(x, p["qkv_w"], p["qkv_b"]).split(d, dim=-1)
    q, k, v = (t.view(batch, length, NUM_HEADS, d // NUM_HEADS).transpose(1, 2) for t in (q, k, v))
    out = F.scaled_dot_product_attention(q, k, v, is_causal=True)  # causal = no peeking ahead
    out = out.transpose(1, 2).reshape(batch, length, d)
    return F.linear(out, p["proj_w"], p["proj_b"])
def feed_forward(x, p):
    return F.linear(F.gelu(F.linear(x, p["ff1_w"], p["ff1_b"])), p["ff2_w"], p["ff2_b"])
def forward(weights, ids):
    """ids (batch, length) -> scores (batch, length, vocab_size) for the next character."""
    length = ids.shape[1]
    x = F.embedding(ids, weights["char_emb"]) + weights["pos_emb"][:length]
    for p in weights["layers"]:
        x = x + attention(F.layer_norm(x, (EMBED_DIM,), p["norm1_w"], p["norm1_b"]), p)
        x = x + feed_forward(F.layer_norm(x, (EMBED_DIM,), p["norm2_w"], p["norm2_b"]), p)
    x = F.layer_norm(x, (EMBED_DIM,), weights["final_norm_w"], weights["final_norm_b"])
    return F.linear(x, weights["out_w"], weights["out_b"])
def compute_loss(weights, inputs, targets):
    scores = forward(weights, inputs)
    return F.cross_entropy(scores.flatten(0, 1), targets.flatten())
def make_optimizer(weights):
    return torch.optim.AdamW(parameters(weights), lr=LEARNING_RATE)
@torch.no_grad()
def generate(weights, decode, num_chars):
    ids = torch.zeros((1, 1), dtype=torch.long)  # start from character 0, a newline
    for _ in range(num_chars):
        scores = forward(weights, ids[:, -CONTEXT_LEN:])
        probs = F.softmax(scores[:, -1, :], dim=-1)
        next_id = torch.multinomial(probs, num_samples=1)
        ids = torch.cat([ids, next_id], dim=1)
    return decode(ids[0].tolist())
