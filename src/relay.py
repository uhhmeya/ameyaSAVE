import json
import random
import socket
import threading
from collections import Counter

PORT = 9999
NUM_NODES = 5
MAX_LOSS_GAP = 0.05

counts = Counter()
outputs = {}
lock = threading.Lock()

def handle_group_msg(msg):
    counts[msg] += 1
    if counts[msg] % NUM_NODES == 0:
        print(msg, flush=True)

def handle_output_msg(id, msg):
    outputs[id] = msg
    if len(outputs) == NUM_NODES:
        trains = [train for train, val, text in outputs.values()]
        vals = [val for train, val, text in outputs.values()]
        is_same = max(trains) - min(trains) < MAX_LOSS_GAP and max(vals) - min(vals) < MAX_LOSS_GAP
        if is_same:
            train, val, text = random.choice(list(outputs.values()))
            print(f"train loss ~ {train:.3f}\nval loss ~ {val:.3f}\noutput ~ {text}", flush=True)
        else:
            for id in sorted(outputs):
                train, val, text = outputs[id]
                print(f"{id} ~ train loss ~ {train:.3f}\n{id} ~ val loss ~ {val:.3f}\n{id} ~ output ~ {text}", flush=True)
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
