"""
server.py - runs on YOUR LAPTOP and prints every message the EC2s send, all in one terminal.

dooby.py starts this for you. You can also run it by itself for local testing:

    terminal 1:  python3 server.py
    terminal 2:  python3 src/main.py 0        (pretends to be node 0)

Each EC2 sends one line of JSON per message, like:
    {"node": 3, "msg": "step 500/3000 | loss 2.41"}
"""

import json
import socketserver
import threading
import time

PORT = 9999

RESET = "\033[0m"
BOLD = "\033[1m"
NODE_COLORS = ["\033[36m", "\033[33m", "\033[35m", "\033[32m", "\033[34m", "\033[31m"]  # cyan yellow magenta green blue red

print_lock = threading.Lock()  # stops two nodes from printing on top of each other


def show(who, text, color=""):
    """Print a message with a timestamp and a colored [who] tag on every line."""
    stamp = time.strftime("%H:%M:%S")
    with print_lock:
        for line in str(text).splitlines() or [""]:
            print(f"{stamp} {color}[{who}]{RESET} {line}", flush=True)


def show_node(node_id, text):
    color = NODE_COLORS[node_id % len(NODE_COLORS)] if isinstance(node_id, int) else ""
    show(f"node {node_id}", text, color)


def show_dooby(text):
    """dooby.py uses this for its own status lines so everything looks the same."""
    show("dooby", text, BOLD)


class OneNodeConnection(socketserver.StreamRequestHandler):
    """Runs once per EC2 connection, in its own thread. Reads lines until the node hangs up."""

    def handle(self):
        node_id = "?"
        for raw_line in self.rfile:
            try:
                message = json.loads(raw_line)
                node_id = message["node"]
                show_node(node_id, message["msg"])
            except (ValueError, KeyError):
                show_node(node_id, f"(unreadable message) {raw_line!r}")
        show_dooby(f"node {node_id} disconnected from server")


class Server(socketserver.ThreadingTCPServer):
    allow_reuse_address = True  # lets you re-run right away without "address already in use"
    daemon_threads = True       # connection threads die when the program exits


def start():
    """Start listening in a background thread and return immediately."""
    server = Server(("127.0.0.1", PORT), OneNodeConnection)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    show_dooby(f"server listening on localhost:{PORT}")
    return server


if __name__ == "__main__":
    start()
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print()
