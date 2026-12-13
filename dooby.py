import json
import os
import signal
import subprocess
import time

import src.server as server

_20min = 20 * 60

ROOT_DIR = os.path.dirname(os.path.abspath(__file__))
TERRAFORM = ["terraform", f"-chdir={ROOT_DIR}/aws"]
SSH = [
    "ssh",
    "-i", os.path.expanduser("~/.ssh/ameyasave"),
    "-o", "BatchMode=yes",
    "-o", "ConnectTimeout=5",
    "-o", "ServerAliveInterval=15",
    "-o", "StrictHostKeyChecking=no",
    "-o", "UserKnownHostsFile=/dev/null",
    "-o", "LogLevel=ERROR",
]
COMMAND_ON_EC2 = (
    "cd ~/ameyaSAVE && "
    "git fetch --quiet origin && git reset --quiet --hard origin/main && "
    "exec ~/venv/bin/python -u src/main.py {node_id}"
)

say = server.show_dooby


def start_main(node_id, ip):
    while subprocess.run([*SSH, f"ubuntu@{ip}", "cloud-init status --wait"], capture_output=True).returncode == 255:
        time.sleep(5)
    say(f"node {node_id} is ready, starting main.py")
    return subprocess.Popen(
        [*SSH, "-tt", "-R", f"{server.PORT}:localhost:{server.PORT}", f"ubuntu@{ip}", COMMAND_ON_EC2.format(node_id=node_id)],
        stdin=subprocess.DEVNULL,
    )


def main():

    signal.signal(signal.SIGALRM, signal.default_int_handler)
    signal.alarm(_20min)

    try:
        subprocess.run([*TERRAFORM, "init", "-input=false"], check=True)
        subprocess.run([*TERRAFORM, "apply", "-auto-approve", "-input=false"], check=True)
        ips = json.loads(subprocess.run([*TERRAFORM, "output", "-json", "public_ips"], check=True, capture_output=True, text=True).stdout)
        server.start()
        runs = [start_main(node_id, ip) for node_id, ip in enumerate(ips)]
        for run in runs:
            run.wait()
    except KeyboardInterrupt:
        say("stopping")
    finally:
        signal.alarm(0)
        say("destroying EC2s, let it finish...")
        subprocess.run([*TERRAFORM, "destroy", "-auto-approve", "-input=false"])


if __name__ == "__main__":
    main()
