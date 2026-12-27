resource "aws_iam_role" "web" {
  name = "kelip-web"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Principal = { Service = "ec2.amazonaws.com" }
      Action    = "sts:AssumeRole"
    }]
  })
}

# Only what the website needs: read and save invoices. It can't delete them.
# There is no key in the code. AWS gives the server a new one every few hours, and it only works on our own road.
resource "aws_iam_role_policy" "web" {
  name = "web-server"
  role = aws_iam_role.web.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Action    = ["s3:GetObject", "s3:PutObject"]
      Resource  = "arn:aws:s3:::${local.invoices}/*"
      Condition = { StringEquals = { "aws:SourceVpce" = aws_vpc_endpoint.storage.id } }
    }]
  })
}

# Remote login through AWS Session Manager instead of an open port.
# AWS has a ready-made policy for this, but that one can also read saved settings and passwords.
resource "aws_iam_role_policy" "remote_login" {
  #checkov:skip=CKV_AWS_290:Login channels have no name to point to. The same five rights are in the example from AWS.
  #checkov:skip=CKV_AWS_355:Login channels have no name to point to. The same five rights are in the example from AWS.
  name = "remote-login"
  role = aws_iam_role.web.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect = "Allow"
      Action = [
        "ssm:UpdateInstanceInformation",
        "ssmmessages:CreateControlChannel",
        "ssmmessages:CreateDataChannel",
        "ssmmessages:OpenControlChannel",
        "ssmmessages:OpenDataChannel",
      ]
      Resource = "*"
    }]
  })
}

# These lists are complete. Rights that someone adds by hand show up in the next plan and are removed.
resource "aws_iam_role_policies_exclusive" "web" {
  role_name    = aws_iam_role.web.name
  policy_names = [aws_iam_role_policy.web.name, aws_iam_role_policy.remote_login.name]
}

resource "aws_iam_role_policy_attachments_exclusive" "web" {
  role_name   = aws_iam_role.web.name
  policy_arns = []
}

resource "aws_iam_instance_profile" "web" {
  name = "kelip-web"
  role = aws_iam_role.web.name
}
