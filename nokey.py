"""Four questions about visitors without a key. The stand-ins for AWS can't answer them, so a real storage program does.

  python nokey.py     needs Docker, but no account

The rules come straight from the Terraform code. SeaweedFS is a storage program that understands the rules of S3,
also "block public access" and "only encrypted connections". It is checked first: if it doesn't tell a public bucket
from a private one, the test stops.
"""
import datetime
import json
import ssl
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import boto3
import urllib3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import NameOID

import cloud

# Version 4.59 of 21 December 2026, pinned to the exact image.
IMAGE = "chrislusf/seaweedfs@sha256:99e4fa17c0e5e449e75faa67957a6216b4c342f9c5ab868474c25d5f028c3aef"
USER, PASSWORD = "practice", "practice-only"
INVOICE = {"Bucket": cloud.BUCKET, "Key": "invoice-0001.txt"}
READ = {"Effect": "Allow", "Principal": "*", "Action": "s3:GetObject", "Resource": f"arn:aws:s3:::{cloud.BUCKET}/*"}
OPEN = {"BlockPublicAcls": False, "IgnorePublicAcls": False, "BlockPublicPolicy": False, "RestrictPublicBuckets": False}


class Storage:
    """The storage program in Docker, only reachable from this computer: once encrypted and once not."""

    def __enter__(self):
        self.folder = tempfile.TemporaryDirectory()
        certificate(self.folder.name)
        self.name = f"ten-open-doors-{Path(self.folder.name).name.lower()}"
        subprocess.run([cloud.tool("docker"), "run", "-d", "--rm", "--name", self.name,
                        "-p", "127.0.0.1::8333", "-p", "127.0.0.1::8334", "-v", f"{self.folder.name}:/certs:ro",
                        "-e", f"AWS_ACCESS_KEY_ID={USER}", "-e", f"AWS_SECRET_ACCESS_KEY={PASSWORD}", IMAGE,
                        "server", "-s3", "-s3.port.https=8334", "-s3.cert.file=/certs/public.crt",
                        "-s3.key.file=/certs/private.key"], check=True, capture_output=True)
        self.address = {scheme: f"{scheme}://" + subprocess.run(
            [cloud.tool("docker"), "port", self.name, port], check=True, capture_output=True, text=True).stdout.split()[0]
            for scheme, port in (("http", "8333"), ("https", "8334"))}
        self.owner = {scheme: boto3.client(
            "s3", endpoint_url=url, region_name="us-east-1", aws_access_key_id=USER, aws_secret_access_key=PASSWORD,
            verify=False, config=Config(s3={"addressing_style": "path"}, retries={"max_attempts": 1}, connect_timeout=3))
            for scheme, url in self.address.items()}
        for _ in range(60):
            try:
                self.owner["https"].create_bucket(Bucket=cloud.BUCKET)
                self.owner["https"].put_object(**INVOICE, Body=b"Invoice 0001, made up")
                return self
            except (BotoCoreError, ClientError):  # still starting
                time.sleep(1)
        self.__exit__()
        sys.exit("The storage program did not start.")

    def __exit__(self, *_):
        subprocess.run([cloud.tool("docker"), "stop", "-t", "2", self.name], capture_output=True)
        self.folder.cleanup()

    def rules(self, rule, block):
        """Start fresh: everything open, then the rule, then the block."""
        owner = self.owner["https"]
        owner.put_public_access_block(Bucket=cloud.BUCKET, PublicAccessBlockConfiguration=OPEN)
        owner.put_bucket_policy(Bucket=cloud.BUCKET, Policy=rule)
        owner.put_public_access_block(Bucket=cloud.BUCKET, PublicAccessBlockConfiguration=block)

    def visitor(self):
        """Open the invoice like a browser would, without any key."""
        try:
            urllib.request.urlopen(f"{self.address['https']}/{cloud.BUCKET}/{INVOICE['Key']}", timeout=10,
                                   context=ssl._create_unverified_context())
            return "yes"
        except urllib.error.HTTPError as error:
            if error.code != 403:
                raise
            return "no"


def allowed(call, **words):
    try:
        call(**words)
        return "yes"
    except ClientError as error:
        if error.response["Error"]["Code"] != "AccessDenied":
            raise
        return "no"


def policy(*statements):
    return json.dumps({"Version": "2012-10-17", "Statement": list(statements)})


def from_the_code(version):
    """The rules for the invoices, exactly as Terraform would set them."""
    with cloud.PretendCloud() as stack, tempfile.TemporaryDirectory() as folder:
        state = Path(folder, "practice.tfstate")
        cloud.terraform(stack, version, state, "apply", "-auto-approve", "-target=aws_s3_bucket_policy.invoices")
        parts = {r["type"]: r["instances"][0]["attributes"] for r in json.loads(state.read_text(encoding="utf-8"))["resources"]}
    names = {"BlockPublicAcls": "block_public_acls", "IgnorePublicAcls": "ignore_public_acls",
             "BlockPublicPolicy": "block_public_policy", "RestrictPublicBuckets": "restrict_public_buckets"}
    block = parts["aws_s3_bucket_public_access_block"]
    return json.loads(parts["aws_s3_bucket_policy"]["policy"]), {k: block[v] for k, v in names.items()}


def certificate(folder):
    key = ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "practice")])
    today = datetime.datetime.now(datetime.timezone.utc)
    cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key())
            .serial_number(1).not_valid_before(today - datetime.timedelta(days=1))
            .not_valid_after(today + datetime.timedelta(days=2)).sign(key, hashes.SHA256()))
    Path(folder, "public.crt").write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    Path(folder, "private.key").write_bytes(key.private_bytes(
        serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))


def ask(storage, rule, block):
    owner, bucket = storage.owner, {"Bucket": cloud.BUCKET}
    result = {}
    storage.rules(json.dumps(rule), block)
    result["visitor_reads"] = storage.visitor()
    result["plain_connection"] = allowed(owner["http"].get_object, **INVOICE)
    if allowed(owner["https"].get_object, **INVOICE) != "yes":
        sys.exit("The owner can't read over an encrypted connection either, so this test proves nothing.")
    result["made_public"] = allowed(owner["https"].put_bucket_policy, **bucket, Policy=policy(READ))
    storage.rules(policy(READ), block)  # someone had already opened the bucket before the block was there
    result["was_public"] = storage.visitor()
    return result


def main():
    urllib3.disable_warnings()  # the certificate is made here and only lives for this test
    with ThreadPoolExecutor() as pool, Storage() as storage:
        rules = pool.map(from_the_code, cloud.VERSIONS)
        private = storage.visitor()
        storage.rules(policy(READ), OPEN)
        if (private, storage.visitor()) != ("no", "yes"):
            sys.exit("The storage program does not tell a public bucket from a private one, so this test proves nothing.")
        result = {version: ask(storage, *both) for version, both in zip(cloud.VERSIONS, rules)}
    (cloud.ROOT / "scans/nokey.json").write_text(cloud.as_text(result), encoding="utf-8", newline="\n")
    print(cloud.as_text(result))


if __name__ == "__main__":
    main()
