"""Scan both versions, write the reports, and try both on a pretend cloud.

  python cloud.py scan       scan before/ and after/ with two scanners, save the results
  python cloud.py report     write results/ from the saved scans
  python cloud.py check      scan again and stop if anything differs from what is saved
  python cloud.py practice   build and delete both versions on a pretend cloud
"""
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TOOLS = ROOT / ".tools"
VERSIONS = ("before", "after")
REACH = {3: "Anyone, today", 2: "After one more mistake", 1: "Makes other trouble worse"}
DAMAGE = {3: "Everything", 2: "Part of it", 1: "Little"}
ACCOUNT = "123456789012"  # the example number from the AWS documentation
BUCKET = f"kelip-invoices-{ACCOUNT}"
INVOICE = f"/{BUCKET}/invoice-0001.txt"


def tool(name):
    """Terraform from .tools or from the computer."""
    for path in (TOOLS / name, TOOLS / f"{name}.exe"):
        if path.exists():
            return str(path)
    found = shutil.which(name)
    if not found:
        sys.exit(f"{name} is missing. See 'Try it' in the README.")
    return found


def python_with(folder):
    """The Python that has the packages of one requirements file."""
    for path in (TOOLS / folder / "Scripts/python.exe", TOOLS / folder / "bin/python"):
        if path.exists():
            return str(path)
    return sys.executable


# ---------- scanning ----------

OWN_RULES = "CKV_KELIP_1,CKV_KELIP_2,CKV_KELIP_3,CKV2_KELIP_4,CKV_KELIP_5"


def as_json(run, what):
    try:
        return json.loads(run.stdout)
    except json.JSONDecodeError:
        sys.exit(f"{what} failed:\n{run.stdout[-800:]}{run.stderr[-800:]}")


def checkov(folder, *extra):
    python = python_with("scan")
    if subprocess.run([python, "-c", "import checkov"], capture_output=True).returncode:
        sys.exit("Checkov is missing. See 'Try it' in the README.")
    raw = as_json(subprocess.run(
        [python, "-m", "checkov.main", "-d", str(folder), "--framework", "terraform",
         "--output", "json", "--compact", "--skip-download", *extra],
        cwd=ROOT, capture_output=True, text=True, encoding="utf-8",
        env={**os.environ, "PYTHONUTF8": "1"}), f"Checkov on {folder}")
    if raw["summary"]["parsing_errors"]:
        sys.exit(f"Checkov could not read all of {folder}.")
    # Only what the reports need. The full output holds folder names of this computer.
    findings = [
        {"check": c["check_id"], "name": c["check_name"], "resource": c["resource"],
         "file": f"{Path(folder).name}/{Path(c['file_path']).name}", "result": c["check_result"]["result"],
         "reason": c["check_result"].get("suppress_comment", "")}
        for kind in ("failed_checks", "skipped_checks") for c in raw["results"][kind]]
    findings.sort(key=lambda f: (f["file"], f["resource"], f["check"]))
    return {"scanner": f"Checkov {raw['summary']['checkov_version']}",
            "passed": raw["summary"]["passed"], "findings": findings}


def own_rules(folder):
    """The rules in checks/, for what Checkov does not ask by itself."""
    return checkov(folder, "--external-checks-dir", "checks", "--check", OWN_RULES)


def trivy(folder):
    """The second scanner, with the rules that are built into this version."""
    raw = as_json(subprocess.run(
        [tool("trivy"), "config", "--quiet", "--format", "json", "--skip-check-update", "--skip-version-check",
         "--disable-telemetry", str(folder)],
        cwd=ROOT, capture_output=True, text=True, encoding="utf-8"), f"Trivy on {folder}")
    findings = [
        {"check": m["ID"], "name": m["Title"], "severity": m["Severity"],
         "resource": m["CauseMetadata"]["Resource"], "file": f"{Path(folder).name}/{part['Target']}"}
        for part in raw.get("Results", []) for m in part.get("Misconfigurations") or []]
    findings.sort(key=lambda f: (f["file"], f["resource"], f["check"]))
    return {"scanner": f"Trivy {raw['Trivy']['Version']}", "findings": findings}


