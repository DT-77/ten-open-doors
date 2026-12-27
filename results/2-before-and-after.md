# Before and after

| | Before | After |
|---|---|---|
| Problems the scanner reports | 30 | 0 |
| Exceptions with a written reason | 0 | 12 |
| Checks passed | 33 | 74 |
| Mistakes the scanner missed | 3 | 0 |

Of the 30 problems, 25 are repaired and 5 are accepted. The other 7 exceptions belong to parts that are new, mostly the logs.

## On the pretend cloud

Both versions were built and deleted on [Moto](https://github.com/getmoto/moto), a program that pretends to be AWS on your own computer.

| | Before | After |
|---|---|---|
| Parts that were built | 16 | 27 |
| Does a second look find nothing to change? | yes | yes |
| Parts left after deleting | 0 | 0 |
| Is an invoice safe from deleting by accident? | yes | yes |
| Can everything still be deleted on purpose? | no switch for it | yes |

Moto copies how AWS answers, but it is not AWS. It does not prove that the server, the logs or the rules work in a real account.
