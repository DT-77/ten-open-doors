# What to fix first

Checkov 3.4.15 found 30 problems in [before/](../before). It gives no order, so two questions decide: who can use the mistake, and how much do they get?

| | Problem | Who can use it? | What do they get? | Found by |
|---|---|---|---|---|
| 1 | Anyone can open the customer invoices | Anyone, today | Everything | scanner (6) |
| 2 | The web server may do everything in the account | After one more mistake | Everything | scanner (9) |
| 3 | The server gives its keys to a simple request | After one more mistake | Everything | scanner (1) |
| 4 | Remote login is open to the whole internet | After one more mistake | Part of it | scanner (1) |
| 5 | Pages and files travel without encryption | After one more mistake | Part of it | scanner (1) + hand |
| 6 | Nobody would know that something happened | Makes other trouble worse | Everything | scanner (1) + hand |
| 7 | A deleted invoice is gone for good | Makes other trouble worse | Everything | scanner (2) |
| 8 | The server may send anything to anywhere | Makes other trouble worse | Part of it | hand |
| 9 | The disk of the server is not encrypted | Makes other trouble worse | Little | scanner (1) |
| 10 | Loose standard settings | Makes other trouble worse | Little | scanner (3) |

The other 5 findings are not worth their price here. They are in [what is left](3-what-is-left.md).

## 1. Anyone can open the customer invoices

- **Why here:** It needs no password and no skill, only the address of a file.
- **Repair:** The rule that lets everyone in is gone, and AWS now refuses any new rule that would.
- **Checks:** CKV2_AWS_6, CKV_AWS_53, CKV_AWS_54, CKV_AWS_55, CKV_AWS_56, CKV_AWS_70

## 2. The web server may do everything in the account

- **Why here:** One mistake on the website and the whole account is lost. It goes before the next one, because it makes every other mistake on the server smaller.
- **Repair:** The server may read and save invoices, and nothing else in the storage. A ready-made AWS policy allows remote login.
- **Checks:** CKV2_AWS_40, CKV_AWS_286, CKV_AWS_287, CKV_AWS_288, CKV_AWS_289, CKV_AWS_290, CKV_AWS_355, CKV_AWS_62, CKV_AWS_63

## 3. The server gives its keys to a simple request

- **Why here:** A website that can be tricked into opening an address gives away the keys of the server. With problem 2, those keys open everything.
- **Repair:** The keys now need a token first (IMDSv2), and the answer can't leave the server.
- **Checks:** CKV_AWS_79

## 4. Remote login is open to the whole internet

- **Why here:** Everyone can knock on this door, all day. They still need a key or a weakness in the login program.
- **Repair:** The door is gone. Login goes through AWS Session Manager, which needs no open port.
- **Checks:** CKV_AWS_24

## 5. Pages and files travel without encryption

- **Why here:** Someone on the same network, such as public Wi-Fi, can read along.
- **Repair:** The website only answers on port 443, and the bucket refuses connections without encryption.
- **What the scanner missed:** The bucket also accepts connections without encryption. Checkov only asks about that when a bucket is opened with an ACL.
- **Checks:** CKV_AWS_260

## 6. Nobody would know that something happened

- **Why here:** It lets nobody in. But after an attack, nobody can say what was taken.
- **Repair:** A trail writes down every change in the account and every invoice that is opened. The network keeps a log too.
- **What the scanner missed:** There is no audit trail at all. Checkov checks a trail that exists, but does not say that one is missing.
- **Checks:** CKV2_AWS_11

## 7. A deleted invoice is gone for good

- **Why here:** One wrong click or one attacker is enough to lose the invoices.
- **Repair:** Old versions are kept for 90 days, then cleaned up.
- **Checks:** CKV2_AWS_61, CKV_AWS_21

## 8. The server may send anything to anywhere

- **Why here:** It lets nobody in, but makes it easy to carry data out.
- **Repair:** Only port 443 is open to the outside.
- **What the scanner missed:** Checkov 3.4.15 marks this rule as passed. A rule for all traffic has no port numbers, and without port numbers the check says yes.

## 9. The disk of the server is not encrypted

- **Why here:** It only matters if someone gets a copy of the disk. The invoices are not on it.
- **Repair:** The disk is encrypted. That costs nothing extra.
- **Checks:** CKV_AWS_8

## 10. Loose standard settings

- **Why here:** Nothing uses them today. They are traps for whoever adds the next server.
- **Repair:** New servers get no public address by themselves, and the default group lets nothing through.
- **Checks:** CKV2_AWS_12, CKV_AWS_130, CKV_AWS_135
