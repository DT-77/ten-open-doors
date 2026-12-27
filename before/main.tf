# UNSAFE ON PURPOSE. This is the "before" version, with the mistakes left in.

terraform {
  required_version = "~> 1.17.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "6.75.0"
    }
  }
}

provider "aws" {
  region = "ap-southeast-1" # Singapore

  # Safety catch: this is the example number from the AWS documentation.
  # Terraform stops if it is pointed at any real account.
  allowed_account_ids = ["123456789012"]

  s3_use_path_style = true # needed by the pretend cloud on your own computer
}

locals {
  invoices = "kelip-invoices-123456789012"
}
