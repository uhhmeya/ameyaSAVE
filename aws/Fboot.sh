#!/bin/bash

# refresh packages
apt-get update

# create python env
apt-get install -y python3-venv
sudo -u ubuntu python3 -m venv /home/ubuntu/venv

# install torch
sudo -u ubuntu /home/ubuntu/venv/bin/pip install torch --index-url https://download.pytorch.org/whl/cpu
