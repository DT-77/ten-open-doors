# Before and after

| | Before | After |
|---|---|---|
| Problems Checkov reports | 30 | 0 |
| Exceptions with a written reason | 0 | 19 |
| Checks passed in Checkov | 33 | 142 |
| Problems Trivy reports | 13 | 14, all decided before |
| Own rules broken | 3 | 0 |
| Mistakes both scanners missed | 2 | 0 |

Of the 30 problems, 26 are repaired or gone, and 4 are accepted. The other 15 exceptions belong to parts that are new.

## Visitors without a key

The rules for the invoices were taken from the Terraform code and given to [SeaweedFS](https://github.com/seaweedfs/seaweedfs), a real storage program that understands them.

| | Before | After |
|---|---|---|
| Can someone without any key open an invoice? | yes | no |
| Can the owner make the invoices public by mistake? | yes | no |
| Do invoices stay open that were public before? | yes | no |
| Does the storage answer without encryption? | yes | no |

## People and servers with a key

Both versions were built on [LocalStack](https://www.localstack.cloud), a stand-in for AWS that checks access rules. Then a stranger, the web server and the owner tried these things:

| | Before | After |
|---|---|---|
| Can a stranger with another AWS account open an invoice? | yes | no |
| Can the web server read an invoice? | yes | yes |
| Can the web server save an invoice? | yes | yes |
| Can the web server delete an invoice? | yes | no |
| Can the web server make new users for the account? | yes | no |
| Can the owner delete the audit trail? | there is no log | no |
| Does the alarm ring when someone stops the audit trail? | there is no alarm | yes |
| Does the second alarm ring when someone switches off the first? | there is no alarm | yes |
| Changes by hand that are noticed and undone | 1 of 3 | 3 of 3 |

- **Checked first:** in both tests, a stranger must get in when the bucket is public, and stay out when it is private. Otherwise the test stops, because a refusal would prove nothing.
- **Changes by hand:** an open port, extra rights for the server, and a public bucket. Terraform only notices changes to parts that it manages. A whole new bucket made by hand stays unseen.
- **The alarms:** they got made-up events. The first rang for stopping the audit trail, and stayed quiet for a harmless change. Then it was switched off, and the second reported that. Sending the mails was not tried.

## Building and deleting

Both versions were built and deleted on [Moto](https://github.com/getmoto/moto), a program that pretends to be AWS on your own computer.

| | Before | After |
|---|---|---|
| Parts that were built | 16 | 76 |
| Does a second look find nothing to change? | yes | yes |
| Parts left after deleting | 0 | 0 |
| Is an invoice safe from deleting by accident? | yes | yes |
| Can everything still be deleted on purpose? | no switch for it | yes |

- **Not counted as a change:** Moto forgets the descriptions of firewall rules, and the rules for swapping servers.
- **Not deleted in a real account:** logs that are still locked. They stay until their days are over.

All three programs copy how AWS answers, but none of them is AWS. They don't prove that the servers, the certificate, the logs or remote login work in a real account.