def scan_both():
    with ThreadPoolExecutor() as pool:
        jobs = {v: [pool.submit(job, v) for job in (checkov, own_rules, trivy)] for v in VERSIONS}
        return {v: {**first.result(), "own": own.result(), "second": second.result()}
                for v, (first, own, second) in jobs.items()}


def as_text(data):
    return json.dumps(data, indent=1, ensure_ascii=False) + "\n"


def load(name):
    return json.loads((ROOT / name).read_text(encoding="utf-8"))


# ---------- ranking and reports ----------

def ranked(problems):
    """Most urgent first: who can use it, then how much they get. Ties keep the order of the file,
    where the one that happened more often in the real cases comes first."""
    return sorted(problems, key=lambda p: (-p["reach"], -p["damage"]))


def group(findings, data, checks="checks", exceptions="exceptions"):
    """Give every finding of a scanner to one problem, or to the exceptions."""
    owner = {check: p["id"] for p in data["problems"] for check in p.get(checks, [])}
    owner.update({check: "exception" for check in data[exceptions]})
    unknown = sorted({f["check"] for f in findings} - owner.keys())
    if unknown:
        sys.exit("Not sorted yet, add them to problems.json: " + ", ".join(unknown))
    groups = {}
    for f in findings:
        groups.setdefault(owner[f["check"]], []).append(f)
    return groups


def count(scans, version, result):
    return sum(f["result"] == result for f in scans[version]["findings"])


def table(rows, result):
    return ["| | Before | After |", "|---|---|---|",
            *(f"| {label} | {result['before'][key]} | {result['after'][key]} |" for label, key in rows), ""]


