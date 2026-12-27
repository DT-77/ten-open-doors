# Real cases in Singapore

Kelip Lighting is made up, but its mistakes are not. These 8 companies lost or exposed customer data in a cloud. Everything in this table comes from the decisions of the PDPC, the privacy office of Singapore.

| Company | What went wrong | Same mistake here | People affected | Decided |
|---|---|---|---|---|
| **SpeeDoc**, doctors at home | The storage was set up wrongly, so anyone could have opened names, phone numbers and some test results. | [1](1-what-to-fix-first.md) | 12,652 | [2022](https://www.pdpc.gov.sg/organisations/regulations-decisions/enforcement-decisions/voluntary-undertaking-by-speedoc-pte-ltd) |
| **Crawfort**, loans | During a hurried move, the storage with identity cards and payslips was open to the internet for a week. The data was later for sale. | [1](1-what-to-fix-first.md) | 5,421 | [2022](https://www.pdpc.gov.sg/-/media/files/pdpc/pdf-files/commissions-decisions/decision---crawfort-pte-ltd---070622.pdf) |
| **Commeasure (RedDoorz)**, hotel bookings | A key to the live customer database was inside an old Android app that everyone could download. | [2](1-what-to-fix-first.md) | 5,892,843 | [2021](https://www.pdpc.gov.sg/-/media/Files/PDPC/PDF-Files/Commissions-Decisions/Decision---Commeasure-Pte-Ltd---15092021.pdf) |
| **E-Commerce Enablers (ShopBack)**, cashback | A key that could do everything was saved in the code. It was taken out two days later, but stayed visible in the history and kept working for 15 months. | [2](1-what-to-fix-first.md), [3](1-what-to-fix-first.md) | 1,457,637 | [2023](https://www.pdpc.gov.sg/-/media/Files/PDPC/PDF-Files/Commissions-Decisions/Decision---Ecommerce-Enablers.pdf) |
| **RedMart**, groceries | Someone took over a GitHub account and found a powerful key in the code. It led to a second key, and that one could make new servers. | [2](1-what-to-fix-first.md), [3](1-what-to-fix-first.md) | 898,791 | [2022](https://www.pdpc.gov.sg/-/media/Files/PDPC/PDF-Files/Commissions-Decisions/Decision---RedMart-Limited---28102022.pdf) |
| **MyRepublic**, phone and internet | A key to the storage with copies of identity cards was in the code of the website, and a page with technical information showed it. | [2](1-what-to-fix-first.md) | 79,388 | [2022](https://pdpc.gov.sg/-/media/Files/PDPC/PDF-Files/Commissions-Decisions/Decision---MyRepublic-Ltd---05082022.pdf) |
| **Sendtech**, home services | A key from 2015 was never changed, and former developers could still have it in their copy of the code. With it, someone got the rights of an administrator. | [2](1-what-to-fix-first.md), [3](1-what-to-fix-first.md) | 67,597 | [2021](https://www.pdpc.gov.sg/-/media/Files/PDPC/PDF-Files/Commissions-Decisions/Decision---Sendtech-Pte-Ltd---220721.pdf) |
| **People Central**, software for HR | Remote login to the cloud servers was open to the whole internet, without a second step. The website also had weak spots. Databases were deleted, and data was for sale. | [5](1-what-to-fix-first.md) | 119,765 | [2025](https://www.pdpc.gov.sg/organisations/regulations-decisions/enforcement-decisions/breach-of-the-protection-obligation-by-people-central-pte-ltd) |

## How often

| | Mistake | Cases |
|---|---|---|
| 1 | Anyone can open the customer invoices | 2 |
| 2 | A key to the invoices lies in the code | 5 |
| 3 | The web server may do everything in the account | 3 |
| 5 | Remote login is open to the whole internet | 1 |

The other mistakes don't show up as a cause. They decide how bad it gets, and how soon someone notices.

## What this changed in the project

- **A new number 2.** A key in the code caused 5 of the 8 cases. The first version of this project did not have that mistake at all.
- **A stolen key is useless elsewhere.** Those attackers used the keys from outside. Here a key only works on the private road to the storage.
- **Someone looks for strange behaviour.** RedMart, Crawfort and People Central have one thing in common: their data was offered for sale. Now GuardDuty looks for unusual downloads while they happen.
- **Risky logins send a message:** the main login of the account, and every login without a second step.
- **Old invoices are deleted** after seven years. What is gone can't be stolen.

## What it does not cover

- **Most attacks are of another kind.** One [list of 83 cases in Singapore](https://www.sgai.sg/en/blog/singapore-data-breaches-2026-how-they-happened) gives the cause of 55. Ransomware leads with 17, then a supplier that was attacked with 12, and stolen or weak passwords with 10. Open cloud storage is there once. That list is not official, and was read on 27 December 2026.
- **Many causes are not known yet.** The attacks of late 2026 are still being investigated, so they are not in the table.
- **The table is not complete.** It holds the decisions that were found and that name a mistake in a cloud.
