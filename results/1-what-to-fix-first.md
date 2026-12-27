# What to fix first

Checkov 3.4.15 found 32 problems in [before/](../before), and Trivy 0.77.0 found 14. Neither puts them in a useful order, so two questions decide: who can use the mistake, and how much do they get?

| | Problem | Who can use it? | What do they get? | Found by | What AWS says |
|---|---|---|---|---|---|
| 1 | Anyone can open the customer invoices | Anyone, today | Everything | Checkov (6) + Trivy (4) | Critical |
| 2 | A key to the invoices lies in the code | After one more mistake | Everything | Checkov (2) + Trivy (1) + hand | Medium |
| 3 | The web server may do everything in the account | After one more mistake | Everything | Checkov (9) | High |
| 4 | The server gives its keys to a simple request | After one more mistake | Everything | Checkov (1) + Trivy (1) | High |
| 5 | Remote login is open to the whole internet | After one more mistake | Part of it | Checkov (1) + Trivy (1) | High |
| 6 | Pages and files travel without encryption | After one more mistake | Part of it | Checkov (1) + hand | Medium |
| 7 | Nobody would know that something happened | Makes other trouble worse | Everything | Checkov (1) + Trivy (1) + hand | High |
| 8 | A deleted invoice is gone for good | Makes other trouble worse | Everything | Checkov (2) + Trivy (1) | Low |
| 9 | The server may send anything to anywhere | Makes other trouble worse | Part of it | Trivy (1) + hand | No check for this |
| 10 | Loose standard settings | Makes other trouble worse | Little | Checkov (4) + Trivy (2) | High |

The other findings, 5 from Checkov and 2 from Trivy, are not worth their price here. They are in [what is left](3-what-is-left.md).

## Does AWS agree with this order?

