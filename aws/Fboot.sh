#!/bin/bash
# first boot setup only. dooby.py starts main.py over ssh once this finishes.
# (dooby waits for this script with `cloud-init status --wait`)

# refresh packages
apt-get update

# create python env
apt-get install -y python3-venv git
sudo -u ubuntu python3 -m venv /home/ubuntu/venv

# install torch
sudo -u ubuntu /home/ubuntu/venv/bin/pip install torch --index-url https://download.pytorch.org/whl/cpu

# get code from github (dooby.py pulls the latest code again on every run)
sudo -u ubuntu git clone https://github.com/uhhmeya/ameyaSAVE.git /home/ubuntu/ameyaSAVE
