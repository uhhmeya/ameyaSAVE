import time

import torch

import model

BATCH_SIZE = 32
TRAIN_STEPS = 3000
REPORT_EVERY = 250
SEED = 1337


def get_batch(data):
    starts = torch.randint(len(data) - model.CONTEXT_LEN - 1, (BATCH_SIZE,))
    inputs = torch.stack([data[s : s + model.CONTEXT_LEN] for s in starts])
    targets = torch.stack([data[s + 1 : s + model.CONTEXT_LEN + 1] for s in starts])
    return inputs, targets

@torch.no_grad()
def average_loss(params, data, num_batches=20):
    losses = [model.compute_loss(params, *get_batch(data)).item() for _ in range(num_batches)]
    return sum(losses) / len(losses)


def print_progress(step, params, train_data, val_data, start_time):
    train_loss = average_loss(params, train_data)
    val_loss = average_loss(params, val_data)
    elapsed = time.time() - start_time
    print(f"step {step:5d} | train loss {train_loss:.3f} | val loss {val_loss:.3f} | {elapsed:.0f}s")


def train(params, train_data, val_data):
    optimizer = model.make_optimizer(params)
    start_time = time.time()

    for step in range(TRAIN_STEPS):
        if step % REPORT_EVERY == 0:
            print_progress(step, params, train_data, val_data, start_time)

        inputs, targets = get_batch(train_data)            # 1. grab random chunks of text
        loss = model.compute_loss(params, inputs, targets)  # 2. guess the next chars, measure how wrong
        optimizer.zero_grad()                              # 3. clear the previous step's gradients
        loss.backward()                                    # 4. work out which way to nudge each weight
        # (distributed: average the gradients across all nodes here)
        optimizer.step()                                   # 5. nudge them

    print_progress(TRAIN_STEPS, params, train_data, val_data, start_time)


def main():
    torch.manual_seed(SEED)

    text = model.load_text()
    encode, decode, vocab_size = model.make_tokenizer(text)
    data = torch.tensor(encode(text), dtype=torch.long)
    split = int(0.9 * len(data))
    train_data = data[:split]  # 90%: the model learns from this
    val_data = data[split:]    # 10%: never trained on, to check it isn't just memorizing

    params = model.init_params(vocab_size)
    num_weights = sum(t.numel() for t in model.parameters(params))
    print(f"{vocab_size} distinct characters, model has {num_weights:,} weights")

    print("\nsample BEFORE training (random garbage):")
    print(model.generate(params, decode, 200))

    print("\ntraining...")
    train(params, train_data, val_data)

    print("\nsample AFTER training:")
    print(model.generate(params, decode, 500))


if __name__ == "__main__":
    main()
