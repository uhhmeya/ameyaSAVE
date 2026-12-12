import time
import torch
import torch.distributed as dist
import model


def get_batch(data, batch_size=32):
    starts = torch.randint(len(data) - model.CONTEXT_LEN - 1, (batch_size,))
    inputs = torch.stack([data[s : s + model.CONTEXT_LEN] for s in starts])
    targets = torch.stack([data[s + 1 : s + model.CONTEXT_LEN + 1] for s in starts])
    return inputs, targets

@torch.no_grad()
def get_loss(params, data, num_batches=20):
    losses = [model.compute_loss(params, *get_batch(data)).item() for _ in range(num_batches)]
    return sum(losses) / len(losses)


def print_progress(step, params, train_data, val_data, start_time):
    train_loss = get_loss(params, train_data)
    val_loss = get_loss(params, val_data)
    elapsed = time.time() - start_time
    print(f"step {step:5d} | train loss {train_loss:.3f} | val loss {val_loss:.3f} | {elapsed:.0f}s")


def average_gradients(params):
    world_size = dist.get_world_size()
    for t in model.parameters(params):
        dist.all_reduce(t.grad, op=dist.ReduceOp.SUM)
        t.grad /= world_size


def train(params, train_data, val_data, steps=3000, report_every=250):
    optimizer = model.make_optimizer(params)
    start_time = time.time()

    for step in range(steps):
        if step % report_every == 0 and dist.get_rank() == 0:
            print_progress(step, params, train_data, val_data, start_time)
        inputs, targets = get_batch(train_data)
        loss = model.compute_loss(params, inputs, targets)
        optimizer.zero_grad()
        loss.backward()
        average_gradients(params)
        optimizer.step()

    if dist.get_rank() == 0:
        print_progress(steps, params, train_data, val_data, start_time)


def main(seed=1337):

    dist.init_process_group(backend="gloo")
    rank = dist.get_rank()
    is_leader = rank == 0

    text = model.load_text()
    encode, decode, num_distinct_chars = model.make_tokenizer(text)
    data = torch.tensor(encode(text), dtype=torch.long)
    split = int(0.9 * len(data))
    train_data = data[:split]
    val_data = data[split:]

    torch.manual_seed(seed)
    params = model.init_params(num_distinct_chars)
    torch.manual_seed(seed + rank)

    if is_leader:
        num_weights = sum(t.numel() for t in model.parameters(params))
        print(f"{dist.get_world_size()} nodes, {num_distinct_chars} distinct characters, {num_weights:,} weights")
        print("\nsample BEFORE training (random garbage):")
        print(model.generate(params, decode, 200))
        print("\ntraining...")

    train(params, train_data, val_data)

    if is_leader:
        print("\nsample AFTER training:")
        print(model.generate(params, decode, 500))

    dist.destroy_process_group()


if __name__ == "__main__":
    main()
