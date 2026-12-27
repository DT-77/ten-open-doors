data "aws_ssm_parameter" "linux" {
  name = "/aws/service/ami-amazon-linux-latest/al2023-ami-kernel-default-x86_64"
}

resource "aws_instance" "web" {
  ami                    = data.aws_ssm_parameter.linux.insecure_value
  instance_type          = "t3.micro"
  subnet_id              = aws_subnet.public.id
  vpc_security_group_ids = [aws_security_group.web.id]
  iam_instance_profile   = aws_iam_instance_profile.web.name
  tags                   = { Name = "kelip-web" }

  # The website finds its key in this script. So does everyone else who sees it.
  user_data = <<-SCRIPT
    #!/bin/bash
    cat > /etc/website.env <<KEY
    AWS_ACCESS_KEY_ID=${aws_iam_access_key.website.id}
    AWS_SECRET_ACCESS_KEY=${aws_iam_access_key.website.secret}
    KEY
  SCRIPT

  metadata_options {
    http_tokens = "optional"
  }

  root_block_device {
    volume_type = "gp3"
    volume_size = 8
    encrypted   = false
  }
}
