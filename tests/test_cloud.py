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
    ("network.tf", "from_port         = 443", "from_port         = 80", "only through port 443"),
    ("network.tf", 'description       = "Updates, Session Manager and the invoices"\n  cidr_ipv4         = "0.0.0.0/0"\n'
     '  ip_protocol       = "tcp"\n  from_port         = 443\n  to_port           = 443',
     'cidr_ipv4 = "0.0.0.0/0"\n  ip_protocol = "-1"', "only go out through port 443"),
    ("access.tf", '["s3:GetObject", "s3:PutObject"]', '["s3:*"]', "nothing more"),
    ("access.tf", '["s3:GetObject", "s3:PutObject"]', '["s3:GetObject"]', "read and save invoices"),
    ("access.tf", '"arn:aws:s3:::${local.invoices}/*"', '"*"', "only use the invoices bucket"),
    ("storage.tf", '"aws:SecureTransport" = "false"', '"aws:SecureTransport" = "true"', "not encrypted"),
    ("logging.tf", "is_multi_region_trail         = true", "is_multi_region_trail         = false", "audit trail"),
    ("logging.tf", 'values = ["arn:aws:s3:::${local.invoices}/"]', 'values = ["arn:aws:s3:::other/"]', "opens an invoice"),
    ("main.tf", "default     = false", "default     = true", "disappear"),
]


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
        for name in ("README.md", "REPORT.md"):
            text = (cloud.ROOT / name).read_text(encoding="utf-8")
            self.assertIn(f"| {failed} | **0** |", text, name)
            self.assertIn(f"| 0 | **{accepted}** |", text, name)

    def test_the_repair_closes_the_door_and_the_website_still_works(self):
        access = cloud.load("scans/access.json")
        self.assertEqual(set(access["before"].values()), {"yes"})
        self.assertEqual({k for k, v in access["after"].items() if v == "yes"}, {"server_reads", "server_saves"})

    def test_the_unsafe_version_only_accepts_the_example_account(self):
        text = (cloud.ROOT / "before/main.tf").read_text(encoding="utf-8")
        self.assertIn(f'allowed_account_ids = ["{cloud.ACCOUNT}"]', text)


@unittest.skipUnless((cloud.ROOT / "after/.terraform").exists(), "run terraform init in after/ first")
class RulesNoticeMistakes(unittest.TestCase):
    def test_each_mistake(self):
        with ThreadPoolExecutor(3) as pool:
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
