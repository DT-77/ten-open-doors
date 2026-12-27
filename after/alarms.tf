# A message within minutes when someone does one of these things.
# AWS reports changes to users and rights only in us-east-1, so there is a rule in both places.
locals {
  dangerous = {
    "detail-type" = ["AWS API Call via CloudTrail"]
    detail = {
      eventName = [
        # switching off the logs
        "StopLogging", "DeleteTrail", "UpdateTrail", "PutEventSelectors", "DeleteFlowLogs",
        # opening the storage
        "PutBucketPolicy", "DeleteBucketPolicy", "PutBucketAcl", "PutBucketPublicAccessBlock", "DeleteBucketPublicAccessBlock",
        # opening the network
        "AuthorizeSecurityGroupIngress", "AuthorizeSecurityGroupEgress", "ModifySecurityGroupRules",
        # giving away rights
        "CreateUser", "CreateAccessKey", "AttachRolePolicy", "PutRolePolicy", "AttachUserPolicy", "PutUserPolicy", "UpdateAssumeRolePolicy",
      ]
    }
  }
}

resource "aws_sns_topic" "alarm" {
  #checkov:skip=CKV_AWS_26:The messages say who changed what, and hold no customer data. An own key costs money every month.
  for_each = toset(["ap-southeast-1", "us-east-1"])
  region   = each.key
  name     = "kelip-alarm"
}

resource "aws_sns_topic_policy" "alarm" {
  for_each = aws_sns_topic.alarm
  region   = each.key
  arn      = each.value.arn

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Sid       = "OnlyTheAlarmsOfThisAccount"
      Effect    = "Allow"
      Principal = { Service = ["events.amazonaws.com", "cloudwatch.amazonaws.com"] }
      Action    = "sns:Publish"
      Resource  = each.value.arn
      Condition = { StringEquals = { "aws:SourceAccount" = var.account_id } }
    }]
  })
}

# AWS first sends a mail with a link. No alarm arrives before you have clicked it.
resource "aws_sns_topic_subscription" "alarm" {
  for_each  = var.alarm_email == "" ? {} : aws_sns_topic.alarm
  region    = each.key
  topic_arn = each.value.arn
  protocol  = "email"
  endpoint  = var.alarm_email
}

resource "aws_cloudwatch_event_rule" "dangerous" {
  for_each      = aws_sns_topic.alarm
  region        = each.key
  name          = "kelip-dangerous-change"
  description   = "Someone opened something, gave away rights, or switched off the logs"
  event_pattern = jsonencode(local.dangerous)
}

resource "aws_cloudwatch_event_target" "dangerous" {
  for_each = aws_sns_topic.alarm
  region   = each.key
  rule     = aws_cloudwatch_event_rule.dangerous[each.key].name
  arn      = each.value.arn
}

resource "aws_cloudwatch_metric_alarm" "website" {
  alarm_name          = "kelip-website"
  alarm_description   = "A web server does not answer"
  namespace           = "AWS/ApplicationELB"
  metric_name         = "UnHealthyHostCount"
  statistic           = "Maximum"
  comparison_operator = "GreaterThanThreshold"
  threshold           = 0
  period              = 60
  evaluation_periods  = 3
  treat_missing_data  = "breaching"
  alarm_actions       = [aws_sns_topic.alarm["ap-southeast-1"].arn]
  ok_actions          = [aws_sns_topic.alarm["ap-southeast-1"].arn]

  dimensions = {
    LoadBalancer = aws_lb.web.arn_suffix
    TargetGroup  = aws_lb_target_group.web.arn_suffix
  }
}
