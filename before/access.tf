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

resource "aws_iam_role_policy" "web" {
  name = "web-server"
  role = aws_iam_role.web.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect   = "Allow"
      Action   = "*"
      Resource = "*"
    }]
  })
}

resource "aws_iam_instance_profile" "web" {
  name = "kelip-web"
  role = aws_iam_role.web.name
}

# A user only for the website, with a key that works from anywhere and never expires.
resource "aws_iam_user" "website" {
  name = "kelip-website"
}

resource "aws_iam_access_key" "website" {
  user = aws_iam_user.website.name
}

resource "aws_iam_user_policy" "website" {
  name = "invoices"
  user = aws_iam_user.website.name

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect   = "Allow"
      Action   = ["s3:GetObject", "s3:PutObject", "s3:DeleteObject"]
      Resource = "${aws_s3_bucket.invoices.arn}/*"
    }]
  })
}