def write_reports(scans, data, practice, access, nokey, cases):
    before = [f for f in scans["before"]["findings"] if f["result"] == "FAILED"]
    accepted = [f for f in scans["after"]["findings"] if f["result"] == "SKIPPED"]
    second = {v: scans[v]["second"]["findings"] for v in VERSIONS}
    first_name, second_name = scans["before"]["scanner"], scans["before"]["second"]["scanner"]
    groups = group(before, data)
    others = group(second["before"], data, "second", "second_accepted")
    if group(second["after"], data, "second", "second_accepted").keys() - {"exception"}:
        sys.exit(f"{second_name} still finds one of the problems in after/.")
    problems = ranked(data["problems"])
    missed = [p for p in problems if p["id"] not in groups and p["id"] not in others or p.get("both_missed")]
    pages = {}

    out = ["# What to fix first", "",
           f"{first_name} found {len(before)} problems in [before/](../before), and {second_name} found "
           f"{len(second['before'])}. Neither puts them in a useful order, so two questions decide: "
           "who can use the mistake, and how much do they get?", "",
           "| | Problem | Who can use it? | What do they get? | Found by | What AWS says |", "|---|---|---|---|---|---|"]
    for n, p in enumerate(problems, 1):
        found = [f"{name} ({len(hits)})" for name, hits in
                 (("Checkov", groups.get(p["id"])), ("Trivy", others.get(p["id"]))) if hits]
        if p.get("by_hand"):
            found.append("hand")
        out.append(f"| {n} | {p['title']} | {REACH[p['reach']]} | {DAMAGE[p['damage']]} | {' + '.join(found)} | "
                   f"{p['aws'][1]} |")
    out += ["", f"The other findings, {len(groups.get('exception', []))} from Checkov and "
            f"{len(others.get('exception', []))} from Trivy, are not worth their price here. "
            "They are in [what is left](3-what-is-left.md).", "",
            "## Does AWS agree with this order?", "",
            "Mostly. AWS gives its own checks a severity in "
            "[Security Hub](https://docs.aws.amazon.com/securityhub/latest/userguide/securityhub-controls-reference.html). "
            "Four of the first five are Critical or High there too. AWS judges each mistake alone, and does not know this company. "
            "That explains the differences:", ""]
    out += [f"- **{p['title']}:** {p['differs']}" for p in problems if p.get("differs")] + [""]
    for n, p in enumerate(problems, 1):
        out += [f"## {n}. {p['title']}", "", f"- **Why here:** {p['why']}", f"- **Repair:** {p['fix']}"]
        seen = [c["name"] for c in cases if p["id"] in c["doors"]]
        if seen:
            out.append(f"- **Seen in Singapore:** {', '.join(seen)}. See the [real cases](4-real-cases.md).")
        if p.get("by_hand"):
            out.append(f"- **What was missed:** {p['by_hand']}")
        for name, hits in (("Checkov", groups.get(p["id"], [])), ("Trivy", others.get(p["id"], []))):
            if hits:
                out.append(f"- **{name}:** {', '.join(sorted({f['check'] for f in hits}))}")
        if p["aws"][0]:
            out.append(f"- **AWS:** {p['aws'][0]}, {p['aws'][1]}")
        out.append("")
    pages["1-what-to-fix-first.md"] = "\n".join(out)

    now = {(f["check"], f["resource"]): f for f in scans["after"]["findings"]}
    kept = [f for f in before if (f["check"], f["resource"]) in now]
    own = {v: scans[v]["own"] for v in VERSIONS}
    out = ["# Before and after", "",
           "| | Before | After |", "|---|---|---|",
           f"| Problems Checkov reports | {len(before)} | {count(scans, 'after', 'FAILED')} |",
           f"| Exceptions with a written reason | 0 | {len(accepted)} |",
           f"| Checks passed in Checkov | {scans['before']['passed']} | {scans['after']['passed']} |",
           f"| Problems Trivy reports | {len(second['before'])} | {len(second['after'])}, all decided before |",
           f"| Own rules broken | {len(own['before']['findings'])} | {len(own['after']['findings'])} |",
           f"| Mistakes both scanners missed | {len(missed)} | 0 |", "",
           f"Of the {len(before)} problems, {len(before) - len(kept)} are repaired or gone, and {len(kept)} are accepted. "
           f"The other {len(accepted) - len(kept)} exceptions belong to parts that are new.", "",
           "## Visitors without a key", "",
           "The rules for the invoices were taken from the Terraform code and given to "
           "[SeaweedFS](https://github.com/seaweedfs/seaweedfs), a real storage program that understands them.", ""]
    out += table(data["nokey_rows"], nokey)
    out += ["## People and servers with a key", "",
            "Both versions were built on [LocalStack](https://www.localstack.cloud), a stand-in for AWS "
            "that checks access rules. Then a stranger, the web server and the owner tried these things:", ""]
    out += table(data["access_rows"], access)
    out += ["- **Checked first:** in both tests, a stranger must get in when the bucket is public, and stay out when it "
            "is private. Otherwise the test stops, because a refusal would prove nothing.",
            "- **Changes by hand:** an open port, extra rights for the server, and a public bucket. "
            "Terraform only notices changes to parts that it manages. A whole new bucket made by hand stays unseen.",
            "- **The key in the code:** it was taken from the start script of the server and used from another computer.",
            "- **The stolen key:** it was refused, because it only works on the private road to the storage. LocalStack has no "
            "such road. So the server was then tried with a copy of its rights without that one condition.",
            "- **The alarms:** they got made-up events. The first rang for stopping the audit trail, for two risky logins and "
            "for a serious report, and stayed quiet for harmless ones. Then it was switched off, and the second reported that. "
            "After that, the second lost its right to send, and the first reported it. "
            "LocalStack doesn't say which account is asking, so the alarms used a copy of their rights without that condition. "
            "Sending the mails was not tried, and neither was GuardDuty itself, because LocalStack does not have it.", "",
            "## Building and deleting", "",
            "Both versions were built and deleted on [Moto](https://github.com/getmoto/moto), "
            "a program that pretends to be AWS on your own computer.", ""]
    out += table(data["practice_rows"], practice)
    out += ["- **Not counted as a change:** Moto forgets the descriptions of firewall rules, and the rules for swapping servers.",
            "- **Not deleted in a real account:** logs that are still locked. They stay until their days are over.", "",
            "All three programs copy how AWS answers, but none of them is AWS. They don't prove that the servers, "
            "the certificate, the logs or remote login work in a real account.", ""]
    pages["2-before-and-after.md"] = "\n".join(out)

    out = ["# What is left, and why", "",
           f"Checkov would still like {len(accepted)} changes. Each one is switched off in the code, "
           "next to the part it belongs to, with this reason:", "",
           "| Part | Check | Reason |", "|---|---|---|"]
    for f in accepted:
        out.append(f"| [{f['resource']}](../{f['file']}) | {f['check']}: {f['name']} | {f['reason']} |")
    out += ["", f"Trivy reports {len(second['after'])} things. They are the same decisions, plus one that a website can't avoid:", "",
            "| Part | Check | Reason |", "|---|---|---|"]
    for f in second["after"]:
        out.append(f"| [{f['resource']}](../{f['file']}) | {f['check']}: {f['name'].rstrip('.')} | "
                   f"{data['second_accepted'][f['check']]} |")
    out += ["", "## What an attacker could still try", "", *(f"- {line}" for line in data["still_possible"]), ""]
    pages["3-what-is-left.md"] = "\n".join(out)
    pages["4-real-cases.md"] = "\n".join(real_cases(problems, cases))
    pages["../docs/index.html"] = interactive_page(problems, cases)
    return pages


