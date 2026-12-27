# Report: the cloud setup of Kelip Lighting

27 December 2026. For the owner. Kelip Lighting is a made-up company.

**In short:** anyone on the internet could open our customer invoices. That is repaired in the plan, together with the nine other mistakes we found. Nothing has been changed in a real account yet.

| | Before | After |
|---|---|---|
| Problems the scanner reports | 30 | **0** |
| Exceptions with a written reason | 0 | **12** |
| Mistakes the scanner missed | 3 | **0** |
| Can a stranger open an invoice? | yes | **no** |
| Can the web server make new users? | yes | **no** |
| Can the website read and save invoices? | yes | **yes** |

## The three that could not wait

| | What was wrong | What could happen | What we did |
|---|---|---|---|
| 1 | The invoices were public | Anyone reads them, without a password | Closed, and AWS refuses to open them again |
| 2 | The web server could do everything | One mistake on the website and the whole account is lost | It can only read and save invoices |
| 3 | The server gave away its keys too easily | A tricked website hands them over | The keys need an extra step now |

Numbers 2 and 3 belong together: the third gives an attacker the keys, and the second makes those keys open everything.

The other seven are in [what to fix first](results/1-what-to-fix-first.md).

## What we left on purpose

- **No second copy in another country.** It costs money and moves customer data abroad. Deleted invoices can be brought back for 90 days instead.
- **No encryption key of our own.** AWS already encrypts the files. An own key costs money every month, and losing it means losing the invoices.
- **No alarms at night.** The logs are there, but nobody reads them live. This is the first thing to add when someone has time for it.

All twelve are in [what is left](results/3-what-is-left.md).

## What we don't know yet

- The setup was scanned, and tried on two stand-ins for AWS on our own computer. It has not run in a real AWS account.
- The stranger in our test had a different AWS account. Someone without any account could not be tried there.
- A scan reads the plan. It does not see what someone changes by hand later.
- The website itself was not part of this.

## Next steps

1. Decide who pays for the account, and set a spending alert.
2. Build it in a test account, and check from outside that the invoices stay closed.
3. Delete the test account's setup again, and only then plan the real one.
