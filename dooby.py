#!/usr/bin/env python3
"""
dooby.py - the one script that runs everything.

    python3 dooby.py           boot the EC2s, run main.py on each, show all their messages here,
                               then destroy the EC2s when they finish (or when you press Ctrl+C)
    python3 dooby.py --keep    same, but leave the EC2s running so the next run starts fast
    python3 dooby.py --fresh   replace every EC2 first (use after editing Fboot.sh or main.tf)

What happens, in order:
    1. terraform builds the EC2s (aws/main.tf). On first boot each one runs aws/Fboot.sh
       (installs python + torch, clones the repo from GitHub).
    2. server.py starts on this laptop, listening on localhost:9999.
    3. dooby waits until every EC2 has finished Fboot.sh.
    4. dooby SSHes into each EC2 with a reverse tunnel (-R 9999:localhost:9999), pulls the
       latest code from GitHub, and runs `python src/main.py <node_id>`.
       The tunnel makes the EC2's localhost:9999 lead to this laptop's localhost:9999,
       so when main.py calls report.say("..."), it shows up in this terminal.
    5. Everything each EC2 prints (including crashes) is also saved to logs/node<N>.log.

NOTE: the EC2s run the code that is on GitHub, not what's on your laptop. Push first!
"""

import json
import os
import signal
import subprocess
import sys
import time

import server

ROOT_DIR = os.path.dirname(os.path.abspath(__file__))
TERRAFORM_DIR = os.path.join(ROOT_DIR, "aws")
LOGS_DIR = os.path.join(ROOT_DIR, "logs")
SSH_KEY = os.path.expanduser("~/.ssh/ameyasave")

# options used for every ssh call. The host-key options stop ssh from complaining when a
# brand-new EC2 gets an IP address that an old one used to have.
SSH_OPTIONS = [
    "-i", SSH_KEY,
    "-o", "BatchMode=yes",
    "-o", "ConnectTimeout=5",
    "-o", "StrictHostKeyChecking=no",
    "-o", "UserKnownHostsFile=/dev/null",
    "-o", "LogLevel=ERROR",
]

# what each EC2 runs: grab the latest code from GitHub, then start main.py
COMMAND_ON_EC2 = (
    "cd ~/ameyaSAVE && "
    "git fetch --quiet origin && git reset --quiet --hard origin/main && "
    "exec ~/venv/bin/python -u src/main.py {node_id}"
)

say = server.show_dooby


# ---------- small helpers ----------

def quit_with_error(message):
    say(f"!! {message}")
    sys.exit(1)


def terraform(*args):
    """Run a terraform command in aws/. Hides the output unless it fails."""
    result = subprocess.run(["terraform", f"-chdir={TERRAFORM_DIR}", *args], capture_output=True, text=True)
    if result.returncode != 0:
        print(result.stdout + result.stderr)
        raise RuntimeError(f"terraform {args[0]} failed (output above)")
    return result.stdout


