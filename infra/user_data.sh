#!/bin/bash
# Runs once, as root, the first time each node boots.
set -euxo pipefail

apt-get update
apt-get install -y python3-venv git

sudo -u ubuntu python3 -m venv /home/ubuntu/venv
sudo -u ubuntu /home/ubuntu/venv/bin/pip install torch --index-url https://download.pytorch.org/whl/cpu

# Marker so you can tell setup finished
touch /home/ubuntu/READY
