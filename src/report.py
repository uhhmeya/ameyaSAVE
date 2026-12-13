"""
report.py - runs ON THE EC2s and sends messages to server.py on your laptop.

    import report
    report.connect(node_id)
    report.say("hello from this node")

How it reaches your laptop: dooby.py SSHes into this EC2 with a reverse tunnel, so this
EC2's localhost:9999 leads straight to your laptop's localhost:9999 (where server.py is).

If no server is there (for example you ran main.py by hand), say() still prints, so
nothing breaks.
"""

import json
import socket
import time

PORT = 9999

node = None        # this machine's node id, set by connect()
connection = None  # socket to the laptop, or None if we couldn't connect


def connect(node_id, wait_seconds=5):
    """Connect to the laptop's server. Retries for a few seconds in case the tunnel is still opening."""
    global node, connection
    node = node_id
    give_up_at = time.time() + wait_seconds
    while time.time() < give_up_at:
        try:
            connection = socket.create_connection(("127.0.0.1", PORT), timeout=2)
            connection.settimeout(None)
            return
        except OSError:
            time.sleep(0.5)
    print(f"report: no server on localhost:{PORT}, messages will only be printed here", flush=True)


def say(text):
    """Send a message to the laptop. Also prints it, so it lands in this node's log file too."""
    global connection
    text = str(text)
    print(text, flush=True)
    if connection is None:
        return
    line = json.dumps({"node": node, "msg": text}) + "\n"
    try:
        connection.sendall(line.encode())
    except OSError:
        connection = None  # laptop went away; keep running, just stop sending
