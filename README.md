# Cloud before and after

A small company puts its website and its customer invoices in the cloud, and makes ten well-known mistakes. This project finds them, decides what to fix first, repairs them in Terraform and scans again.

![Before: anyone can open the invoices and the server may do everything. After: one encrypted way in, closed invoices, and logs](docs/before-after.svg)

## The result

| | Before | After |
|---|---|---|
| Problems the scanner reports | 30 | **0** |
| Exceptions with a written reason | 0 | **12** |
| Mistakes the scanner missed | 3 | **0** |
| Can a stranger open an invoice? | yes | **no** |
| Can the web server make new users? | yes | **no** |
| Can the website read and save invoices? | yes | **yes** |

**Read next:** the [one-page report](REPORT.md), [what to fix first](results/1-what-to-fix-first.md), or [what is left and why](results/3-what-is-left.md).

## What was tested, and what was not

- **Scanned:** the Terraform code of both versions, with Checkov.
- **Tried as a stranger and as the web server:** both versions, on LocalStack. It is a stand-in for AWS that runs on your own computer and checks access rules.
- **Built and deleted:** both versions, on Moto, a simpler stand-in.
- **Not tested:** a real cloud. Nothing here has run in a real AWS account, so it is not proven that the server, the remote login or the logs work there.
- **Only checked in the code:** two repairs that both stand-ins ignore, "block public access" and "only encrypted connections". The stranger had a different AWS account; one without any account could not be tried.
- **Not included:** the website itself. The server is empty.

## What is in the setup

- **Network:** one part that the internet can reach, and rules for what may go in and out.
- **Server:** one small Linux machine for the website.
- **Storage:** one bucket with the invoices.
- **Access:** what the server may do in the account.
- **Logs:** only in the repaired version.

Compare [before/](before) and [after/](after) file by file to see each repair.

## How it decides

The free scanner gives a list without an order. Two questions make the order:

- **Who can use the mistake?** Anyone today, someone after one more mistake, or nobody directly.
- **What do they get?** Everything, a part of it, or little.

The first question counts more. That is why the open invoices come before the server with too many rights.

## What I learned from it

- **A scanner can't see what isn't there.** It checks an audit trail that exists, but says nothing when there is none.
- **"Passed" can be wrong.** Checkov 3.4.15 passes a rule that lets all traffic out, because it looks for port numbers and such a rule has none.
- **So the gaps need their own tests.** Eight small [Terraform rules](after/tests/rules.tftest.hcl) cover them. To check the rules, nine mistakes are put back one by one, and each one is noticed.
- **A stand-in can fool you.** Moto refused the stranger, but only because it refuses everyone. LocalStack let in anyone without a key, even to a private bucket. So the [access test](access.py) first checks that a refusal means something.
- **Zero problems is a choice.** Twelve warnings are switched off, because the repair costs more than it helps such a small company. Each one has its reason next to the code.

## Try it

You need [Terraform](https://developer.hashicorp.com/terraform/install) 1.17 and Python 3.12. No cloud account, no costs.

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

The access test runs in that same environment. It also needs Docker and a LocalStack account, which is free for students. Save its key in `LOCALSTACK_AUTH_TOKEN`, never in the code:

```
python access.py
```

## Before you use a real account

- **Never use `before/`.** It is unsafe on purpose, and it only accepts the example account number from the AWS documentation.
- **It costs money.** Set a spending alert first.
- **`after/` needs your account number** before it does anything: `-var="account_id=..."`. Don't save that number in the code.
- **Deleting takes two steps,** so that invoices don't disappear by accident. Both were tried on Moto:

```
terraform -chdir=after apply -var="allow_delete=true"
terraform -chdir=after destroy -var="allow_delete=true"
```

- **More than one person?** [backend.tf.example](after/backend.tf.example) keeps Terraform's memory in a bucket and locks it while someone is working.

## Good to know

- **Made up:** the company, Kelip Lighting, and its invoices.
- **Pinned:** Terraform's AWS plugin, the scanner and its packages have fixed versions with fingerprints. In 2026, attackers put bad code into releases of two other scanners, Trivy and KICS.
- An AI model helped to build this project and to write the texts.

**What is used:** Terraform, AWS, Checkov, LocalStack, Moto, Python and GitHub Actions.
