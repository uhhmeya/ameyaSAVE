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

resource "aws_instance" "node" {
  count                  = 5
  ami                    = data.aws_ami.ubuntu.id
  instance_type          = "c7i.large"
  availability_zone      = "us-east-1a"
  vpc_security_group_ids = [aws_security_group.nodes.id]
  key_name               = aws_key_pair.main.key_name
  user_data              = file("${path.module}/Fboot.sh")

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
  value = aws_instance.node[0].private_ip
}
