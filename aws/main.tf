provider "aws" {
  region = "us-east-1"
}

resource "aws_security_group" "nodes" {
  ingress {
    from_port   = 22
    to_port     = 22
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }

  ingress {
    from_port = 0
    to_port   = 0
    protocol  = "-1"
    self      = true
  }

  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }
}

resource "aws_key_pair" "main" {
  public_key = file(pathexpand("~/.ssh/ameyasave.pub"))
}

data "aws_ami" "ubuntu" {
  most_recent = true
  owners      = ["099720109477"]
  filter {
    name   = "name"
    values = ["ubuntu/images/hvm-ssd-gp3/ubuntu-noble-24.04-amd64-server-*"]
  }
}

data "aws_subnet" "default" {
  availability_zone = "us-east-1a"
  default_for_az    = true
}

locals {
  num_nodes   = 5
  node_ips    = [for i in range(local.num_nodes) : cidrhost(data.aws_subnet.default.cidr_block, 10 + i)]
  master_addr = local.node_ips[0]  # node 0 is the rendezvous point
}

resource "aws_instance" "node" {
  count                  = local.num_nodes
  ami                    = data.aws_ami.ubuntu.id
  instance_type          = "c7i.large"
  availability_zone      = "us-east-1a"
  subnet_id              = data.aws_subnet.default.id
  private_ip             = local.node_ips[count.index]
  vpc_security_group_ids = [aws_security_group.nodes.id]
  key_name               = aws_key_pair.main.key_name
  user_data_replace_on_change = true  # editing Fboot.sh rebuilds the EC2s
  user_data = templatefile("${path.module}/Fboot.sh", {
    node_id   = count.index
    num_nodes   = local.num_nodes
    master_addr = local.master_addr
  })

  instance_market_options {
    market_type = "spot"
  }

  root_block_device {
    volume_size = 30
  }
}

output "public_ips" {
  value = aws_instance.node[*].public_ip
}

output "master_addr" {
  value = local.master_addr
}