Mostly. AWS gives its own checks a severity in [Security Hub](https://docs.aws.amazon.com/securityhub/latest/userguide/securityhub-controls-reference.html). Four of the first five are Critical or High there too. AWS judges each mistake alone, and does not know this company. That explains the differences:

- **A key to the invoices lies in the code:** Medium at AWS, second here. AWS only asks if a key is older than 90 days, not where it lies.
- **Nobody would know that something happened:** High at AWS, seventh here. Logs matter a lot, but they stop nobody. The six above it let someone in or let them do more.
- **A deleted invoice is gone for good:** Low at AWS, eighth here. AWS does not know that this bucket holds the only copy of the invoices.
- **Loose standard settings:** High at AWS, last here. The open default group is a trap, but nothing uses it today.

## 1. Anyone can open the customer invoices

- **Why here:** It needs no password and no skill, only the address of a file.
- **Repair:** The rule that lets everyone in is gone, and AWS now refuses any new rule that would.
- **Seen in Singapore:** Crawfort, SpeeDoc. See the [real cases](4-real-cases.md).
- **Checkov:** CKV2_AWS_6, CKV_AWS_53, CKV_AWS_54, CKV_AWS_55, CKV_AWS_56, CKV_AWS_70
- **Trivy:** AWS-0086, AWS-0087, AWS-0091, AWS-0093
- **AWS:** S3.2, Critical

## 2. A key to the invoices lies in the code

- **Why here:** The key works from anywhere and never expires. Code gets copied to laptops, old employees and GitHub. In the real cases, this happened most.
- **Repair:** There is no key any more. AWS gives the servers a new one every few hours, and it only works on our own road to the storage. A new user or key sets off the alarm.
- **Seen in Singapore:** MyRepublic, RedMart, E-Commerce Enablers (ShopBack), Sendtech, Commeasure (RedDoorz). See the [real cases](4-real-cases.md).
- **What was missed:** Both scanners say something about the user, and nothing about the key. Terraform only fills it in while building, so a search for passwords in the code finds nothing either.
- **Checkov:** CKV_AWS_273, CKV_AWS_40
- **Trivy:** AWS-0143
- **AWS:** IAM.3, Medium

## 3. The web server may do everything in the account

- **Why here:** One mistake on the website and the whole account is lost. It goes before the next one, because it makes every other mistake on the server smaller.
- **Repair:** The servers may read and save invoices, and use remote login. Nothing else. Rights that someone adds by hand show up in the next plan.
- **Seen in Singapore:** RedMart, E-Commerce Enablers (ShopBack), Sendtech. See the [real cases](4-real-cases.md).
- **Checkov:** CKV2_AWS_40, CKV_AWS_286, CKV_AWS_287, CKV_AWS_288, CKV_AWS_289, CKV_AWS_290, CKV_AWS_355, CKV_AWS_62, CKV_AWS_63
- **AWS:** IAM.1, High

## 4. The server gives its keys to a simple request

- **Why here:** A website that can be tricked into opening an address gives away the keys of the server. With problem 3, those keys open everything.
- **Repair:** The keys now need a token first (IMDSv2), and the answer can't leave the server. A key that is stolen anyway doesn't work anywhere else.
- **Checkov:** CKV_AWS_79
- **Trivy:** AWS-0028
- **AWS:** EC2.8, High

## 5. Remote login is open to the whole internet

- **Why here:** Everyone can knock on this door, all day. They still need a key or a weakness in the login program.
- **Repair:** The door is gone, and the servers have no public address any more. Login goes through AWS Session Manager, over a private road.
- **Seen in Singapore:** People Central. See the [real cases](4-real-cases.md).
- **Checkov:** CKV_AWS_24
- **Trivy:** AWS-0107
- **AWS:** EC2.13, High

## 6. Pages and files travel without encryption

- **Why here:** Someone on the same network, such as public Wi-Fi, can read along.
- **Repair:** The website only answers on port 443, the way to the servers is encrypted too, and the buckets refuse connections without encryption.
- **What was missed:** The bucket also accepts connections without encryption. Checkov only asks about that when a bucket is opened with an ACL, and Trivy does not ask.
- **Checkov:** CKV_AWS_260
- **AWS:** S3.5, Medium

## 7. Nobody would know that something happened

- **Why here:** It lets nobody in. But after an attack, nobody can say what was taken.
- **Repair:** A trail writes down every change in the account and every invoice that is opened. For 30 days nobody can delete it, not even the owner. Dangerous changes and strange behaviour send a message.
- **What was missed:** There is no audit trail at all. Both scanners check a trail that exists, but don't say that one is missing.
- **Checkov:** CKV2_AWS_11
- **Trivy:** AWS-0178
- **AWS:** CloudTrail.1, High

## 8. A deleted invoice is gone for good

- **Why here:** One wrong click or one attacker is enough to lose the invoices.
- **Repair:** Old versions are kept for 90 days, then cleaned up.
- **Checkov:** CKV2_AWS_61, CKV_AWS_21
- **Trivy:** AWS-0090
- **AWS:** S3.14, Low

## 9. The server may send anything to anywhere

- **Why here:** It lets nobody in, but makes it easy to carry data out.
- **Repair:** The servers can't reach the internet at all. They only reach the invoices, the updates of Amazon Linux and remote login, over private roads.
- **What was missed:** Checkov 3.4.15 marks this rule as passed. A rule for all traffic has no port numbers, and without port numbers the check says yes. Trivy does report it.
- **Trivy:** AWS-0104

## 10. Loose standard settings

- **Why here:** Nothing uses them today, and the unencrypted disk holds no invoices. They are traps for whoever adds the next server.
- **Repair:** New servers get no public address by themselves, the default group lets nothing through, and the disk is encrypted. That costs nothing extra.
- **Checkov:** CKV2_AWS_12, CKV_AWS_130, CKV_AWS_135, CKV_AWS_8
- **Trivy:** AWS-0131, AWS-0164
- **AWS:** EC2.2, High
