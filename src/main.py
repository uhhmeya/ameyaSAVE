import json
import os
import socket
import sys
import time
import urllib.request
from contextlib import contextmanager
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
NUM_TEST_BATCHES = 20
SAMPLE_CHARS = 500

times = {"compute": 0, "talk": 0}

@contextmanager
def timed(name):
    start = time.perf_counter()
    yield
    times[name] += time.perf_counter() - start

def send(msg_type, msg):
    relay.sendall(f"{json.dumps([msg_type, id, msg])}\n".encode())

def load_text():
    send("group", "downloading shakespeare")
    with urllib.request.urlopen(DATA_URL) as response:
        return response.read().decode("utf-8")

def get_batch(data):
    starts = torch.randint(len(data) - SLICE_LEN - 1, (BATCH_SIZE,))
    batch = torch.stack([data[s : s + SLICE_LEN] for s in starts])
    targets = torch.stack([data[s + 1 : s + SLICE_LEN + 1] for s in starts])
    return batch, targets

@torch.no_grad()
def get_avg_loss(weights, data):
    total_loss = 0
    for _ in range(NUM_TEST_BATCHES):
        batch, targets = get_batch(data)
        loss = model.compute_loss(weights, batch, targets)
        total_loss += loss.item()
    return total_loss / NUM_TEST_BATCHES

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

    # train
    optimizer = model.make_optimizer(weights)
    for step in range(STEPS):

        with timed("compute"):
            batch, targets = get_batch(train_data)
            loss = model.compute_loss(weights, batch, targets)
            optimizer.zero_grad()
            loss.backward()

        with timed("talk"):
            for p in model.parameters(weights):
                dist.all_reduce(p.grad)
                p.grad /= num_nodes

        with timed("compute"):
            optimizer.step()

        if (step + 1) % 10 == 0:
            send("group", f"{step + 1} steps done")

    # test
    torch.manual_seed(0)
    train_loss = get_avg_loss(weights, train_data)
    val_loss = get_avg_loss(weights, val_data)
    text = model.generate(weights, decode, SAMPLE_CHARS).strip()

    outputs = [train_loss, val_loss, times["compute"], times["talk"], text]
    send("output", outputs)

    dist.destroy_process_group()

if __name__ == "__main__":
    main()
