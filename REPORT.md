# Report: the cloud setup of Kelip Lighting

27 December 2026. For the owner. Kelip Lighting is a made-up company.

**In short:** anyone on the internet could open our customer invoices. That is repaired in the plan, together with the nine other mistakes we found. Nothing has been changed in a real account yet.

| | Before | After |
|---|---|---|
| Problems Checkov reports | 32 | **0** |
| Exceptions with a written reason | 0 | **20** |
| Problems Trivy reports | 14 | **14, all decided before** |
| Mistakes both scanners missed | 3 | **0** |
| Can someone without any key open an invoice? | yes | **no** |
| Can someone who sees the code open an invoice? | yes | **no key to find** |
| Can the web server make new users? | yes | **no** |
| Can the owner delete the audit trail? | no log | **no** |
| Can the website read and save invoices? | yes | **yes** |

## The four that could not wait

| | What was wrong | What could happen | What we did |
|---|---|---|---|
| 1 | The invoices were public | Anyone reads them, without a password | Closed, and AWS refuses to open them again |
| 2 | A key to the invoices was in the code | Everyone who ever saw the code can use it, from anywhere | There is no key in the code any more |
| 3 | The web server could do everything | One mistake on the website and the whole account is lost | It can only read and save invoices |
| 4 | The server gave away its keys too easily | A tricked website hands them over | The keys need an extra step now |

Numbers 3 and 4 belong together: the fourth gives an attacker the keys, and the third makes those keys open everything.

This is not only theory. In five of eight [official decisions in Singapore](results/4-real-cases.md) about mistakes in a cloud, number 2 was the cause.

The other six are in [what to fix first](results/1-what-to-fix-first.md).

## What it costs

Prices for Singapore, for 730 hours, without tax and traffic. Checked on 27 December 2026.

| Per month, in US dollars | Before | After |
|---|---|---|
| Servers and their disks | 10 | 21 |
| Load balancer | 0 | 18 |
| Public addresses | 4 | 7 |
| Private roads for remote login | 0 | 19 |
| **Together, about** | **14** | **65** |

The logs, alarms and GuardDuty add a few cents to a few dollars, depending on use. **To save money,** one server instead of two saves about 10 dollars, and doing without remote login saves 19.

## What we left on purpose

- **No second copy in another country.** It costs money and moves customer data abroad. Deleted invoices can be brought back for 90 days instead.
- **No encryption key of our own.** AWS already encrypts the files. An own key costs money every month, and losing it means losing the invoices.
- **No web firewall.** The website has no forms and no login. When it gets one, this comes first.

All twenty are in [what is left](results/3-what-is-left.md), with what an attacker could still try.

## What we don't know yet

- The setup was scanned and tried on stand-ins for AWS on our own computer. It has not run in a real AWS account.
- We still have to see that the audit trail can write to the locked storage. AWS [recommends it](https://docs.aws.amazon.com/prescriptive-guidance/latest/security-reference-architecture/log-archive.html), but we haven't tried it.
- Changes by hand are only noticed when someone runs the check, and only for parts that are in the plan.

## Next steps

1. Decide who pays for the account, and set a spending alert.
2. Build it in a test account without the lock, and check from outside that the invoices stay closed.
3. Try the lock with one day, and see if new logs arrive.
4. Delete the test setup again, and only then plan the real one.
