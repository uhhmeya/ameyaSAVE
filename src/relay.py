import socket
import threading
import time
from collections import Counter

PORT = 9999
NUM_NODES = 5

counts = Counter()
lock = threading.Lock()

def pr(line):
    print(line, end="", flush=True)

def sr(msg):
    with lock:
        counts[msg] += 1
        if counts[msg] == NUM_NODES:
            pr(msg)

def read(connection):
    for line in connection.makefile():
        if line.startswith("sr ~ "):
            sr(line.removeprefix("sr ~ "))
        else:
            pr(line)

def accept(listener):
    while True:
        connection, _ = listener.accept()
        threading.Thread(target=read, args=(connection,), daemon=True).start()

def start():
    listener = socket.create_server(("127.0.0.1", PORT))
    threading.Thread(target=accept, args=(listener,), daemon=True).start()

if __name__ == "__main__":
    start()
    while True:
        time.sleep(1)