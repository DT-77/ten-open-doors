# What is left, and why

The scanner would still like 12 changes. Each one is switched off in the code, next to the part it belongs to, with this reason:

| Part | Check | Reason |
|---|---|---|
| [aws_cloudtrail.main](../after/logging.tf) | CKV2_AWS_10: Ensure CloudTrail trails are integrated with CloudWatch Logs | Live alarms are the next step. They cost extra and need someone who reads them. |
| [aws_cloudtrail.main](../after/logging.tf) | CKV_AWS_252: Ensure CloudTrail defines an SNS Topic | Nobody at this company watches messages at night. The trail is for looking back. |
| [aws_cloudtrail.main](../after/logging.tf) | CKV_AWS_35: Ensure CloudTrail logs are encrypted at rest using KMS CMKs | AWS already encrypts the logs. An own key costs money every month. |
| [aws_s3_bucket.logs](../after/logging.tf) | CKV2_AWS_62: Ensure S3 buckets should have event notifications enabled | Nothing has to react when a log is saved. |
| [aws_s3_bucket.logs](../after/logging.tf) | CKV_AWS_144: Ensure that S3 bucket has cross-region replication enabled | A second copy in another country costs money. One copy is enough for logs. |
| [aws_s3_bucket.logs](../after/logging.tf) | CKV_AWS_145: Ensure that S3 buckets are encrypted with KMS by default | AWS already encrypts every new file. An own key costs money every month. |
| [aws_s3_bucket.logs](../after/logging.tf) | CKV_AWS_18: Ensure the S3 bucket has access logging enabled | This is the bucket for logs. Logging the logs would never end. |
| [aws_instance.web](../after/server.tf) | CKV_AWS_126: Ensure that detailed monitoring is enabled for EC2 instances | Measuring every minute costs extra. Every five minutes is enough for one small website. |
| [aws_s3_bucket.invoices](../after/storage.tf) | CKV2_AWS_62: Ensure S3 buckets should have event notifications enabled | Nothing has to react when an invoice is saved. |
| [aws_s3_bucket.invoices](../after/storage.tf) | CKV_AWS_144: Ensure that S3 bucket has cross-region replication enabled | A second copy in another country costs money and moves customer data abroad. Old versions are kept instead. |
| [aws_s3_bucket.invoices](../after/storage.tf) | CKV_AWS_145: Ensure that S3 buckets are encrypted with KMS by default | AWS already encrypts every new file. An own key costs money every month and can be lost. |
| [aws_s3_bucket.invoices](../after/storage.tf) | CKV_AWS_18: Ensure the S3 bucket has access logging enabled | The audit trail in logging.tf already writes down every time an invoice is opened. |
