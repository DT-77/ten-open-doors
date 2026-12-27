resource "aws_s3_bucket" "invoices" {
  #checkov:skip=CKV_AWS_18:The audit trail in logging.tf already writes down every time an invoice is opened.
  #checkov:skip=CKV_AWS_144:A second copy in another country costs money and moves customer data abroad. Old versions are kept instead.
  #checkov:skip=CKV_AWS_145:AWS already encrypts every new file. An own key costs money every month and can be lost.
  #checkov:skip=CKV2_AWS_62:Nothing has to react when an invoice is saved.
  bucket        = local.invoices
  force_destroy = var.allow_delete
}

resource "aws_s3_bucket_public_access_block" "invoices" {
  bucket                  = aws_s3_bucket.invoices.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_policy" "invoices" {
  bucket     = aws_s3_bucket.invoices.id
  depends_on = [aws_s3_bucket_public_access_block.invoices]

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Sid       = "OnlyEncryptedConnections"
      Effect    = "Deny"
      Principal = "*"
      Action    = "s3:*"
      Resource  = ["arn:aws:s3:::${local.invoices}", "arn:aws:s3:::${local.invoices}/*"]
      Condition = { Bool = { "aws:SecureTransport" = "false" } }
    }]
  })
}

# A deleted or overwritten invoice can be brought back for 90 days.
# After seven years an invoice is deleted. What is gone can't be stolen, and the tax office needs it for about six at most.
resource "aws_s3_bucket_versioning" "invoices" {
  bucket = aws_s3_bucket.invoices.id

  versioning_configuration {
    status = "Enabled"
  }
}

resource "aws_s3_bucket_lifecycle_configuration" "invoices" {
  bucket     = aws_s3_bucket.invoices.id
  depends_on = [aws_s3_bucket_versioning.invoices]

  rule {
    id     = "clean-up"
    status = "Enabled"
    filter {}

    expiration {
      days = 7 * 365 + 2
    }

    noncurrent_version_expiration {
      noncurrent_days = 90
    }

    abort_incomplete_multipart_upload {
      days_after_initiation = 7
    }
  }
}
