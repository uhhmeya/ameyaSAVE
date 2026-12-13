import json
import socket
import threading
import time

PORT = 9999
COLORS = ["\033[36m", "\033[33m", "\033[35m", "\033[32m", "\033[34m", "\033[31m"]


def show(who, text, color):
    print(f"{time.strftime('%H:%M:%S')} {color}[{who}]\033[0m {text}", flush=True)


def show_dooby(text):
    show("dooby", text, "\033[1m")


def read_node(connection):
    for line in connection.makefile():
        message = json.loads(line)
        show(f"node {message['node']}", message["msg"], COLORS[message["node"] % len(COLORS)])


def accept_nodes(listener):
    while True:
        connection, _ = listener.accept()
        threading.Thread(target=read_node, args=(connection,), daemon=True).start()


def start():
    listener = socket.create_server(("127.0.0.1", PORT))
    threading.Thread(target=accept_nodes, args=(listener,), daemon=True).start()
    show_dooby(f"server listening on localhost:{PORT}")


if __name__ == "__main__":
    start()
    while True:
        time.sleep(1)