def interactive_page(problems, cases):
    """The page in docs/ with the same texts in the same order, all in one file so that it opens anywhere."""
    doors = [{"id": p["id"], "short": p["short"], "title": p["title"], "damage": p["damage"], "why": p["why"], "fix": p["fix"],
              "before": p["code_before"], "after": p["code_after"],
              "cases": [{k: c[k] for k in ("name", "what", "source")} for c in cases if p["id"] in c["doors"]]}
             for p in problems]
    page = (ROOT / "docs/index.html").read_text(encoding="utf-8")
    start, end = "// START\n", "// END\n"
    data = as_text(doors)[:-1].replace("</", "<\\/")
    return (page.split(start)[0] + start + f"const DOORS = {data};\n\n"
            + (ROOT / "docs/attack.js").read_text(encoding="utf-8") + end + page.split(end)[1])


def real_cases(problems, cases):
    """What went wrong at real companies, and which of the ten mistakes it was."""
    number = {p["id"]: n for n, p in enumerate(problems, 1)}
    title = {p["id"]: p["title"] for p in problems}
    times = {p["id"]: sum(p["id"] in c["doors"] for c in cases) for p in problems}
    out = ["# Real cases in Singapore", "",
           f"Kelip Lighting is made up, but its mistakes are not. These {len(cases)} companies lost or exposed customer data "
           "in a cloud. Everything in this table comes from the decisions of the PDPC, the privacy office of Singapore.", "",
           "| Company | What went wrong | Same mistake here | People affected | Decided |", "|---|---|---|---|---|"]
    for c in sorted(cases, key=lambda c: (min(number[d] for d in c["doors"]), -c["people"])):
        same = ", ".join(f"[{number[d]}](1-what-to-fix-first.md)" for d in sorted(c["doors"], key=number.get))
        out.append(f"| **{c['name']}**, {c['kind']} | {c['what']} | {same} | {c['people']:,} | [{c['decided']}]({c['source']}) |")
    out += ["", "## How often", "", "| | Mistake | Cases |", "|---|---|---|",
            *(f"| {number[i]} | {title[i]} | {n} |" for i, n in times.items() if n), "",
            "The other mistakes don't show up as a cause. They decide how bad it gets, and how soon someone notices.", "",
            "## What this changed in the project", "",
            f"- **A new number 2.** A key in the code caused {times['key-in-code']} of the {len(cases)} cases. The first version "
            "of this project did not have that mistake at all.",
            "- **A stolen key is useless elsewhere.** Those attackers used the keys from outside. Here a key only works on "
            "the private road to the storage.",
            "- **Someone looks for strange behaviour.** RedMart, Crawfort and People Central have one thing in common: "
            "their data was offered for sale. Now GuardDuty looks for unusual downloads while they happen.",
            "- **Risky logins send a message:** the main login of the account, and every login without a second step.",
            "- **Old invoices are deleted** after seven years. What is gone can't be stolen.", "",
            "## What it does not cover", "",
            "- **Most attacks are of another kind.** One [list of 83 cases in Singapore](https://www.sgai.sg/en/blog/singapore-data-breaches-2026-how-they-happened) "
            "gives the cause of 55. Ransomware leads with 17, then a supplier that was attacked with 12, and stolen or weak "
            "passwords with 10. Open cloud storage is there once. That list is not official, and was read on 27 December 2026.",
            "- **Many causes are not known yet.** The attacks of late 2026 are still being investigated, so they are not in the table.",
            "- **The table is not complete.** It holds the decisions that were found and that name a mistake in a cloud.", ""]
    return out


