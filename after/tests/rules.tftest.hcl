# What the scanner can't see, and what must keep working.
# The AWS provider is a stand-in here, so this needs no account.

mock_provider "aws" {}

run "network" {
  command = plan

  assert {
    condition     = aws_vpc_security_group_ingress_rule.website.from_port == 443 && aws_vpc_security_group_ingress_rule.website.to_port == 443
    error_message = "Visitors must reach the website, and only through port 443."
  }

  # Checkov 3.4.15 passes a rule that lets everything out, because such a rule has no port numbers.
  assert {
    condition     = aws_vpc_security_group_egress_rule.https.ip_protocol == "tcp" && aws_vpc_security_group_egress_rule.https.to_port == 443
    error_message = "The server may only go out through port 443."
  }
}

run "access" {
  command = plan

  assert {
    condition     = toset(jsondecode(aws_iam_role_policy.web.policy).Statement[0].Action) == toset(["s3:GetObject", "s3:PutObject"])
    error_message = "The website must be able to read and save invoices, and nothing more."
  }

  assert {
    condition     = jsondecode(aws_iam_role_policy.web.policy).Statement[0].Resource == "arn:aws:s3:::${aws_s3_bucket.invoices.bucket}/*"
    error_message = "The website may only use the invoices bucket."
  }

  # Checkov only asks about encrypted connections for buckets that are opened with an ACL.
  assert {
    condition = alltrue([for policy in [aws_s3_bucket_policy.invoices.policy, aws_s3_bucket_policy.logs.policy] :
      anytrue([for s in jsondecode(policy).Statement :
      s.Effect == "Deny" && s.Principal == "*" && try(s.Condition.Bool["aws:SecureTransport"], "") == "false"])
    ])
    error_message = "Both buckets must refuse connections that are not encrypted."
  }
}

run "logs" {
  command = plan

  # Checkov looks at the trail that is there. It says nothing when there is none.
  assert {
    condition     = aws_cloudtrail.main.is_multi_region_trail && aws_cloudtrail.main.enable_log_file_validation
    error_message = "There must be an audit trail for all regions that shows when it was changed."
  }

  assert {
    condition     = contains(aws_cloudtrail.main.event_selector[0].data_resource[0].values, "arn:aws:s3:::${aws_s3_bucket.invoices.bucket}/")
    error_message = "The trail must write down who opens an invoice."
  }
}

run "deleting" {
  command = plan

  assert {
    condition     = !aws_s3_bucket.invoices.force_destroy && !aws_s3_bucket.logs.force_destroy
    error_message = "Invoices and logs must not disappear with one command."
  }
}
