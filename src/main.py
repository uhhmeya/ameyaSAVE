import socket
import sys
import time
import torch
import torch.distributed as dist
import model

id = int(sys.argv[1])
num_nodes = 5
leader = sys.argv[2]
relay = socket.create_connection(("127.0.0.1", 9999))

SLICE_LEN = model.CONTEXT_LEN
BATCH_SIZE = 32
STEPS = 3000
EVAL_BATCHES = 20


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

    text = model.load_text()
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

    elapsed = time.time() - start

    train_loss = get_loss(weights, train_data)
    val_loss = get_loss(weights, val_data)
    checksum = sum(p.sum().item() for p in model.parameters(weights))

    relay.sendall(f"node {id}: train loss {train_loss:.3f} | val loss {val_loss:.3f} | {elapsed:.0f}s | checksum {checksum:.6f}\n".encode())
    relay.sendall(f"{model.generate(weights, decode, 500)}\n".encode())

    dist.destroy_process_group()


if __name__ == "__main__":
    main()
