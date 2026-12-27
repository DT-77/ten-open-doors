# What is left, and why

Checkov would still like 20 changes. Each one is switched off in the code, next to the part it belongs to, with this reason:

| Part | Check | Reason |
|---|---|---|
| [aws_iam_role_policy.remote_login](../after/access.tf) | CKV_AWS_290: Ensure IAM policies does not allow write access without constraints | Login channels have no name to point to. The same five rights are in the example from AWS. |
| [aws_iam_role_policy.remote_login](../after/access.tf) | CKV_AWS_355: Ensure no IAM policies documents allow "*" as a statement's resource for restrictable actions | Login channels have no name to point to. The same five rights are in the example from AWS. |
| [aws_sns_topic.alarm](../after/alarms.tf) | CKV_AWS_26: Ensure all data stored in the SNS topic is encrypted | The messages say who changed what, and hold no customer data. An own key costs money every month. |
| [aws_cloudtrail.main](../after/logging.tf) | CKV2_AWS_10: Ensure CloudTrail trails are integrated with CloudWatch Logs | The alarms in alarms.tf get the same events directly, without paying for a second copy of the logs. |
| [aws_cloudtrail.main](../after/logging.tf) | CKV_AWS_252: Ensure CloudTrail defines an SNS Topic | A message for every log file would be noise. The alarms in alarms.tf only report dangerous changes. |
| [aws_cloudtrail.main](../after/logging.tf) | CKV_AWS_35: Ensure CloudTrail logs are encrypted at rest using KMS CMKs | AWS already encrypts the logs. An own key costs money every month. |
| [aws_s3_bucket.audit](../after/logging.tf) | CKV2_AWS_62: Ensure S3 buckets should have event notifications enabled | Nothing has to react when a log is saved. |
| [aws_s3_bucket.audit](../after/logging.tf) | CKV_AWS_144: Ensure that S3 bucket has cross-region replication enabled | A second copy in another country costs money. One locked copy is enough for logs. |
| [aws_s3_bucket.audit](../after/logging.tf) | CKV_AWS_145: Ensure that S3 buckets are encrypted with KMS by default | AWS already encrypts every new file. An own key costs money every month. |
| [aws_s3_bucket.audit](../after/logging.tf) | CKV_AWS_18: Ensure the S3 bucket has access logging enabled | This is the bucket for logs. Logging the logs would never end. |
| [aws_s3_bucket.logs](../after/logging.tf) | CKV2_AWS_62: Ensure S3 buckets should have event notifications enabled | Nothing has to react when a log is saved. |
| [aws_s3_bucket.logs](../after/logging.tf) | CKV_AWS_144: Ensure that S3 bucket has cross-region replication enabled | A second copy in another country costs money. One copy is enough for logs. |
| [aws_s3_bucket.logs](../after/logging.tf) | CKV_AWS_145: Ensure that S3 buckets are encrypted with KMS by default | AWS already encrypts every new file. An own key costs money every month. |
| [aws_s3_bucket.logs](../after/logging.tf) | CKV_AWS_18: Ensure the S3 bucket has access logging enabled | This is the bucket for logs. Logging the logs would never end. |
| [aws_s3_bucket.invoices](../after/storage.tf) | CKV2_AWS_62: Ensure S3 buckets should have event notifications enabled | Nothing has to react when an invoice is saved. |
| [aws_s3_bucket.invoices](../after/storage.tf) | CKV_AWS_144: Ensure that S3 bucket has cross-region replication enabled | A second copy in another country costs money and moves customer data abroad. Old versions are kept instead. |
| [aws_s3_bucket.invoices](../after/storage.tf) | CKV_AWS_145: Ensure that S3 buckets are encrypted with KMS by default | AWS already encrypts every new file. An own key costs money every month and can be lost. |
| [aws_s3_bucket.invoices](../after/storage.tf) | CKV_AWS_18: Ensure the S3 bucket has access logging enabled | The audit trail in logging.tf already writes down every time an invoice is opened. |
| [aws_guardduty_detector.main[0]](../after/watch.tf) | CKV2_AWS_3: Ensure GuardDuty is enabled to specific org/region | This check is for companies with many accounts. There is only one here. |
| [aws_lb.web](../after/website.tf) | CKV2_AWS_28: Ensure public facing ALB are protected by WAF | A web firewall costs extra every month. This page has no forms and no login to protect. |

