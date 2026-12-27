resource "aws_launch_template" "web" {
  name          = "kelip-web"
  image_id      = "resolve:ssm:/aws/service/ami-amazon-linux-latest/al2023-ami-kernel-default-x86_64" # always the newest
  instance_type = "t3.micro"
  ebs_optimized = true
  user_data     = filebase64("${path.module}/website/setup.sh")

  iam_instance_profile {
    name = aws_iam_instance_profile.web.name
  }

  network_interfaces {
    associate_public_ip_address = false
    security_groups             = [aws_security_group.web.id]
  }

  # The server's keys need a token first, and the answer can't leave the server.
  metadata_options {
    http_endpoint               = "enabled"
    http_tokens                 = "required"
    http_put_response_hop_limit = 1
  }

  block_device_mappings {
    device_name = "/dev/xvda"

    ebs {
      volume_type           = "gp3"
      volume_size           = 8
      encrypted             = true
      delete_on_termination = true
    }
  }
}

# Two servers in two buildings. One that stops answering is replaced.
# Every server also lives for one week at most. Its successor starts with the newest updates.
resource "aws_autoscaling_group" "web" {
  name                      = "kelip-web"
  min_size                  = 2
  max_size                  = 3
  desired_capacity          = 2
  vpc_zone_identifier       = [for subnet in aws_subnet.private : subnet.id]
  target_group_arns         = [aws_lb_target_group.web.arn]
  health_check_type         = "ELB"
  health_check_grace_period = 300
  max_instance_lifetime     = 7 * 24 * 60 * 60

  # The new server must work before the old one goes.
  instance_maintenance_policy {
    min_healthy_percentage = 100
    max_healthy_percentage = 150
  }

  # The servers need these roads while they start, to install the website.
  depends_on = [
    aws_vpc_endpoint.storage,
    aws_vpc_endpoint.login,
    aws_route_table_association.private,
    aws_vpc_security_group_egress_rule.to_storage,
  ]

  launch_template {
    id      = aws_launch_template.web.id
    version = aws_launch_template.web.latest_version
  }

  # A new version is rolled out one server at a time.
  instance_refresh {
    strategy = "Rolling"
    preferences {
      min_healthy_percentage = 50
    }
  }

  tag {
    key                 = "Name"
    value               = "kelip-web"
    propagate_at_launch = true
  }
}
