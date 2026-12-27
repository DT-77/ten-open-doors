# Rules only stop what someone thought of before. GuardDuty looks for behaviour that is not normal here,
# such as many downloads at once, a server key used somewhere else, or data hidden in name lookups.
# What it finds goes out through the alarms in alarms.tf.
resource "aws_guardduty_detector" "main" {
  #checkov:skip=CKV2_AWS_3:This check is for companies with many accounts. There is only one here.
  count                        = var.guardduty ? 1 : 0
  enable                       = true
  finding_publishing_frequency = "FIFTEEN_MINUTES"
}

resource "aws_guardduty_detector_feature" "storage" {
  count       = var.guardduty ? 1 : 0
  detector_id = aws_guardduty_detector.main[0].id
  name        = "S3_DATA_EVENTS"
  status      = "ENABLED"
}
