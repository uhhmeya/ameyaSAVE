import json
import os
import subprocess


import src.relay as relay


TF = ["terraform", f"-chdir={ os.path.dirname(os.path.abspath(__file__))}/aws"]


def run_main(id, ip, leader):
    return subprocess.Popen([
        "ssh", "-i", "~/.ssh/ameyasave",
        "-o", "StrictHostKeyChecking=no", "-o", "UserKnownHostsFile=/dev/null", "-o", "LogLevel=ERROR",
        "-R", f"{relay.PORT}:localhost:{relay.PORT}",
        f"ubuntu@{ip}",
        "{ sudo apt-get update -q && sudo DEBIAN_FRONTEND=noninteractive apt-get install -yq python3-venv git && "
        "python3 -m venv ~/venv && "
        "~/venv/bin/pip install -q torch --index-url https://download.pytorch.org/whl/cpu && "
        "git clone -q https://github.com/uhhmeya/ameyaSAVE.git ~/ameyaSAVE; } > ~/setup.log 2>&1 || { cat ~/setup.log >&2; exit 1; }; "
        f"cd ~/ameyaSAVE && exec ~/venv/bin/python -u -W ignore src/main.py {id} {leader}",
    ], stdout=subprocess.DEVNULL)

def main():

    try:

        subprocess.run([*TF, "init", "-input=false"], check=True, stdout=subprocess.DEVNULL)
        subprocess.run([*TF, "apply", "-auto-approve", "-input=false"], check=True, stdout=subprocess.DEVNULL)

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

        subprocess.run([*TF, "destroy", "-auto-approve", "-input=false"], stdout=subprocess.DEVNULL)


if __name__ == "__main__":
    main()


