"""Who can get in? Builds both versions on LocalStack, which checks access rules.

  python access.py     needs Docker, a LocalStack account, and its key in LOCALSTACK_AUTH_TOKEN

LocalStack is a stand-in for AWS on this computer. Its answers were checked on a test bucket first:
  it judges people with a key correctly,
  but it lets in everybody without a key, and it ignores "block public access" and "only encrypted".
So the stranger here is someone with a different AWS account.
"""
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError

import cloud

# LocalStack 2026.12.2, pinned to the exact image.
IMAGE = ("localstack/localstack-pro:2026.12.2"
         "@sha256:349da56192e867d06d2abb12738922be402bbd2d547f96e352ea6520bd1a51e3")
HOST = "localhost.localstack.cloud"  # always points to this computer
STRANGER = "999999999999"
KEY = "invoice-0001.txt"


class LocalStack:
    """LocalStack in Docker, only reachable from this computer."""

    def __enter__(self):
        if not os.environ.get("LOCALSTACK_AUTH_TOKEN"):
            sys.exit("The LocalStack key is missing. Save it in LOCALSTACK_AUTH_TOKEN and open a new terminal.")
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            self.port = s.getsockname()[1]
        self.name = f"cloud-before-after-{self.port}"
        subprocess.run([cloud.tool("docker"), "run", "-d", "--rm", "--name", self.name,
                        "-p", f"127.0.0.1:{self.port}:4566", "-e", "LOCALSTACK_AUTH_TOKEN", "-e", "ENFORCE_IAM=1",
                        "-e", "DISABLE_EVENTS=1", "-e", "EC2_VM_MANAGER=mock", IMAGE],
                       check=True, capture_output=True)
        for _ in range(60):
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/_localstack/health", timeout=2) as answer:
                    if json.load(answer).get("edition") == "pro":
                        return self
            except OSError:
                pass
            time.sleep(1)
        self.__exit__()
        sys.exit("LocalStack did not start. Is the key right, and is Docker running?")

    def __exit__(self, *_):
        subprocess.run([cloud.tool("docker"), "stop", self.name], capture_output=True)

    def settings(self):
        clean = {k: v for k, v in os.environ.items() if not k.upper().startswith(("AWS_", "LOCALSTACK_"))}
        return {**clean,
                "AWS_ACCESS_KEY_ID": cloud.ACCOUNT, "AWS_SECRET_ACCESS_KEY": "practice",
                "AWS_CONFIG_FILE": os.devnull, "AWS_SHARED_CREDENTIALS_FILE": os.devnull,
                "AWS_EC2_METADATA_DISABLED": "true", "AWS_ENDPOINT_URL": f"https://{HOST}:{self.port}",
                # Everything else goes to a closed door, so the real AWS can't be reached.
                "HTTPS_PROXY": "http://127.0.0.1:9", "NO_PROXY": HOST,
                "TF_IN_AUTOMATION": "true", "CHECKPOINT_DISABLE": "true"}

    def client(self, service, key=cloud.ACCOUNT, secret="practice", token=None):
        return boto3.client(service, region_name="ap-southeast-1", endpoint_url=f"https://{HOST}:{self.port}",
                            aws_access_key_id=key, aws_secret_access_key=secret, aws_session_token=token,
                            config=Config(s3={"addressing_style": "path"}, retries={"max_attempts": 1}))


def allowed(action, **details):
    """yes or no. Any other answer than "access denied" is a fault in the test and stops it."""
    try:
        action(**details)
        return "yes"
    except ClientError as error:
        if error.response["Error"]["Code"] in ("AccessDenied", "AccessDeniedException"):
            return "no"
        raise


def rules(*statements):
    return json.dumps({"Version": "2012-10-17", "Statement": list(statements)})


def make_user(stack, account, name, actions):
    iam = stack.client("iam", account)
    iam.create_user(UserName=name)
    iam.put_user_policy(UserName=name, PolicyName="rights",
                        PolicyDocument=rules({"Effect": "Allow", "Action": actions, "Resource": "*"}))
    key = iam.create_access_key(UserName=name)["AccessKey"]
    return key["AccessKeyId"], key["SecretAccessKey"]


def try_version(version):
    with LocalStack() as stack, tempfile.TemporaryDirectory() as folder:
        cloud.terraform(stack, version, Path(folder, "practice.tfstate"), "apply", "-auto-approve")
        owner, invoice = stack.client("s3"), {"Bucket": cloud.BUCKET, "Key": KEY}
        owner.put_object(**invoice, Body=b"Invoice 0001, made up")

        # The stranger may do everything in their own account, so only our rules can stop them.
        stranger = stack.client("s3", *make_user(stack, STRANGER, "stranger", "s3:*"))
        result = {"stranger_reads": allowed(stranger.get_object, **invoice)}

        # Act as the web server. Its rights stay the same, only "who may be the server" changes for this test.
        tester = make_user(stack, cloud.ACCOUNT, "tester", "sts:AssumeRole")
        stack.client("iam").update_assume_role_policy(RoleName="kelip-web", PolicyDocument=rules(
            {"Effect": "Allow", "Principal": {"AWS": f"arn:aws:iam::{cloud.ACCOUNT}:user/tester"},
             "Action": "sts:AssumeRole"}))
        role = stack.client("sts", *tester).assume_role(
            RoleArn=f"arn:aws:iam::{cloud.ACCOUNT}:role/kelip-web", RoleSessionName="test")["Credentials"]
        server = [role["AccessKeyId"], role["SecretAccessKey"], role["SessionToken"]]
        storage = stack.client("s3", *server)
        result["server_reads"] = allowed(storage.get_object, **invoice)
        result["server_saves"] = allowed(storage.put_object, **invoice, Body=b"Invoice 0001, changed")
        result["server_deletes"] = allowed(storage.delete_object, **invoice)
        result["server_makes_users"] = allowed(stack.client("iam", *server).create_user, UserName="intruder")

        # Control: the same stranger must get in when the bucket is public, and must not when it is private.
        # Otherwise LocalStack answers for the wrong reason and nothing above counts.
        owner.put_object(**invoice, Body=b"Invoice 0001, made up")
        owner.delete_bucket_policy(Bucket=cloud.BUCKET)
        private = allowed(stranger.get_object, **invoice)
        owner.put_bucket_policy(Bucket=cloud.BUCKET, Policy=rules(
            {"Effect": "Allow", "Principal": "*", "Action": "s3:GetObject", "Resource": f"arn:aws:s3:::{cloud.BUCKET}/*"}))
        public = allowed(stranger.get_object, **invoice)
        if (private, public) != ("no", "yes"):
            sys.exit(f"{version}: LocalStack does not judge the stranger correctly, so this test proves nothing.")
        return result


def main():
    with ThreadPoolExecutor() as pool:
        result = dict(zip(cloud.VERSIONS, pool.map(try_version, cloud.VERSIONS)))
    (cloud.ROOT / "scans/access.json").write_text(cloud.as_text(result), encoding="utf-8", newline="\n")
    print(cloud.as_text(result))


if __name__ == "__main__":
    main()
