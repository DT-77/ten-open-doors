resource "aws_lb" "web" {
  #checkov:skip=CKV2_AWS_28:A web firewall costs extra every month. This page has no forms and no login to protect.
  name                       = "kelip-web"
  load_balancer_type         = "application"
  security_groups            = [aws_security_group.balancer.id]
  subnets                    = [for subnet in aws_subnet.public : subnet.id]
  drop_invalid_header_fields = true
  enable_deletion_protection = var.allow_delete ? false : true
  depends_on                 = [aws_s3_bucket_policy.logs]

  access_logs {
    bucket  = aws_s3_bucket.logs.id
    prefix  = "website"
    enabled = true
  }
}

# The servers make their own certificate, so the last part of the way is encrypted too.
resource "aws_lb_target_group" "web" {
  name     = "kelip-web"
  port     = 443
  protocol = "HTTPS"
  vpc_id   = aws_vpc.main.id

  health_check {
    protocol            = "HTTPS"
    path                = "/"
    matcher             = "200"
    interval            = 15
    healthy_threshold   = 2
    unhealthy_threshold = 2
  }
}

resource "aws_lb_listener" "https" {
  load_balancer_arn = aws_lb.web.arn
  port              = 443
  protocol          = "HTTPS"
  ssl_policy        = "ELBSecurityPolicy-TLS13-1-2-Res-2021-06"
  certificate_arn   = aws_acm_certificate_validation.web.certificate_arn

  default_action {
    type             = "forward"
    target_group_arn = aws_lb_target_group.web.arn
  }
}

resource "aws_acm_certificate" "web" {
  domain_name       = var.domain
  validation_method = "DNS"

  lifecycle {
    create_before_destroy = true
  }
}

# Terraform waits here until the record below exists at the company that sold you the domain.
resource "aws_acm_certificate_validation" "web" {
  certificate_arn = aws_acm_certificate.web.arn
}

output "certificate_record" {
  description = "Add this record to your domain. It proves that the domain is yours."
  value = [for o in aws_acm_certificate.web.domain_validation_options : {
    name  = o.resource_record_name
    type  = o.resource_record_type
    value = o.resource_record_value
  }]
}

output "website" {
  description = "Point your domain here."
  value       = aws_lb.web.dns_name
}
