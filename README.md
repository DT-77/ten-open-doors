# Ten Open Doors

A small company puts its website and its customer invoices in the cloud, and makes ten well-known mistakes. This project finds them, decides what to fix first, repairs them in Terraform and scans again.

**Try the doors yourself:** [dt-77.github.io/ten-open-doors](https://dt-77.github.io/ten-open-doors/). Open and close them, choose an attacker, and see what that person still gets.

![Before: anyone can open the invoices and the server may do everything. After: visitors only reach a load balancer, two hidden servers use closed invoices, and the audit trail is locked](docs/before-after.svg)

## The result

| | Before | After |
|---|---|---|
| Problems Checkov reports | 32 | **0** |
| Exceptions with a written reason | 0 | **20** |
| Problems Trivy reports | 14 | **14, all decided before** |
| Mistakes both scanners missed | 3 | **0** |
| Can someone without any key open an invoice? | yes | **no** |
| Can someone who sees the code open an invoice? | yes | **no key to find** |
| Does a stolen key of the server work somewhere else? | yes | **no** |
| Can the web server make new users? | yes | **no** |
| Can the owner delete the audit trail? | no log | **no** |
| Can the website read and save invoices? | yes | **yes** |

**Read next:** the [one-page report](REPORT.md), [what to fix first](results/1-what-to-fix-first.md), [what is left and why](results/3-what-is-left.md), or [real cases in Singapore](results/4-real-cases.md).

## Real companies made these mistakes

Eight decisions of the PDPC, the privacy office of Singapore, are about mistakes in a cloud. They changed this project:

- **The most common cause was missing here.** In five of the eight, someone used a cloud key that was left in code, in an app or with old employees. It is now number 2.
- **A stolen key is useless elsewhere.** The key of the server only works on the private road to the storage.
- **Strange behaviour is noticed.** GuardDuty looks for unusual downloads, and risky logins send a message.
- **What it doesn't cover:** most attacks in Singapore are of another kind, such as ransomware and attacked suppliers. The [cases](results/4-real-cases.md) say more.

## What was tested, and what was not

- **Scanned:** the code of both versions, with two scanners (Checkov and Trivy) and five own rules.
- **Tried without a key:** the rules for the invoices, on SeaweedFS, a real storage program.
- **Tried with a key:** a stranger, the web server and the owner, on LocalStack. It is a stand-in for AWS that checks access rules. The key in the code, a stolen key, an overwritten invoice, the locked audit trail, both alarms and changes by hand were tried there too.
- **Built and deleted:** both versions, on Moto, a simpler stand-in.
- **Website:** its [setup script](after/website/setup.sh) ran in a container with Amazon Linux and gave an encrypted page. It never ran behind the load balancer.
- **Not tested:** a real cloud, and GuardDuty, which none of the stand-ins can really do. It is not proven that the private road, the servers, the certificate, remote login, the weekly updates, the mails or the logs work in a real AWS account. AWS itself [recommends a locked bucket](https://docs.aws.amazon.com/prescriptive-guidance/latest/security-reference-architecture/log-archive.html) for the audit trail, but here it was never tried, so check that first.

## What is in the repaired setup

- **Way in:** a load balancer on port 443 is the only part that visitors can reach.
- **Servers:** two small Linux machines in two buildings, without a public address and without a way to the internet. One that stops answering is replaced.
- **Storage:** one closed bucket with the invoices. Old versions stay for 90 days, and an invoice is deleted after seven years.
- **Access:** the servers may read and save invoices, and nothing more. There are no users and no lasting keys.
- **Audit trail:** who changed what, and who opened an invoice. Nobody can delete it for 30 days.
- **Other logs:** who visited the website, and which computers talked to the network. These are not locked, so an owner can still delete them.
- **Strange behaviour:** GuardDuty looks for unusual downloads, stolen server keys and data hidden in name lookups. It reports them, and doesn't stop them.
- **Alarms:** a mail when someone opens something, gives away rights, logs in with only a password or stops the audit trail, and when a server is down. There are two alarms that watch each other, because one that is switched off can't report that.
- **Updates:** every server is replaced after a week by a new one with the newest Amazon Linux.

Compare [before/](before) and [after/](after) file by file to see each repair.

## How it decides

Two questions make the order:

- **Who can use the mistake?** Anyone today, someone after one more mistake, or nobody directly.
- **What do they get?** Everything, a part of it, or little.

The first question counts more. When two are equal, the one that happened more often in the real cases goes first. The order was then [compared with the severity that AWS gives](results/1-what-to-fix-first.md#does-aws-agree-with-this-order). Four of the top five agree, and four differences are explained.

## What I learned from it

- **Two scanners see more than one.** Checkov passes a rule that lets all traffic out, and Trivy reports it. Trivy says nothing about a server that may do everything, and Checkov does.
- **No scanner sees what isn't there.** Both check an audit trail that exists, but don't say that one is missing. They also don't mention the key in the start script.
- **Order matters.** With only four repairs, there is one choice that keeps strangers away from the invoices and everyone out of the account. It is the top four of the list. A [test](tests/attack.test.js) tries all 210 choices.
- **So the gaps need their own rules.** Five [rules for Checkov](checks/kelip.py) look at every part, also at parts added later. [Terraform tests](after/tests/rules.tftest.hcl) check what must keep working. To test the tests, twenty-four mistakes are put back and five bad parts are added, and each one is noticed.
- **A stand-in can fool you.** Moto refused the stranger, but only because it refuses everyone. LocalStack let in anyone without a key, even to a private bucket. So the tests first check that a refusal means something.
- **Only trying it out shows some mistakes.** After one change, the second alarm never rang again. Both scanners and the Terraform tests were happy. The attack test on LocalStack found it.
- **Some mistakes only show in the documentation.** AWS may [replace the rules of a log bucket](https://docs.aws.amazon.com/vpc/latest/userguide/flow-logs-s3-permissions.html) when a network log starts. No scanner and no stand-in said so. Now the rules are the ones from AWS, word for word, and a test keeps them that way.
- **Zero problems is a choice.** Twenty warnings are switched off, because the repair costs more than it helps such a small company. Each one has its reason next to the code.

## Try it

You need [Terraform](https://developer.hashicorp.com/terraform/install) 1.17, [Trivy](https://github.com/aquasecurity/trivy/releases/tag/v0.77.0) 0.77.0 and Python 3.12. With Node.js, the page is tested too. No cloud account, no costs.

```
pip install --require-hashes -r requirements-scan.txt
terraform -chdir=after init
python cloud.py scan
python cloud.py report
terraform -chdir=after test
python -m unittest discover tests
```

To build and delete both versions on Moto, use a second Python environment, because the two tools need different versions of the same packages:

```
pip install --require-hashes -r requirements-practice.txt
terraform -chdir=before init
python cloud.py practice
```

The other two tests run in that same environment and need Docker. `access.py` also needs a LocalStack account, which is free for students. Save its key in `LOCALSTACK_AUTH_TOKEN`, never in the code:

```
python nokey.py
python access.py
```

## Before you use a real account

- **Never use `before/`.** It is unsafe on purpose, and it only accepts the example account number from the AWS documentation.
- **It costs money,** about 65 dollars a month, plus a little for logs and GuardDuty. Set a spending alert first.
- **Give it your own details:** `account_id`, `domain` and `alarm_email`. Don't save them in the code.
- **Protect the owner's login** with a second step, and don't make users with lasting keys.
- **GuardDuty already on?** Add `-var="guardduty=false"`, because an account can have only one.
- **Only trying it out?** Add `-var="lock_days=0"`. A locked audit trail can't be deleted by anyone until its days are over, and neither can its bucket.
- **Start with the certificate.** Terraform shows a record. Add it to your domain, then build the rest:

```
terraform -chdir=after apply -target=aws_acm_certificate.web
terraform -chdir=after apply
```

- **Look for changes by hand** from time to time. The code 2 at the end means that something differs:

```
terraform -chdir=after plan -detailed-exitcode
```

- **Deleting takes two steps,** so that invoices don't disappear by accident:

```
terraform -chdir=after apply -var="allow_delete=true"
terraform -chdir=after destroy -var="allow_delete=true"
```

- **More than one person?** [backend.tf.example](after/backend.tf.example) keeps Terraform's memory in a bucket and locks it while someone is working.

## Good to know

- **Made up:** the company, Kelip Lighting, and its invoices. The [eight cases](results/4-real-cases.md) are real, with links to the official decisions.
- **Planted:** the ten mistakes were put in on purpose, so finding them was easier than in a real company.
- **The logs live in the same AWS account.** The audit trail is locked, but a separate account would be stronger.
- **Pinned:** the tools have fixed versions with fingerprints. In 2026, attackers put bad code into releases of two scanners, Trivy and KICS. The Trivy version here is a later one.
- An AI model helped to build this project and to write the texts.

**What is used:** Terraform, AWS, Checkov, Trivy, LocalStack, Moto, SeaweedFS, Python, JavaScript and GitHub Actions.
