import json
import os
import subprocess
import time

import src.relay as relay


TF = ["terraform", f"-chdir={ os.path.dirname(os.path.abspath(__file__))}/aws"]


def run_main(id, ip, leader):
    return subprocess.Popen([
        "ssh", "-i", "~/.ssh/ameyasave",
        "-o", "StrictHostKeyChecking=no", "-o", "UserKnownHostsFile=/dev/null",
        "-R", f"{relay.PORT}:localhost:{relay.PORT}",
        f"ubuntu@{ip}",
        "sudo apt-get update -q && sudo apt-get install -yq python3-venv git && "
        "python3 -m venv ~/venv && "
        "~/venv/bin/pip install -q torch --index-url https://download.pytorch.org/whl/cpu && "
        "git clone -q https://github.com/uhhmeya/ameyaSAVE.git ~/ameyaSAVE && "
        f"cd ~/ameyaSAVE && exec ~/venv/bin/python -u src/main.py {id} {leader}",
    ])

def main():

    try:

        subprocess.run([*TF, "init", "-input=false"], check=True)
        subprocess.run([*TF, "apply", "-auto-approve", "-input=false"], check=True)

        ips = json.loads(subprocess.run([*TF,"output", "-json", "public_ips"], check=True, capture_output=True,).stdout)
        leader = json.loads(subprocess.run([*TF,"output", "-json", "leader"], check=True, capture_output=True,).stdout)
        relay.start()

        runs = []
        for id, ip in enumerate(ips):
            r = run_main(id, ip, leader)
            runs.append(r)

        for r in runs:
            r.wait()

    finally:

        print("destroying...")
        subprocess.run([*TF, "destroy", "-auto-approve", "-input=false"])


if __name__ == "__main__":
    main()


