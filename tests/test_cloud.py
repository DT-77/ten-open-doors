"""Checks the ranking, the reports, and that the Terraform tests notice each mistake."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import cloud  # noqa: E402

DATA = cloud.load("problems.json")
SCANS = {v: cloud.load(f"scans/{v}.json") for v in cloud.VERSIONS}

# file, what is there now, the mistake, words from the message that must appear
MISTAKES = [
    ("firewall.tf", "from_port         = 443", "from_port         = 80", "only through port 443"),
    ("website.tf", 'port     = 443\n  protocol = "HTTPS"', 'port     = 80\n  protocol = "HTTP"', "must be encrypted"),
    ("server.tf", "associate_public_ip_address = false", "associate_public_ip_address = true", "servers directly"),
    ("server.tf", "min_size                  = 2", "min_size                  = 1", "two servers"),
    ("access.tf", '["s3:GetObject", "s3:PutObject"]', '["s3:*"]', "nothing more"),
    ("access.tf", '["s3:GetObject", "s3:PutObject"]', '["s3:GetObject"]', "read and save invoices"),
    ("access.tf", '"arn:aws:s3:::${local.invoices}/*"', '"*"', "only use the invoices bucket"),
    ("access.tf", "policy_arns = []", 'policy_arns = ["arn:aws:iam::aws:policy/AdministratorAccess"]', "by hand must show"),
    ("logging.tf", "is_multi_region_trail         = true", "is_multi_region_trail         = false", "audit trail"),
    ("logging.tf", 'values = ["arn:aws:s3:::${local.invoices}/"]', 'values = ["arn:aws:s3:::other/"]', "opens an invoice"),
    ("logging.tf", '"COMPLIANCE"', '"GOVERNANCE"', "delete the audit trail"),
    ("alarms.tf", '"StopLogging", ', "", "most dangerous changes"),
    ("alarms.tf", '["ap-southeast-1", "us-east-1"]', '["ap-southeast-1"]', "both regions"),
    ("alarms.tf", '"DisableRule", ', "", "watch each other"),
    ("server.tf", "= 7 * 24 * 60 * 60", "= 90 * 24 * 60 * 60", "every week"),
    ("access.tf", '      Condition = { StringEquals = { "aws:SourceVpce" = aws_vpc_endpoint.storage.id } }\n', "", "stolen key"),
    ("alarms.tf", "length(each.value.others) == 0", "false", "stay quiet"),
    ("watch.tf", '"ENABLED"', '"DISABLED"', "strange downloads"),
    ("alarms.tf", 'type = ["Root"]', 'type = ["Nobody"]', "risky logins"),
    ("alarms.tf", '"DeleteRolePolicy", ', "", "set off the other alarm"),
    ("alarms.tf", 'us-east-1:${var.account_id}:${each.key}"', '*"', "its own right to send"),
    ("logging.tf", '"AWSLogDeliveryWrite"', '"NetworkLogWrites"', "replace the whole policy"),
    ("storage.tf", "days = 7 * 365 + 2", "days = 90", "tax office"),
    ("main.tf", """invoices and logs included."
  type        = bool
  default     = false""", """invoices and logs included."
  type        = bool
  default     = true""", "disappear"),
]

# Parts that someone could add later. The own rules in checks/ must notice them without knowing their names.
NEW_PARTS = '''
resource "aws_vpc_security_group_egress_rule" "new" {
  security_group_id = aws_security_group.web.id
  cidr_ipv4         = "0.0.0.0/0"
  ip_protocol       = "tcp"
  from_port         = 443
  to_port           = 443
}
resource "aws_s3_bucket" "new" {
  bucket = "kelip-new"
}
resource "aws_s3_bucket_policy" "new" {
  bucket = aws_s3_bucket.invoices.id
  policy = jsonencode({ Version = "2012-10-17", Statement = [
    { Effect = "Allow", Principal = "*", Action = "s3:GetObject", Resource = "arn:aws:s3:::kelip-new/*" }] })
}
resource "aws_iam_role_policy" "new" {
  role   = aws_iam_role.web.id
  policy = jsonencode({ Version = "2012-10-17", Statement = [
    { Effect = "Allow", Action = "s3:*", Resource = "arn:aws:s3:::kelip-new/*" }] })
}
resource "aws_iam_access_key" "new" {
  user = "someone"
}
'''


class Ranking(unittest.TestCase):
    def test_public_invoices_come_first(self):
        self.assertEqual(cloud.ranked(DATA["problems"])[0]["id"], "public-invoices")

    def test_who_can_use_it_counts_more_than_the_damage(self):
        a, b = {"reach": 1, "damage": 3}, {"reach": 2, "damage": 1}
        self.assertEqual(cloud.ranked([a, b]), [b, a])

    def test_every_check_belongs_to_one_place(self):
        checks = [c for p in DATA["problems"] for c in p["checks"]] + DATA["exceptions"]
        self.assertEqual(len(checks), len(set(checks)))

    def test_an_unknown_finding_is_not_dropped(self):
        with self.assertRaises(SystemExit):
            cloud.group([{"check": "CKV_NEW_1"}], DATA)


class Scans(unittest.TestCase):
    def test_nothing_is_left_without_a_reason(self):
        for finding in SCANS["after"]["findings"]:
            self.assertEqual(finding["result"], "SKIPPED")
            self.assertGreater(len(finding["reason"]), 20)

    def test_no_folder_names_of_this_computer(self):
        for finding in SCANS["before"]["findings"] + SCANS["after"]["findings"]:
            self.assertRegex(finding["file"], r"^(before|after)/\w+\.tf$")

    def test_the_numbers_in_the_texts_are_the_real_ones(self):
        failed = cloud.count(SCANS, "before", "FAILED")
        accepted = cloud.count(SCANS, "after", "SKIPPED")
        first, second = (len(SCANS[v]["second"]["findings"]) for v in cloud.VERSIONS)
        for name in ("README.md", "REPORT.md"):
            text = (cloud.ROOT / name).read_text(encoding="utf-8")
            self.assertIn(f"| {failed} | **0** |", text, name)
            self.assertIn(f"| 0 | **{accepted}** |", text, name)
            self.assertIn(f"| {first} | **{second}, all decided before** |", text, name)

    def test_the_repair_closes_the_door_and_the_website_still_works(self):
        access, nokey = cloud.load("scans/access.json"), cloud.load("scans/nokey.json")
        self.assertEqual({k for k, v in access["before"].items() if v == "yes"},
                         {"stranger_reads", "code_reads", "stolen_key", "server_reads", "server_saves", "server_deletes",
                          "server_makes_users"})
        self.assertEqual({k for k, v in access["after"].items() if v == "yes"},
                         {"server_reads", "server_saves", "brought_back", "alarm", "strange", "guard"})
        self.assertEqual(access["after"]["changes_noticed"], "3 of 3")
        self.assertEqual((set(nokey["before"].values()), set(nokey["after"].values())), ({"yes"}, {"no"}))

    def test_the_own_rules_find_the_mistakes_and_then_nothing(self):
        broken = {f["check"] for f in SCANS["before"]["own"]["findings"]}
        self.assertEqual(broken, {"CKV_KELIP_1", "CKV_KELIP_2", "CKV_KELIP_3", "CKV_KELIP_5"})
        self.assertEqual(SCANS["after"]["own"]["findings"], [])

    def test_the_own_rules_notice_new_parts(self):
        with tempfile.TemporaryDirectory() as folder:
            copy = Path(folder, "after")
            shutil.copytree(cloud.ROOT / "after", copy, ignore=shutil.ignore_patterns(".terraform"))
            (copy / "new.tf").write_text(NEW_PARTS, encoding="utf-8")
            found = {(f["check"], f["resource"]) for f in cloud.own_rules(copy)["findings"]}
        self.assertEqual(found, {
            ("CKV_KELIP_1", "aws_vpc_security_group_egress_rule.new"), ("CKV_KELIP_2", "aws_s3_bucket_policy.new"),
            ("CKV_KELIP_3", "aws_iam_role_policy.new"), ("CKV2_KELIP_4", "aws_s3_bucket.new"),
            ("CKV_KELIP_5", "aws_iam_access_key.new")})

    def test_the_unsafe_version_only_accepts_the_example_account(self):
        text = (cloud.ROOT / "before/main.tf").read_text(encoding="utf-8")
        self.assertIn(f'allowed_account_ids = ["{cloud.ACCOUNT}"]', text)


class Page(unittest.TestCase):
    def test_the_code_next_to_each_door_is_real(self):
        for p in DATA["problems"]:
            for version in cloud.VERSIONS:
                file, line = p[f"code_{version}"]
                if line:
                    text = " ".join((cloud.ROOT / version / file).read_text(encoding="utf-8").split())
                    self.assertIn(line, text, f"{version}/{file}")

    def test_every_case_has_an_official_source_and_a_known_door(self):
        doors = {p["id"] for p in DATA["problems"]}
        for case in cloud.load("cases.json"):
            self.assertRegex(case["source"], r"^https://(www\.)?pdpc\.gov\.sg/", case["name"])
            self.assertLessEqual(set(case["doors"]), doors)

    @unittest.skipUnless(shutil.which("node"), "Node.js is not installed")
    def test_the_page_says_the_same_as_the_real_tests(self):
        run = subprocess.run(["node", "--test", "tests/attack.test.js"], cwd=cloud.ROOT, capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(run.returncode, 0, run.stdout[-1500:])


@unittest.skipUnless((cloud.ROOT / "after/.terraform").exists(), "run terraform init in after/ first")
class RulesNoticeMistakes(unittest.TestCase):
    def test_each_mistake(self):
        with ThreadPoolExecutor(5) as pool:
            for mistake, output in zip(MISTAKES, pool.map(self.put_back, MISTAKES)):
                with self.subTest(mistake=mistake[2]):
                    self.assertIn(mistake[3], output)

    @staticmethod
    def put_back(mistake):
        file, good, bad, _ = mistake
        with tempfile.TemporaryDirectory() as folder:
            copy = Path(folder, "after")
            shutil.copytree(cloud.ROOT / "after", copy, ignore=shutil.ignore_patterns(".terraform"))
            text = (copy / file).read_text(encoding="utf-8")
            if text.count(good) < 1:
                return f"'{good}' is not in {file} any more"
            (copy / file).write_text(text.replace(good, bad, 1), encoding="utf-8")
            run = subprocess.run([cloud.tool("terraform"), f"-chdir={copy}", "test", "-no-color"],
                                 env={**os.environ, "TF_DATA_DIR": str(cloud.ROOT / "after/.terraform")},
                                 capture_output=True, text=True, encoding="utf-8")
            return " ".join((run.stdout + run.stderr).replace("│", " ").split()) if run.returncode else "passed"


if __name__ == "__main__":
    unittest.main()
