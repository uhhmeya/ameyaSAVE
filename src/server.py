import socket
import threading
import time

PORT = 9999

def read_node(connection):
    for line in connection.makefile():
        print(line, end="", flush=True)

def accept_nodes(listener):
    while True:
        connection, _ = listener.accept()
        threading.Thread(target=read_node, args=(connection,), daemon=True).start()

def start():
    listener = socket.create_server(("127.0.0.1", PORT))
    threading.Thread(target=accept_nodes, args=(listener,), daemon=True).start()


if __name__ == "__main__":
    start()
    while True:
        time.sleep(1)