# ---------- the pretend cloud ----------

class PretendCloud:
    """Moto on a free port. Terraform can reach nothing else."""

    def __enter__(self):
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            self.port = s.getsockname()[1]
        self.process = subprocess.Popen(
            [python_with("practice"), "-m", "moto.server", "-H", "127.0.0.1", "-p", str(self.port)],
            env={**os.environ, "MOTO_IAM_LOAD_MANAGED_POLICIES": "true",
                 "S3_IGNORE_SUBDOMAIN_BUCKETNAME": "true"},
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(60):
            try:
                self.web("GET", "/moto-api/")
                return self
            except urllib.error.URLError:
                time.sleep(0.5)
        self.process.kill()
        sys.exit("The pretend cloud did not start.")

    def __exit__(self, *_):
        self.process.terminate()
        self.process.wait()

    def web(self, method, path, body=None):
        """Ask the pretend cloud something, with a fake key. Returns the status and the text."""
        request = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}", method=method, data=body)
        request.add_header("Authorization", "AWS4-HMAC-SHA256 Credential=practice/20260101/"
                           "ap-southeast-1/s3/aws4_request, SignedHeaders=host, Signature=practice")
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        try:
            with opener.open(request, timeout=10) as answer:
                return answer.status, answer.read().decode()
        except urllib.error.HTTPError as error:
            return error.code, error.read().decode()

    def settings(self):
        clean = {k: v for k, v in os.environ.items() if not k.upper().startswith("AWS_")}
        return {**clean,
                "AWS_ACCESS_KEY_ID": "practice", "AWS_SECRET_ACCESS_KEY": "practice",
                "AWS_CONFIG_FILE": os.devnull, "AWS_SHARED_CREDENTIALS_FILE": os.devnull,
                "AWS_EC2_METADATA_DISABLED": "true",
                # A made-up address that only exists behind the proxy, so nothing can leave this computer.
                "AWS_ENDPOINT_URL": "http://aws.practice.test",
                "HTTP_PROXY": f"http://127.0.0.1:{self.port}", "HTTPS_PROXY": "http://127.0.0.1:9",
                "NO_PROXY": "", "TF_IN_AUTOMATION": "true", "CHECKPOINT_DISABLE": "true"}


def terraform(cloud, version, state, *words, fine=(0,)):
    run = subprocess.run(
        [tool("terraform"), f"-chdir={version}", *words, "-input=false", "-no-color", "-parallelism=30",
         f"-state={state}"],
        cwd=ROOT, env=cloud.settings(), capture_output=True, text=True, encoding="utf-8")
    if run.returncode not in fine:
        sys.exit(f"{version}: terraform {words[0]} failed\n{run.stdout[-1500:]}\n{run.stderr[-3000:]}")
    return run


def forgotten(change):
    """The stand-ins forget a few small things that the real AWS keeps. Those are not changes."""
    before, after = change["change"]["before"], change["change"]["after"]
    if change["change"]["actions"] != ["update"]:
        return False
    different = {key for key in after if before.get(key) != after[key]}
    if change["type"].startswith("aws_vpc_security_group_"):
        return different == {"description"}
    if change["type"] == "aws_autoscaling_group":
        swapping = {"max_instance_lifetime", "instance_maintenance_policy"}
        return different <= swapping | {"capacity_reservation_specification"} and not any(before[k] for k in swapping)
    if change["type"] == "aws_vpc_endpoint" and different == {"policy"}:
        old, new = json.loads(before["policy"]), json.loads(after["policy"])
        return old == {k: v for k, v in new.items() if k != "Version"}
    return False


