"""Scan both versions, write the reports, and try both on a pretend cloud.

  python cloud.py scan       scan before/ and after/, save the results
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

def scan(version):
    run = subprocess.run(
        [python_with("scan"), "-m", "checkov.main", "-d", version, "--framework", "terraform",
         "--output", "json", "--compact", "--skip-download"],
        cwd=ROOT, capture_output=True, text=True, encoding="utf-8",
        env={**os.environ, "PYTHONUTF8": "1"})
    try:
        raw = json.loads(run.stdout)
    except json.JSONDecodeError:
        sys.exit(f"The scan of {version} failed:\n{run.stdout[-800:]}{run.stderr[-800:]}")
    if raw["summary"]["parsing_errors"]:
        sys.exit(f"Checkov could not read all of {version}.")
    # Only what the reports need. The full output holds folder names of this computer.
    findings = [
        {"check": c["check_id"], "name": c["check_name"], "resource": c["resource"],
         "file": f"{version}/{Path(c['file_path']).name}", "result": c["check_result"]["result"],
         "reason": c["check_result"].get("suppress_comment", "")}
        for kind in ("failed_checks", "skipped_checks") for c in raw["results"][kind]]
    findings.sort(key=lambda f: (f["file"], f["resource"], f["check"]))
    return {"scanner": f"Checkov {raw['summary']['checkov_version']}",
            "passed": raw["summary"]["passed"], "findings": findings}


def scan_both():
    with ThreadPoolExecutor() as pool:
        return dict(zip(VERSIONS, pool.map(scan, VERSIONS)))


def as_text(data):
    return json.dumps(data, indent=1, ensure_ascii=False) + "\n"


def load(name):
    return json.loads((ROOT / name).read_text(encoding="utf-8"))


# ---------- ranking and reports ----------

def ranked(problems):
    """Most urgent first: who can use it, then how much they get. Ties keep the order of the file."""
    return sorted(problems, key=lambda p: (-p["reach"], -p["damage"]))


def group(findings, data):
    """Give every finding of the scanner to one problem, or to the exceptions."""
    owner = {check: p["id"] for p in data["problems"] for check in p["checks"]}
    owner.update({check: "exception" for check in data["exceptions"]})
    unknown = sorted({f["check"] for f in findings} - owner.keys())
    if unknown:
        sys.exit("Not sorted yet, add them to problems.json: " + ", ".join(unknown))
    groups = {}
    for f in findings:
        groups.setdefault(owner[f["check"]], []).append(f)
    return groups


def count(scans, version, result):
    return sum(f["result"] == result for f in scans[version]["findings"])


def write_reports(scans, data, practice, access):
    before = [f for f in scans["before"]["findings"] if f["result"] == "FAILED"]
    accepted = [f for f in scans["after"]["findings"] if f["result"] == "SKIPPED"]
    groups = group(before, data)
    problems = ranked(data["problems"])
    pages = {}

    out = ["# What to fix first", "",
           f"{scans['before']['scanner']} found {len(before)} problems in [before/](../before). "
           "It gives no order, so two questions decide: who can use the mistake, and how much do they get?", "",
           "| | Problem | Who can use it? | What do they get? | Found by |", "|---|---|---|---|---|"]
    for n, p in enumerate(problems, 1):
        hits = len(groups.get(p["id"], []))
        found = " + ".join(filter(None, [f"scanner ({hits})" if hits else "", "hand" if p.get("by_hand") else ""]))
        out.append(f"| {n} | {p['title']} | {REACH[p['reach']]} | {DAMAGE[p['damage']]} | {found} |")
    out += ["", f"The other {len(groups.get('exception', []))} findings are not worth their price here. "
            "They are in [what is left](3-what-is-left.md).", ""]
    for n, p in enumerate(problems, 1):
        out += [f"## {n}. {p['title']}", "", f"- **Why here:** {p['why']}", f"- **Repair:** {p['fix']}"]
        if p.get("by_hand"):
            out.append(f"- **What the scanner missed:** {p['by_hand']}")
        checks = sorted({f["check"] for f in groups.get(p["id"], [])})
        if checks:
            out.append(f"- **Checks:** {', '.join(checks)}")
        out.append("")
    pages["1-what-to-fix-first.md"] = "\n".join(out)

    now = {(f["check"], f["resource"]): f for f in scans["after"]["findings"]}
    kept = [f for f in before if (f["check"], f["resource"]) in now]
    out = ["# Before and after", "",
           "| | Before | After |", "|---|---|---|",
           f"| Problems the scanner reports | {len(before)} | {count(scans, 'after', 'FAILED')} |",
           f"| Exceptions with a written reason | 0 | {len(accepted)} |",
           f"| Checks passed | {scans['before']['passed']} | {scans['after']['passed']} |",
           f"| Mistakes the scanner missed | {sum(bool(p.get('by_hand')) for p in problems)} | 0 |", "",
           f"Of the {len(before)} problems, {len(before) - len(kept)} are repaired and {len(kept)} are accepted. "
           f"The other {len(accepted) - len(kept)} exceptions belong to parts that are new, mostly the logs.", "",
           "## Who can get in", "",
           "Both versions were built on [LocalStack](https://www.localstack.cloud), a stand-in for AWS "
           "that checks access rules. Then a stranger and the web server tried these things:", "",
           "| | Before | After |", "|---|---|---|"]
    for label, key in data["access_rows"]:
        out.append(f"| {label} | {access['before'][key]} | {access['after'][key]} |")
    out += ["", "- **Checked first:** the stranger must get in when the bucket is public, and stay out when it is private. "
            "Otherwise the test stops, because a refusal would prove nothing.",
            "- **Not covered:** LocalStack lets in everybody who has no key at all, and it ignores two of the repairs: "
            "\"block public access\" and \"only encrypted connections\". Those were checked in the code, but not tried.", "",
            "## Building and deleting", "",
           "Both versions were built and deleted on [Moto](https://github.com/getmoto/moto), "
           "a program that pretends to be AWS on your own computer.", "",
           "| | Before | After |", "|---|---|---|"]
    for label, key in data["practice_rows"]:
        out.append(f"| {label} | {practice['before'][key]} | {practice['after'][key]} |")
    out += ["", "Moto copies how AWS answers, but it is not AWS. It does not prove that the server, "
            "the logs or the rules work in a real account.", ""]
    pages["2-before-and-after.md"] = "\n".join(out)

    out = ["# What is left, and why", "",
           f"The scanner would still like {len(accepted)} changes. Each one is switched off in the code, "
           "next to the part it belongs to, with this reason:", "",
           "| Part | Check | Reason |", "|---|---|---|"]
    for f in accepted:
        out.append(f"| [{f['resource']}](../{f['file']}) | {f['check']}: {f['name']} | {f['reason']} |")
    out.append("")
    pages["3-what-is-left.md"] = "\n".join(out)
    return pages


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


def build_and_delete(version):
    """The whole setup: build it, ask for the plan again, delete it, count what is left."""
    with PretendCloud() as cloud, tempfile.TemporaryDirectory() as folder:
        state = Path(folder, "practice.tfstate")
        built = terraform(cloud, version, state, "apply", "-auto-approve").stdout
        again = terraform(cloud, version, state, "plan", "-detailed-exitcode", fine=(0, 2))
        terraform(cloud, version, state, "destroy", "-auto-approve")
        parts = json.loads(state.read_text(encoding="utf-8"))["resources"]
        return {"built": int(built.split("Resources: ")[1].split(" added")[0]),
                "stable": "yes" if again.returncode == 0 else "no",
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
                              load("scans/access.json"))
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
