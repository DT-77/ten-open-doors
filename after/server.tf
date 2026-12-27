data "aws_ssm_parameter" "linux" {
  name = "/aws/service/ami-amazon-linux-latest/al2023-ami-kernel-default-x86_64"
}

resource "aws_instance" "web" {
  #checkov:skip=CKV_AWS_126:Measuring every minute costs extra. Every five minutes is enough for one small website.
  ami                    = data.aws_ssm_parameter.linux.insecure_value
  instance_type          = "t3.micro"
  subnet_id              = aws_subnet.public.id
  vpc_security_group_ids = [aws_security_group.web.id]
  iam_instance_profile   = aws_iam_instance_profile.web.name
  ebs_optimized          = true
  tags                   = { Name = "kelip-web" }

  # The server's keys need a token first, and the answer can't leave the server.
  metadata_options {
    http_tokens                 = "required"
    http_put_response_hop_limit = 1
  }

  root_block_device {
    volume_type = "gp3"
    volume_size = 8
    encrypted   = true
  }

  lifecycle {
    ignore_changes = [ami] # a new Linux image should not replace the server by surprise
  }
}

# A fixed address for the website. A load balancer in front would be safer, but costs more than the server.
resource "aws_eip" "web" {
  domain     = "vpc"
  instance   = aws_instance.web.id
  depends_on = [aws_internet_gateway.main]
  tags       = { Name = "kelip-web" }
}
