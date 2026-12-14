import json
import os
import signal
import subprocess
import time

import src.server as server

_20min = 20 * 60


TF = ["terraform", f"-chdir={ os.path.dirname(os.path.abspath(__file__))}/aws"]
ec2 = ("sudo apt-get update -q && sudo apt-get install -yq python3-venv git && "
    "python3 -m venv ~/venv && "
    "~/venv/bin/pip install -q torch --index-url https://download.pytorch.org/whl/cpu && "
    "git clone -q https://github.com/uhhmeya/ameyaSAVE.git ~/ameyaSAVE && "
    "cd ~/ameyaSAVE && exec ~/venv/bin/python -u src/main.py {node_id}")

def start_main(node_id, ip):
    ssh = ["ssh", "-i", "~/.ssh/ameyasave", "-o", "StrictHostKeyChecking=no", "-o", "UserKnownHostsFile=/dev/null"]
    host = f"ubuntu@{ip}"
    while subprocess.run([*ssh, host, "cloud-init status --wait"], capture_output=True).returncode == 255:
        time.sleep(5)
    return subprocess.Popen([*ssh, "-R", f"{server.PORT}:localhost:{server.PORT}", host, ec2.format(node_id=node_id)])


def main():

    # prepares auto shutdown
    signal.signal(signal.SIGALRM, signal.default_int_handler)
    signal.alarm(_20min)

    try:

        # creates the ec2s
        subprocess.run([*TF, "init", "-input=false"], check=True)
        subprocess.run([*TF, "apply", "-auto-approve", "-input=false"], check=True)

        ips = json.loads(subprocess.run([*TF,
                                         "output", "-json", "public_ips"], check=True, capture_output=True,).stdout)

        server.start()

        runs = [start_main(node_id, ip) for node_id, ip in enumerate(ips)]
        for run in runs: run.wait()

    finally:
        signal.alarm(0)
        print("destroying...")
        subprocess.run([*TF, "destroy", "-auto-approve", "-input=false"])


if __name__ == "__main__":
    main()


