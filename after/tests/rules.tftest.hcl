# What the scanners can't see, and what must keep working.
# The AWS provider is a stand-in here, so this needs no account.

mock_provider "aws" {}

run "network" {
  command = plan

  assert {
    condition     = aws_vpc_security_group_ingress_rule.website.from_port == 443 && aws_vpc_security_group_ingress_rule.website.to_port == 443
    error_message = "Visitors must reach the website, and only through port 443."
  }

  assert {
    condition     = aws_lb_listener.https.protocol == "HTTPS" && aws_lb_target_group.web.protocol == "HTTPS"
    error_message = "The whole way to the servers must be encrypted."
  }

  assert {
    condition     = aws_launch_template.web.network_interfaces[0].associate_public_ip_address == "false" && aws_vpc_security_group_ingress_rule.from_balancer.cidr_ipv4 == null
    error_message = "Nobody may reach the servers directly."
  }

  assert {
    condition     = aws_autoscaling_group.web.min_size >= 2 && length(distinct([for s in aws_subnet.private : s.availability_zone])) == 2
    error_message = "There must be two servers in two buildings."
  }

  assert {
    condition     = aws_autoscaling_group.web.max_instance_lifetime <= 604800 && startswith(aws_launch_template.web.image_id, "resolve:ssm:")
    error_message = "Servers must be replaced every week by updated ones."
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

  assert {
    condition     = length(aws_iam_role_policy_attachments_exclusive.web.policy_arns) == 0 && aws_iam_role_policies_exclusive.web.policy_names == toset(["web-server", "remote-login"])
    error_message = "Rights that someone adds by hand must show up."
  }
}

run "logs" {
  command = plan

  # The scanners look at the trail that is there. They say nothing when there is none.
  assert {
    condition     = aws_cloudtrail.main.is_multi_region_trail && aws_cloudtrail.main.enable_log_file_validation
    error_message = "There must be an audit trail for all regions that shows when it was changed."
  }

  assert {
    condition     = contains(aws_cloudtrail.main.event_selector[0].data_resource[0].values, "arn:aws:s3:::${aws_s3_bucket.invoices.bucket}/")
    error_message = "The trail must write down who opens an invoice."
  }

  assert {
    condition     = aws_s3_bucket_object_lock_configuration.audit[0].rule[0].default_retention[0].mode == "COMPLIANCE" && aws_s3_bucket_object_lock_configuration.audit[0].rule[0].default_retention[0].days >= 30
    error_message = "Nobody may delete the audit trail in the first 30 days."
  }

  # AWS reports changes to users and rights only in us-east-1.
  assert {
    condition = alltrue([for region in ["ap-southeast-1", "us-east-1"] :
      alltrue([for name in ["StopLogging", "PutBucketPolicy", "AuthorizeSecurityGroupIngress", "CreateAccessKey"] :
      strcontains(try(aws_cloudwatch_event_rule.alarm["alarm ${region}"].event_pattern, ""), "\"${name}\"")])
    ])
    error_message = "The alarm must know the most dangerous changes, in both regions."
  }

  # A rule that is switched off can't report that itself.
  assert {
    condition     = alltrue([for name, rule in aws_cloudwatch_event_rule.alarm : strcontains(rule.event_pattern, "\"DisableRule\"") && strcontains(rule.event_pattern, "\"DeleteTopic\"")]) && length(aws_cloudwatch_event_rule.alarm) == 4
    error_message = "The two alarms must watch each other, in both regions."
  }
}

run "deleting" {
  command = plan

  assert {
    condition     = !aws_s3_bucket.invoices.force_destroy && !aws_s3_bucket.audit.force_destroy && !aws_s3_bucket.logs.force_destroy && aws_lb.web.enable_deletion_protection
    error_message = "Invoices, logs and the website must not disappear with one command."
  }
}

run "trying_out" {
  command = plan

  variables {
    lock_days = 0
  }

  assert {
    condition     = length(aws_s3_bucket_object_lock_configuration.audit) == 0
    error_message = "A try-out must be possible without locked logs, because those can't be deleted."
  }
}
