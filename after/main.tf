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

variable "domain" {
  description = "The address of the website. The default can't exist on the internet, so a real setup needs your own."
  type        = string
  default     = "www.kelip.example"
}

variable "alarm_email" {
  description = "Who gets a message when something dangerous happens. Empty means nobody."
  type        = string
  default     = ""
}

variable "guardduty" {
  description = "Lets AWS GuardDuty look for strange behaviour. An account can have only one, so set this to false if yours already has it."
  type        = bool
  default     = true
}

variable "lock_days" {
  description = "For how many days nobody can delete the audit trail, not even the owner of the account. This can't be undone. 0 means no lock, for a try-out."
  type        = number
  default     = 30
}

provider "aws" {
  region              = "ap-southeast-1" # Singapore
  allowed_account_ids = [var.account_id]
  s3_use_path_style   = true # needed by the pretend cloud on your own computer
}

locals {
  invoices  = "kelip-invoices-${var.account_id}"
  audit     = "kelip-audit-${var.account_id}"
  logs      = "kelip-logs-${var.account_id}"
  trail     = "kelip-trail"
  trail_arn = "arn:aws:cloudtrail:ap-southeast-1:${var.account_id}:trail/${local.trail}"
  zones     = { a = "ap-southeast-1a", b = "ap-southeast-1b" }
}
