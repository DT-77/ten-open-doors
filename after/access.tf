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
resource "aws_iam_role_policy" "web" {
  name = "web-server"
  role = aws_iam_role.web.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect   = "Allow"
      Action   = ["s3:GetObject", "s3:PutObject"]
      Resource = "arn:aws:s3:::${local.invoices}/*"
    }]
  })
}

# Remote login through AWS Session Manager instead of an open port.
resource "aws_iam_role_policy_attachment" "remote_login" {
  role       = aws_iam_role.web.name
  policy_arn = "arn:aws:iam::aws:policy/AmazonSSMManagedInstanceCore"
}

resource "aws_iam_instance_profile" "web" {
  name = "kelip-web"
  role = aws_iam_role.web.name
}