Trivy reports 14 things. They are the same decisions, plus one that a website can't avoid:

| Part | Check | Reason |
|---|---|---|
| [aws_sns_topic.alarm["alarm ap-southeast-1"]](../after/alarms.tf) | AWS-0095: Unencrypted SNS topic | The messages say who changed what, and hold no customer data. An own key costs money every month. |
| [aws_sns_topic.alarm["alarm us-east-1"]](../after/alarms.tf) | AWS-0095: Unencrypted SNS topic | The messages say who changed what, and hold no customer data. An own key costs money every month. |
| [aws_sns_topic.alarm["guard ap-southeast-1"]](../after/alarms.tf) | AWS-0095: Unencrypted SNS topic | The messages say who changed what, and hold no customer data. An own key costs money every month. |
| [aws_sns_topic.alarm["guard us-east-1"]](../after/alarms.tf) | AWS-0095: Unencrypted SNS topic | The messages say who changed what, and hold no customer data. An own key costs money every month. |
| [aws_cloudtrail.main](../after/logging.tf) | AWS-0015: CloudTrail should use Customer managed keys to encrypt the logs | AWS already encrypts the logs. An own key costs money every month. |
| [aws_cloudtrail.main](../after/logging.tf) | AWS-0162: CloudTrail logs should be stored in S3 and also sent to CloudWatch Logs | The alarms get the same events directly, without paying for a second copy of the logs. |
| [aws_s3_bucket.audit](../after/logging.tf) | AWS-0089: S3 Bucket Logging | The audit trail already writes down who opens an invoice. Logging the logs would never end. |
| [aws_s3_bucket.audit](../after/logging.tf) | AWS-0132: S3 encryption should use Customer Managed Keys | AWS already encrypts every new file. An own key costs money every month. |
| [aws_s3_bucket.audit](../after/logging.tf) | AWS-0163: You should enable bucket access logging on the CloudTrail S3 bucket | This is the bucket for logs. Logging the logs would never end. |
| [aws_s3_bucket.logs](../after/logging.tf) | AWS-0089: S3 Bucket Logging | The audit trail already writes down who opens an invoice. Logging the logs would never end. |
| [aws_s3_bucket.logs](../after/logging.tf) | AWS-0132: S3 encryption should use Customer Managed Keys | AWS already encrypts every new file. An own key costs money every month. |
| [aws_s3_bucket.invoices](../after/storage.tf) | AWS-0089: S3 Bucket Logging | The audit trail already writes down who opens an invoice. Logging the logs would never end. |
| [aws_s3_bucket.invoices](../after/storage.tf) | AWS-0132: S3 encryption should use Customer Managed Keys | AWS already encrypts every new file. An own key costs money every month. |
| [aws_lb.web](../after/website.tf) | AWS-0053: Load balancer is exposed to the internet | A website has to be reachable. Only the load balancer is, and only on port 443. |

## What an attacker could still try

- **Break in through the website and read invoices.** The web servers must be able to read them, so whoever controls a server can too. GuardDuty looks for downloads that are not normal, but it reports them and doesn't stop them.
- **Smuggle data out in small pieces.** The servers can't reach the internet, but they can still look up names, and the road for remote login doesn't check which account is on the other side. Both are slow ways out, and GuardDuty looks for the first.
- **Take over the owner's account and stop new logs.** The old audit trail stays for 30 days, and a message goes out. The other logs are not locked. A separate AWS account for all logs would be stronger.
- **Take over the owner's account and delete the invoices, old versions included.** Only a copy in a separate account would survive that.
- **Switch off both alarms within a few minutes.** Then no message goes out, because AWS needs some minutes to report a change. The audit trail still shows it.
- **Overload the website.** There are two servers and AWS stops the simplest attacks, but there is no web firewall.
