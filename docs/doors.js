// Written by cloud.py report. Change problems.json or cases.json instead.
const DOORS = [
 {
  "id": "public-invoices",
  "short": "Public invoices",
  "title": "Anyone can open the customer invoices",
  "damage": 3,
  "why": "It needs no password and no skill, only the address of a file.",
  "fix": "The rule that lets everyone in is gone, and AWS now refuses any new rule that would.",
  "before": [
   "storage.tf",
   "Principal = \"*\""
  ],
  "after": [
   "storage.tf",
   "block_public_policy = true"
  ],
  "cases": [
   {
    "name": "Crawfort",
    "what": "During a hurried move, the storage with identity cards and payslips was open to the internet for a week. The data was later for sale.",
    "source": "https://www.pdpc.gov.sg/-/media/files/pdpc/pdf-files/commissions-decisions/decision---crawfort-pte-ltd---070622.pdf"
   },
   {
    "name": "SpeeDoc",
    "what": "The storage was set up wrongly, so anyone could have opened names, phone numbers and some test results.",
    "source": "https://www.pdpc.gov.sg/organisations/regulations-decisions/enforcement-decisions/voluntary-undertaking-by-speedoc-pte-ltd"
   }
  ]
 },
 {
  "id": "key-in-code",
  "short": "Key in the code",
  "title": "A key to the invoices lies in the code",
  "damage": 3,
  "why": "The key works from anywhere and never expires. Code gets copied to laptops, old employees and GitHub. In the real cases, this happened most.",
  "fix": "There is no key any more. AWS gives the servers a new one every few hours, and it only works on our own road to the storage. A new user or key sets off the alarm.",
  "before": [
   "server.tf",
   "AWS_SECRET_ACCESS_KEY=${aws_iam_access_key.website.secret}"
  ],
  "after": [
   "access.tf",
   "Condition = { StringEquals = { \"aws:SourceVpce\" = aws_vpc_endpoint.storage.id } }"
  ],
  "cases": [
   {
    "name": "MyRepublic",
    "what": "A key to the storage with copies of identity cards was in the code of the website, and a page with technical information showed it.",
    "source": "https://pdpc.gov.sg/-/media/Files/PDPC/PDF-Files/Commissions-Decisions/Decision---MyRepublic-Ltd---05082022.pdf"
   },
   {
    "name": "RedMart",
    "what": "Someone took over a GitHub account and found a powerful key in the code. It led to a second key, and that one could make new servers.",
    "source": "https://www.pdpc.gov.sg/-/media/Files/PDPC/PDF-Files/Commissions-Decisions/Decision---RedMart-Limited---28102022.pdf"
   },
   {
    "name": "E-Commerce Enablers (ShopBack)",
    "what": "A key that could do everything was saved in the code. It was taken out two days later, but stayed visible in the history and kept working for 15 months.",
    "source": "https://www.pdpc.gov.sg/-/media/Files/PDPC/PDF-Files/Commissions-Decisions/Decision---Ecommerce-Enablers.pdf"
   },
   {
    "name": "Sendtech",
    "what": "A key from 2015 was never changed, and former developers could still have it in their copy of the code. With it, someone got the rights of an administrator.",
    "source": "https://www.pdpc.gov.sg/-/media/Files/PDPC/PDF-Files/Commissions-Decisions/Decision---Sendtech-Pte-Ltd---220721.pdf"
   },
   {
    "name": "Commeasure (RedDoorz)",
    "what": "A key to the live customer database was inside an old Android app that everyone could download.",
    "source": "https://www.pdpc.gov.sg/-/media/Files/PDPC/PDF-Files/Commissions-Decisions/Decision---Commeasure-Pte-Ltd---15092021.pdf"
   }
  ]
 },
 {
  "id": "admin-server",
  "short": "Server may do everything",
  "title": "The web server may do everything in the account",
  "damage": 3,
  "why": "One mistake on the website and the whole account is lost. It goes before the next one, because it makes every other mistake on the server smaller.",
  "fix": "The servers may read and save invoices, and use remote login. Nothing else. Rights that someone adds by hand show up in the next plan.",
  "before": [
   "access.tf",
   "Action = \"*\""
  ],
  "after": [
   "access.tf",
   "Action = [\"s3:GetObject\", \"s3:PutObject\"]"
  ],
  "cases": [
   {
    "name": "RedMart",
    "what": "Someone took over a GitHub account and found a powerful key in the code. It led to a second key, and that one could make new servers.",
    "source": "https://www.pdpc.gov.sg/-/media/Files/PDPC/PDF-Files/Commissions-Decisions/Decision---RedMart-Limited---28102022.pdf"
   },
   {
    "name": "E-Commerce Enablers (ShopBack)",
    "what": "A key that could do everything was saved in the code. It was taken out two days later, but stayed visible in the history and kept working for 15 months.",
    "source": "https://www.pdpc.gov.sg/-/media/Files/PDPC/PDF-Files/Commissions-Decisions/Decision---Ecommerce-Enablers.pdf"
   },
   {
    "name": "Sendtech",
    "what": "A key from 2015 was never changed, and former developers could still have it in their copy of the code. With it, someone got the rights of an administrator.",
    "source": "https://www.pdpc.gov.sg/-/media/Files/PDPC/PDF-Files/Commissions-Decisions/Decision---Sendtech-Pte-Ltd---220721.pdf"
   }
  ]
 },
 {
  "id": "easy-keys",
  "short": "Easy server keys",
  "title": "The server gives its keys to a simple request",
  "damage": 3,
  "why": "A website that can be tricked into opening an address gives away the keys of the server. With problem 3, those keys open everything.",
  "fix": "The keys now need a token first (IMDSv2), and the answer can't leave the server. A key that is stolen anyway doesn't work anywhere else.",
  "before": [
   "server.tf",
   "http_tokens = \"optional\""
  ],
  "after": [
   "server.tf",
   "http_tokens = \"required\""
  ],
  "cases": []
 },
 {
  "id": "open-login",
  "short": "Open remote login",
  "title": "Remote login is open to the whole internet",
  "damage": 2,
  "why": "Everyone can knock on this door, all day. They still need a key or a weakness in the login program.",
  "fix": "The door is gone, and the servers have no public address any more. Login goes through AWS Session Manager, over a private road.",
  "before": [
   "network.tf",
   "from_port = 22"
  ],
  "after": [
   "server.tf",
   "associate_public_ip_address = false"
  ],
  "cases": [
   {
    "name": "People Central",
    "what": "Remote login to the cloud servers was open to the whole internet, without a second step. The website also had weak spots. Databases were deleted, and data was for sale.",
    "source": "https://www.pdpc.gov.sg/organisations/regulations-decisions/enforcement-decisions/breach-of-the-protection-obligation-by-people-central-pte-ltd"
   }
  ]
 },
 {
  "id": "readable-traffic",
  "short": "No encryption",
  "title": "Pages and files travel without encryption",
  "damage": 2,
  "why": "Someone on the same network, such as public Wi-Fi, can read along.",
  "fix": "The website only answers on port 443, the way to the servers is encrypted too, and the buckets refuse connections without encryption.",
  "before": [
   "network.tf",
   "from_port = 80"
  ],
  "after": [
   "website.tf",
   "protocol = \"HTTPS\""
  ],
  "cases": []
 },
 {
  "id": "no-logs",
  "short": "No logs",
  "title": "Nobody would know that something happened",
  "damage": 3,
  "why": "It lets nobody in. But after an attack, nobody can say what was taken.",
  "fix": "A trail writes down every change in the account and every invoice that is opened. For 30 days nobody can delete it, not even the owner. Dangerous changes and strange behaviour send a message.",
  "before": [
   "",
   ""
  ],
  "after": [
   "logging.tf",
   "mode = \"COMPLIANCE\""
  ],
  "cases": []
 },
 {
  "id": "no-way-back",
  "short": "No way back",
  "title": "A deleted invoice is gone for good",
  "damage": 3,
  "why": "One wrong click or one attacker is enough to lose the invoices.",
  "fix": "Old versions are kept for 90 days, then cleaned up.",
  "before": [
   "",
   ""
  ],
  "after": [
   "storage.tf",
   "noncurrent_days = 90"
  ],
  "cases": []
 },
 {
  "id": "everything-out",
  "short": "Everything may leave",
  "title": "The server may send anything to anywhere",
  "damage": 2,
  "why": "It lets nobody in, but makes it easy to carry data out.",
  "fix": "The servers can't reach the internet at all. They only reach the invoices, the updates of Amazon Linux and remote login, over private roads.",
  "before": [
   "network.tf",
   "ip_protocol = \"-1\""
  ],
  "after": [
   "network.tf",
   "service_name = \"com.amazonaws.ap-southeast-1.s3\""
  ],
  "cases": []
 },
 {
  "id": "loose-defaults",
  "short": "Loose settings",
  "title": "Loose standard settings",
  "damage": 1,
  "why": "Nothing uses them today, and the unencrypted disk holds no invoices. They are traps for whoever adds the next server.",
  "fix": "New servers get no public address by themselves, the default group lets nothing through, and the disk is encrypted. That costs nothing extra.",
  "before": [
   "server.tf",
   "encrypted = false"
  ],
  "after": [
   "server.tf",
   "encrypted = true"
  ],
  "cases": []
 }
];
