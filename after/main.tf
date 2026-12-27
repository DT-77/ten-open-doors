# The "after" version, with the mistakes repaired.

terraform {
  required_version = "~> 1.17.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "6.75.0"
    }
  }
}

variable "account_id" {
  description = "The AWS account to use. The default is the example number from the AWS documentation, so nothing real can be touched by accident."
  type        = string
  default     = "123456789012"
}

variable "allow_delete" {
  description = "Set to true only when everything may be deleted, invoices and logs included."
  type        = bool
  default     = false
}

provider "aws" {
  region              = "ap-southeast-1" # Singapore
  allowed_account_ids = [var.account_id]
  s3_use_path_style   = true # needed by the pretend cloud on your own computer
}

locals {
  invoices  = "kelip-invoices-${var.account_id}"
  logs      = "kelip-logs-${var.account_id}"
  trail     = "kelip-trail"
  trail_arn = "arn:aws:cloudtrail:ap-southeast-1:${var.account_id}:trail/${local.trail}"
}
