# A message within minutes when someone does one of these things.
locals {
  dangerous = [
    # switching off the logs
    "StopLogging", "DeleteTrail", "UpdateTrail", "PutEventSelectors", "DeleteFlowLogs",
    # opening the storage
    "PutBucketPolicy", "DeleteBucketPolicy", "PutBucketAcl", "PutBucketPublicAccessBlock", "DeleteBucketPublicAccessBlock",
    # opening the network
    "AuthorizeSecurityGroupIngress", "AuthorizeSecurityGroupEgress", "ModifySecurityGroupRules",
    # giving away rights
    "CreateUser", "CreateAccessKey", "CreateLoginProfile", "AttachRolePolicy", "PutRolePolicy", "AttachUserPolicy", "PutUserPolicy", "UpdateAssumeRolePolicy",
  ]

  switching_off_alarms = [
    "DisableRule", "DeleteRule", "PutRule", "RemoveTargets",
    "DeleteTopic", "Unsubscribe", "SetTopicAttributes", "SetSubscriptionAttributes",
    "DeleteAlarms", "DisableAlarmActions",
    "DeleteDetector", "UpdateDetector", "CreateFilter",
    "DeleteRole", "DeleteRolePolicy", "PutRolePolicy", "UpdateAssumeRolePolicy",
  ]

  # Not a change, but still worth a message.
  strange = [
    # the main login of the account, which nobody needs from day to day
    { detail = { eventName = ["ConsoleLogin"], userIdentity = { type = ["Root"] } } },
    # a login with only a password
    { detail = { eventName = ["ConsoleLogin"], userIdentity = { type = ["IAMUser"] }, additionalEventData = { MFAUsed = ["No"] } } },
    # something that GuardDuty finds serious
    { "detail-type" = ["GuardDuty Finding"], detail = { severity = [{ numeric = [">=", 4] }] } },
  ]

  # An alarm that is switched off can't report that. So there are two, each with its own mails, and they watch each other.
  # AWS reports changes to users and rights only in us-east-1, so both exist in both places.
  alarms = {
    for pair in setproduct(["alarm", "guard"], ["ap-southeast-1", "us-east-1"]) : "${pair[0]} ${pair[1]}" => {
      name   = "kelip-${pair[0]}"
      region = pair[1]
      calls = {
        "detail-type" = ["AWS API Call via CloudTrail"]
        detail        = { eventName = distinct(concat(pair[0] == "alarm" ? local.dangerous : [], local.switching_off_alarms)) }
      }
      others = [for sign in local.strange : sign if pair[0] == "alarm"]
    }
  }
}

resource "aws_sns_topic" "alarm" {
  #checkov:skip=CKV_AWS_26:The messages say who changed what, and hold no customer data. An own key costs money every month.
  for_each = local.alarms
  region   = each.value.region
  name     = each.value.name
}

resource "aws_sns_topic_policy" "alarm" {
  for_each = local.alarms
  region   = each.value.region
  arn      = aws_sns_topic.alarm[each.key].arn

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Sid       = "TheWebsiteAlarmOfThisAccount"
      Effect    = "Allow"
      Principal = { Service = "cloudwatch.amazonaws.com" }
      Action    = "sns:Publish"
      Resource  = aws_sns_topic.alarm[each.key].arn
      Condition = { StringEquals = { "aws:SourceAccount" = var.account_id } }
    }]
  })
}

# AWS first sends four mails with a link. No alarm arrives before you have clicked them.
resource "aws_sns_topic_subscription" "alarm" {
  for_each  = { for key, alarm in local.alarms : key => alarm if var.alarm_email != "" }
  region    = each.value.region
  topic_arn = aws_sns_topic.alarm[each.key].arn
  protocol  = "email"
  endpoint  = var.alarm_email
}

resource "aws_cloudwatch_event_rule" "alarm" {
  for_each    = local.alarms
  region      = each.value.region
  name        = each.value.name
  description = "Something dangerous or strange happened, or someone switched off an alarm"

  # An "$or" with only one choice in it stayed quiet in the test, so the guard gets its pattern without one.
  event_pattern = length(each.value.others) == 0 ? jsonencode(each.value.calls) : jsonencode({ "$or" = concat([each.value.calls], each.value.others) })
}

resource "aws_cloudwatch_event_target" "alarm" {
  for_each   = local.alarms
  region     = each.value.region
  rule       = aws_cloudwatch_event_rule.alarm[each.key].name
  arn        = aws_sns_topic.alarm[each.key].arn
  role_arn   = aws_iam_role.send[each.value.name].arn
  depends_on = [aws_iam_role_policy.send]
}

# The right to send the messages. Amazon's own pages disagree about whether a topic may ask here which account is calling,
# and a wrong guess means that no mail ever arrives. With a role, that question doesn't come up.
# Each alarm has its own role, so breaking one doesn't silence the other.
resource "aws_iam_role" "send" {
  for_each = toset(["kelip-alarm", "kelip-guard"])
  name     = "${each.key}-sends"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Principal = { Service = "events.amazonaws.com" }
      Action    = "sts:AssumeRole"
      Condition = {
        StringEquals = { "aws:SourceAccount" = var.account_id }
        ArnLike      = { "aws:SourceArn" = "arn:aws:events:*:${var.account_id}:rule/${each.key}" }
      }
    }]
  })
}

resource "aws_iam_role_policy" "send" {
  for_each = aws_iam_role.send
  name     = "send"
  role     = each.value.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect   = "Allow"
      Action   = "sns:Publish"
      Resource = ["arn:aws:sns:ap-southeast-1:${var.account_id}:${each.key}", "arn:aws:sns:us-east-1:${var.account_id}:${each.key}"]
    }]
  })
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
  alarm_actions       = [aws_sns_topic.alarm["alarm ap-southeast-1"].arn]
  ok_actions          = [aws_sns_topic.alarm["alarm ap-southeast-1"].arn]

  dimensions = {
    LoadBalancer = aws_lb.web.arn_suffix
    TargetGroup  = aws_lb_target_group.web.arn_suffix
  }
}
