import json
import random
import socket
import threading
from collections import Counter

PORT = 9999
NUM_NODES = 5
MAX_LOSS_GAP = 0.05
MAX_TIME_GAP = 2  # seconds

counts = Counter()
outputs = {}
lock = threading.Lock()

def handle_group_msg(msg):
    counts[msg] += 1
    if counts[msg] % NUM_NODES == 0:
        print(msg, flush=True)

def gap(values):
    return max(values) - min(values)

def close_enough():
    train_losses, val_losses, compute_times, talk_times, _ = zip(*outputs.values())
    return (
        gap(train_losses) < MAX_LOSS_GAP
        and gap(val_losses) < MAX_LOSS_GAP
        and gap(compute_times) < MAX_TIME_GAP
        and gap(talk_times) < MAX_TIME_GAP
    )

def print_output(output, prefix=""):
    train_loss, val_loss, compute_time, talk_time, text = output
    print(f"{prefix}train loss ~ {train_loss:.3f}")
    print(f"{prefix}val loss ~ {val_loss:.3f}")
    print(f"{prefix}compute time ~ {compute_time:.1f}s")
    print(f"{prefix}talk time ~ {talk_time:.1f}s")
    print(f"{prefix}output ~ {text}", flush=True)

def handle_output_msg(id, msg):
    outputs[id] = msg
    if len(outputs) < NUM_NODES:
        return
    if close_enough():
        print_output(random.choice(list(outputs.values())))
    else:
        for id in sorted(outputs):
            print_output(outputs[id], prefix=f"{id} ~ ")
    outputs.clear()

def read(connection):
    for line in connection.makefile():
        msg_type, id, msg = json.loads(line)
        with lock:
            if msg_type == "group":
                handle_group_msg(msg)
            if msg_type == "output":
                handle_output_msg(id, msg)
            if msg_type == "dir":
                print(f"{id} ~ {msg}", flush=True)

def accept(listener):
    while True:
        connection, _ = listener.accept()
        threading.Thread(target=read, args=(connection,), daemon=True).start()

def start():
    listener = socket.create_server(("127.0.0.1", PORT))
    threading.Thread(target=accept, args=(listener,), daemon=True).start()
