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

  override_resource {
    target          = aws_vpc_endpoint.storage
    override_during = plan
    values          = { id = "vpce-ours" }
  }

  assert {
    condition     = try(jsondecode(aws_iam_role_policy.web.policy).Statement[0].Condition.StringEquals["aws:SourceVpce"], "") == "vpce-ours"
    error_message = "A stolen key of the server must not work anywhere else."
  }

  assert {
    condition     = !strcontains(base64decode(aws_launch_template.web.user_data), "AWS_SECRET")
    error_message = "There must be no key in the start script."
  }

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

  assert {
    condition     = alltrue([for name, rule in aws_cloudwatch_event_rule.alarm : length(try(jsondecode(rule.event_pattern)["$or"], [1, 2])) >= 2])
    error_message = "A choice between only one thing matches nothing, so the alarm would stay quiet."
  }

  assert {
    condition     = alltrue([for name, rule in aws_cloudwatch_event_rule.alarm : length(rule.event_pattern) <= 2048])
    error_message = "AWS refuses an alarm with a pattern of more than 2,048 characters."
  }

  assert {
    condition     = alltrue([for name, role in aws_iam_role_policy.send : jsondecode(role.policy).Statement[0].Action == "sns:Publish" && toset(jsondecode(role.policy).Statement[0].Resource) == toset(["arn:aws:sns:ap-southeast-1:123456789012:${name}", "arn:aws:sns:us-east-1:123456789012:${name}"])]) && length(aws_iam_role_policy.send) == 2
    error_message = "Each alarm needs its own right to send, and only to its own two topics."
  }

  assert {
    condition     = alltrue([for name, rule in aws_cloudwatch_event_rule.alarm : strcontains(rule.event_pattern, "\"DeleteRolePolicy\"")])
    error_message = "Taking away the right to send must set off the other alarm."
  }

  assert {
    condition     = length(setintersection(["AWSLogDeliveryAclCheck", "AWSLogDeliveryWrite"], [for s in jsondecode(aws_s3_bucket_policy.logs.policy).Statement : s.Sid])) == 2
    error_message = "Without the two statements from AWS, the network log may replace the whole policy."
  }
}

run "watching" {
  command = plan

  assert {
    condition     = length(aws_guardduty_detector.main) == 1 && aws_guardduty_detector_feature.storage[0].name == "S3_DATA_EVENTS" && aws_guardduty_detector_feature.storage[0].status == "ENABLED"
    error_message = "Something must look for strange downloads."
  }

  assert {
    condition     = alltrue([for word in ["GuardDuty Finding", "Root", "MFAUsed"] : strcontains(aws_cloudwatch_event_rule.alarm["alarm ap-southeast-1"].event_pattern, word)])
    error_message = "The alarm must also ring for strange behaviour and risky logins."
  }
}

run "old_invoices" {
  command = plan

  assert {
    condition     = one(aws_s3_bucket_lifecycle_configuration.invoices.rule[0].expiration).days >= 6 * 365 && one(aws_s3_bucket_lifecycle_configuration.invoices.rule[0].expiration).days <= 8 * 365
    error_message = "Invoices must stay long enough for the tax office, and not forever."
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
