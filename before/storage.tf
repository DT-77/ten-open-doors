resource "aws_s3_bucket" "invoices" {
  bucket = local.invoices
}

resource "aws_s3_bucket_public_access_block" "invoices" {
  bucket                  = aws_s3_bucket.invoices.id
  block_public_acls       = false
  block_public_policy     = false
  ignore_public_acls      = false
  restrict_public_buckets = false
}

resource "aws_s3_bucket_policy" "invoices" {
  bucket     = aws_s3_bucket.invoices.id
  depends_on = [aws_s3_bucket_public_access_block.invoices]

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Sid       = "CustomersCanOpenTheirInvoice"
      Effect    = "Allow"
      Principal = "*"
      Action    = "s3:GetObject"
      Resource  = "${aws_s3_bucket.invoices.arn}/*"
    }]
  })
}