def ssh(ip, command):
    """Run one command on an EC2 and return its exit code. 255 means ssh couldn't connect."""
    return subprocess.run(["ssh", *SSH_OPTIONS, f"ubuntu@{ip}", command],
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode


def last_lines(path, count=15):
    with open(path, errors="replace") as f:
        return "".join(f.readlines()[-count:]).replace("\r", "")


# ---------- the steps ----------

def check_tools_and_ssh_key():
    for tool in ["terraform", "ssh", "git"]:
        if subprocess.run(["which", tool], capture_output=True).returncode != 0:
            quit_with_error(f"{tool} is not installed (or not on PATH)")
    if not os.path.exists(SSH_KEY):
        quit_with_error(f"ssh key not found at {SSH_KEY}")


def warn_if_code_is_not_on_github():
    """The EC2s git-pull from GitHub, so changes that only exist on this laptop won't run."""
    def git(*args):
        return subprocess.run(["git", "-C", ROOT_DIR, *args], capture_output=True, text=True).stdout.strip()

    if git("status", "--porcelain", "src"):
        say("heads up: src/ has changes that aren't committed + pushed. the EC2s won't see them.")
    elif git("rev-list", "--count", "origin/main..HEAD") not in ("", "0"):
        say("heads up: you have commits that aren't pushed. the EC2s won't see them.")


def build_ec2s_with_terraform(fresh):
    if not os.path.isdir(os.path.join(TERRAFORM_DIR, ".terraform")):
        say("first run: terraform init...")
        terraform("init", "-input=false")

    apply_args = ["apply", "-auto-approve", "-input=false"]
    if fresh:
        existing = terraform("state", "list").split()
        apply_args += [f"-replace={name}" for name in existing if name.startswith("aws_instance.node")]

    say("building EC2s with terraform (first time takes a minute or two)...")
    terraform(*apply_args)

    ips = json.loads(terraform("output", "-json", "public_ips"))
    for node_id, ip in enumerate(ips):
        say(f"node {node_id} = {ip}")
    return ips


def wait_until_every_ec2_finished_first_boot(ips):
    """Waits for Fboot.sh to finish on each EC2. They boot in parallel, so waiting one by one is fine."""
    say("waiting for every EC2 to finish Fboot.sh (installing torch takes a few minutes on a new EC2)...")
    for node_id, ip in enumerate(ips):
        for attempt in range(60):  # about 5 minutes of retrying for ssh to come up
            code = ssh(ip, "cloud-init status --wait")
            if code != 255:
                break
            time.sleep(5)
        if code == 255:
            raise RuntimeError(f"could not ssh into node {node_id} ({ip})")
        if code not in (0, 2):  # 0 = done, 2 = done with warnings
            raise RuntimeError(f"Fboot.sh failed on node {node_id}. see why with:\n"
                               f"   ssh -i {SSH_KEY} ubuntu@{ip} tail -50 /var/log/cloud-init-output.log")
        say(f"node {node_id} is ready")


def start_main_on_every_ec2(ips):
    """One ssh per EC2. Each one opens the tunnel back to server.py AND runs main.py."""
    os.makedirs(LOGS_DIR, exist_ok=True)
    runs = {}
    for node_id, ip in enumerate(ips):
        log_file = open(os.path.join(LOGS_DIR, f"node{node_id}.log"), "w")
        runs[node_id] = subprocess.Popen(
            ["ssh", *SSH_OPTIONS,
             "-tt",                                     # if this ssh dies, main.py on the EC2 dies too
             "-o", "ExitOnForwardFailure=yes",          # give up if the tunnel can't open
             "-o", "ServerAliveInterval=15",            # notice if the EC2 disappears
             "-R", f"{server.PORT}:localhost:{server.PORT}",  # the tunnel: EC2's 9999 -> laptop's 9999
             f"ubuntu@{ip}", COMMAND_ON_EC2.format(node_id=node_id)],
            stdin=subprocess.DEVNULL, stdout=log_file, stderr=subprocess.STDOUT,
            start_new_session=True,  # so Ctrl+C reaches dooby only, and dooby cleans up
        )
    say(f"main.py started on {len(runs)} EC2s (full output of each in logs/)")
    return runs


def wait_until_every_main_finishes(runs):
    still_running = dict(runs)
    while still_running:
        for node_id, process in list(still_running.items()):
            exit_code = process.poll()
            if exit_code is None:
                continue
            del still_running[node_id]
            if exit_code == 0:
                say(f"node {node_id} finished")
            else:
                log_path = os.path.join(LOGS_DIR, f"node{node_id}.log")
                say(f"!! node {node_id} crashed (exit code {exit_code}). last lines of logs/node{node_id}.log:\n"
                    + last_lines(log_path))
        time.sleep(1)
    say("every node is done")


def stop_ssh_connections(runs):
    for process in runs.values():
        if process.poll() is None:
            process.terminate()


def destroy_ec2s():
    say("destroying EC2s so they stop billing (about a minute, let it finish)...")
    try:
        terraform("destroy", "-auto-approve", "-input=false")
        say("EC2s destroyed")
    except (RuntimeError, KeyboardInterrupt):
        say(f"!! destroy FAILED, still billing. run:  terraform -chdir={TERRAFORM_DIR} destroy")


# ---------- run everything ----------

def treat_kill_like_ctrl_c(*_):
    raise KeyboardInterrupt


def main():
    signal.signal(signal.SIGTERM, treat_kill_like_ctrl_c)
    keep = "--keep" in sys.argv
    fresh = "--fresh" in sys.argv

    check_tools_and_ssh_key()
    warn_if_code_is_not_on_github()

    runs = {}
    try:
        ips = build_ec2s_with_terraform(fresh)
        server.start()
        wait_until_every_ec2_finished_first_boot(ips)
        runs = start_main_on_every_ec2(ips)
        wait_until_every_main_finishes(runs)
    except KeyboardInterrupt:
        print()
        say("Ctrl+C, shutting down")
    except RuntimeError as error:
        say(f"!! {error}")
    finally:
        stop_ssh_connections(runs)
        if keep:
            say("--keep: leaving the EC2s running. destroy later with:  "
                f"terraform -chdir={TERRAFORM_DIR} destroy")
        else:
            destroy_ec2s()


if __name__ == "__main__":
    main()