def changes(cloud, version, state):
    """What Terraform would change now, compared with the code. An empty list means that all is as written."""
    plan = Path(state).with_name("plan")
    terraform(cloud, version, state, "plan", f"-out={plan}")
    shown = subprocess.run([tool("terraform"), f"-chdir={version}", "show", "-json", str(plan)],
                           cwd=ROOT, capture_output=True, text=True, encoding="utf-8", check=True)
    found = json.loads(shown.stdout).get("resource_changes", [])
    return sorted(c["address"] for c in found
                  if c["change"]["actions"] not in (["no-op"], ["read"]) and not forgotten(c))


def build_and_delete(version):
    """The whole setup: build it, ask for the plan again, delete it, count what is left."""
    with PretendCloud() as cloud, tempfile.TemporaryDirectory() as folder:
        state = Path(folder, "practice.tfstate")
        built = terraform(cloud, version, state, "apply", "-auto-approve").stdout
        again = changes(cloud, version, state)
        if version == "after":  # the load balancer is protected too, so deleting takes two steps
            terraform(cloud, version, state, "apply", "-auto-approve", "-var=allow_delete=true")
            terraform(cloud, version, state, "destroy", "-auto-approve", "-var=allow_delete=true")
        else:
            terraform(cloud, version, state, "destroy", "-auto-approve")
        parts = json.loads(state.read_text(encoding="utf-8"))["resources"]
        return {"built": int(built.split("Resources: ")[1].split(" added")[0]),
                "stable": "yes" if not again else "no",
                "left_over": len(parts) + cloud.web("GET", "/")[1].count("<Bucket>")}


def delete_with_invoice(version):
    """Only the bucket: does deleting stop while there is an invoice in it?"""
    with PretendCloud() as cloud, tempfile.TemporaryDirectory() as folder:
        state = Path(folder, "practice.tfstate")
        only = "-target=aws_s3_bucket.invoices"
        terraform(cloud, version, state, "apply", "-auto-approve", only)
        cloud.web("PUT", INVOICE, body=b"Invoice 0001, made up")
        stopped = terraform(cloud, version, state, "destroy", "-auto-approve", fine=(0, 1))
        kept = "BucketNotEmpty" in stopped.stderr and cloud.web("GET", INVOICE)[0] == 200
        result = {"invoice_kept": "yes" if kept else "no", "delete_on_purpose": "no switch for it"}
        if version == "after":
            terraform(cloud, version, state, "apply", "-auto-approve", only, "-var=allow_delete=true")
            terraform(cloud, version, state, "destroy", "-auto-approve", "-var=allow_delete=true")
            result["delete_on_purpose"] = "yes" if cloud.web("GET", INVOICE)[0] == 404 else "no"
        return result


def practice():
    with ThreadPoolExecutor() as pool:
        whole = pool.map(build_and_delete, VERSIONS)
        accident = pool.map(delete_with_invoice, VERSIONS)
        return {v: {**w, **a} for v, w, a in zip(VERSIONS, whole, accident)}


def main():
    command = sys.argv[1] if len(sys.argv) == 2 else ""
    if command == "scan":
        (ROOT / "scans").mkdir(exist_ok=True)
        for version, result in scan_both().items():
            (ROOT / f"scans/{version}.json").write_text(as_text(result), encoding="utf-8", newline="\n")
            print(f"{version}: {sum(f['result'] == 'FAILED' for f in result['findings'])} problems")
    elif command == "practice":
        result = practice()
        (ROOT / "scans/practice.json").write_text(as_text(result), encoding="utf-8", newline="\n")
        print(as_text(result))
    elif command in ("report", "check"):
        saved = {v: load(f"scans/{v}.json") for v in VERSIONS}
        if command == "check" and scan_both() != saved:
            sys.exit("The code and the saved scans do not match. Run: python cloud.py scan")
        pages = write_reports(saved, load("problems.json"), load("scans/practice.json"),
                              load("scans/access.json"), load("scans/nokey.json"), load("cases.json"))
        for name, text in pages.items():
            path = ROOT / "results" / name
            if command == "report":
                path.parent.mkdir(exist_ok=True)
                path.write_text(text, encoding="utf-8", newline="\n")
            elif not path.exists() or path.read_text(encoding="utf-8") != text:
                sys.exit(f"{path.name} is out of date. Run: python cloud.py report")
        print("Reports written." if command == "report" else "Scans and reports match the code.")
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
