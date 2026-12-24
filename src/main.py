import os
import socket
import sys
import time
import urllib.request
import torch
import torch.distributed as dist
import model

id = int(sys.argv[1])
num_nodes = 5
leader = sys.argv[2]
relay = socket.create_connection(("127.0.0.1", 9999))

DATA_URL = "https://raw.githubusercontent.com/karpathy/char-rnn/master/data/tinyshakespeare/input.txt"
DATA_FILE = "input.txt"

SLICE_LEN = model.CONTEXT_LEN
BATCH_SIZE = 32
STEPS = 200
EVAL_BATCHES = 20
SAMPLE_CHARS = 500


def pr(msg):
    for line in msg.strip().splitlines():
        relay.sendall(f"{id} ~ {line}\n".encode())


def sr(msg):
    relay.sendall(f"sr ~ {msg}\n".encode())


def load_text():
    sr("downloading shakespeare")
    with urllib.request.urlopen(DATA_URL) as response:
        return response.read().decode("utf-8")


def get_batch(data):
    starts = torch.randint(len(data) - SLICE_LEN - 1, (BATCH_SIZE,))
    batch = torch.stack([data[s : s + SLICE_LEN] for s in starts])
    targets = torch.stack([data[s + 1 : s + SLICE_LEN + 1] for s in starts])
    return batch, targets


@torch.no_grad()
def get_loss(weights, data):
    losses = [model.compute_loss(weights, *get_batch(data)).item() for _ in range(EVAL_BATCHES)]
    return sum(losses) / len(losses)

def main():
    dist.init_process_group("gloo", init_method=f"tcp://{leader}:29500", rank=id, world_size=num_nodes)

    text = load_text()
    encode, decode, num_chars = model.make_tokenizer(text)
    data = torch.tensor(encode(text), dtype=torch.long)
    spl = int(0.9 * len(data))
    train_data = data[:spl]
    val_data = data[spl:]

    torch.manual_seed(0)
    weights = model.init_weights(num_chars)
    torch.manual_seed(id)

    start = time.time()

    # train
    optimizer = model.make_optimizer(weights)
    for step in range(STEPS):
        batch, targets = get_batch(train_data)
        loss = model.compute_loss(weights, batch, targets)
        optimizer.zero_grad()
        loss.backward()
        for p in model.parameters(weights):
            dist.all_reduce(p.grad)
            p.grad /= num_nodes
        optimizer.step()
        if (step + 1) % 10 == 0:
            sr(f"{step + 1} steps done")

    elapsed = time.time() - start

    # test
    train_loss = get_loss(weights, train_data)
    val_loss = get_loss(weights, val_data)
    checksum = sum(p.sum().item() for p in model.parameters(weights))

    pr(f"train loss = {train_loss:.3f}")
    pr(f"val loss = {val_loss:.3f}")
    pr(f"time = {elapsed:.0f}s")
    pr(f"checksum = {checksum:.6f}")

    sample_text = model.generate(weights, decode, SAMPLE_CHARS)
    pr(sample_text)

    dist.destroy_process_group()


if __name__ == "__main__":
    main()
