#!/bin/bash

# refresh packages
apt-get update

# create python env
apt-get install -y python3-venv git
sudo -u ubuntu python3 -m venv /home/ubuntu/venv

# install torch
sudo -u ubuntu /home/ubuntu/venv/bin/pip install torch --index-url https://download.pytorch.org/whl/cpu

# get code from github
sudo -u ubuntu git clone https://github.com/uhhmeya/ameyaSAVE.git /home/ubuntu/ameyaSAVE

# run training on all nodes together, log to ~/train.log
# terraform fills in node_rank / num_nodes / master_addr for each node
sudo -u ubuntu bash -c 'cd /home/ubuntu/ameyaSAVE && nohup /home/ubuntu/venv/bin/torchrun \
  --nnodes=${num_nodes} \
  --nproc_per_node=1 \
  --node_rank=${node_rank} \
  --master_addr=${master_addr} \
  --master_port=29500 \
  main.py > /home/ubuntu/train.log 2>&1 &'
