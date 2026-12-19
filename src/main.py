import socket
import sys
import time
import torch
import torch.distributed as dist
import model

node_id = int(sys.argv[1])
num_nodes = 5
master = sys.argv[2]
connection = socket.create_connection(("127.0.0.1", 9999))

@torch.no_grad()
def get_loss(weights, data):
    num_batches = 20
    losses = [model.compute_loss(weights, *get_batch(data)).item() for _ in range(num_batches)]
    return sum(losses) / len(losses)
def get_batch(data):
    batch_size = 32
    starts = torch.randint(len(data) - model.CONTEXT_LEN - 1, (batch_size,))
    inputs = torch.stack([data[s : s + model.CONTEXT_LEN] for s in starts])
    targets = torch.stack([data[s + 1 : s + model.CONTEXT_LEN + 1] for s in starts])
    return inputs, targets
def train(weights, train_data):

    steps = 3000
    optimizer = model.make_optimizer(weights)

    for step in range(steps):
        inputs, targets = get_batch(train_data)
        loss = model.compute_loss(weights, inputs, targets)
        optimizer.zero_grad()
        loss.backward()
        for p in model.parameters(weights):
            dist.all_reduce(p.grad)
            p.grad /= num_nodes
        optimizer.step()

def main():

    dist.init_process_group("gloo", init_method=f"tcp://{master}:29500", rank=node_id, world_size=num_nodes)

    text = model.load_text()
    encode, decode, num_distinct_chars = model.make_tokenizer(text)
    data = torch.tensor(encode(text), dtype=torch.long)
    split = int(0.9 * len(data))
    train_data = data[:split]
    val_data = data[split:]

    torch.manual_seed(0)
    weights = model.init_weights(num_distinct_chars)
    torch.manual_seed(node_id)

    start = time.time()
    train(weights, train_data)
    elapsed = time.time() - start

    train_loss = get_loss(weights, train_data)
    val_loss = get_loss(weights, val_data)
    checksum = sum(p.sum().item() for p in model.parameters(weights))

    connection.sendall(f"node {node_id}: train loss {train_loss:.3f} | val loss {val_loss:.3f} | {elapsed:.0f}s | checksum {checksum:.6f}\n".encode())
    connection.sendall(f"{model.generate(weights, decode, 500)}\n".encode())

    dist.destroy_process_group()

if __name__ == "__main__":
    main()


