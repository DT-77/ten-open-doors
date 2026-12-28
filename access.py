"""Who can get in? Builds both versions on LocalStack, which checks access rules.

  python access.py     needs Docker, a LocalStack account, and its key in LOCALSTACK_AUTH_TOKEN

LocalStack is a stand-in for AWS on this computer. Its answers were checked on a test bucket first:
  it judges people with a key correctly,
  but it lets in everybody without a key, and it ignores "block public access" and "only encrypted".
So the stranger here is someone with a different AWS account. nokey.py answers the rest.
"""
import base64
import json
import os
import re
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
        self.name = f"ten-open-doors-{self.port}"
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
                "TF_VAR_guardduty": "false",  # LocalStack does not have it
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


def changes_by_hand(stack, version, state):
    """Three things someone could click together in AWS. How many does Terraform notice and undo?"""
    start = set(cloud.changes(stack, version, state))
    if start - {"aws_instance.web"}:  # LocalStack forgets the disk of the old server, which doesn't matter here
        sys.exit(f"{version}: {start} differs before anybody touched it, so this test proves nothing.")
    ec2, iam, s3 = stack.client("ec2"), stack.client("iam"), stack.client("s3")
    group = ec2.describe_security_groups(Filters=[{"Name": "group-name", "Values": ["kelip-web"]}])["SecurityGroups"][0]
    everybody = {"Sid": "ByHand", "Effect": "Allow", "Principal": "*", "Action": "s3:*", "Resource": f"arn:aws:s3:::{cloud.BUCKET}/*"}

    ec2.authorize_security_group_ingress(GroupId=group["GroupId"], IpPermissions=[
        {"IpProtocol": "tcp", "FromPort": 3389, "ToPort": 3389, "IpRanges": [{"CidrIp": "0.0.0.0/0"}]}])
    iam.put_role_policy(RoleName="kelip-web", PolicyName="by-hand",
                        PolicyDocument=rules({"Effect": "Allow", "Action": "*", "Resource": "*"}))
    s3.put_bucket_policy(Bucket=cloud.BUCKET, Policy=rules(everybody))

    noticed = set(cloud.changes(stack, version, state)) - start
    cloud.terraform(stack, version, state, "apply", "-auto-approve")
    ports = {rule.get("FromPort") for rule in
             ec2.describe_security_groups(GroupIds=[group["GroupId"]])["SecurityGroups"][0]["IpPermissions"]}
    undone = [3389 not in ports,
              "by-hand" not in iam.list_role_policies(RoleName="kelip-web")["PolicyNames"],
              "ByHand" not in s3.get_bucket_policy(Bucket=cloud.BUCKET)["Policy"]]
    if len(noticed) != sum(undone):
        sys.exit(f"{version}: noticed {noticed}, but undone {undone}.")
    return f"{sum(undone)} of 3"


def delete_a_log(stack):
    """The owner may do everything, and still can't delete a locked log."""
    s3, log = stack.client("s3"), {"Bucket": f"kelip-audit-{cloud.ACCOUNT}", "Key": "test.log"}
    version = s3.put_object(**log, Body=b"who did what")["VersionId"]
    if s3.get_object_retention(**log, VersionId=version)["Retention"]["Mode"] != "COMPLIANCE":
        sys.exit("The log did not get its lock.")
    return allowed(s3.delete_object, **log, VersionId=version, BypassGovernanceRetention=True)


def key_in_code(stack):
    """Look through the start scripts of all servers, like a thief who got hold of the code."""
    ec2 = stack.client("ec2")
    servers = [i["InstanceId"] for r in ec2.describe_instances()["Reservations"] for i in r["Instances"]]
    scripts = [ec2.describe_instance_attribute(InstanceId=i, Attribute="userData")["UserData"].get("Value", "") for i in servers]
    for template in ec2.describe_launch_templates()["LaunchTemplates"]:
        for v in ec2.describe_launch_template_versions(LaunchTemplateId=template["LaunchTemplateId"])["LaunchTemplateVersions"]:
            scripts.append(v["LaunchTemplateData"].get("UserData", ""))
    if not any(scripts):
        sys.exit("There are no start scripts to look through, so this test proves nothing.")
    text = "\n".join(base64.b64decode(s).decode() for s in scripts)
    found = re.search(r"AWS_ACCESS_KEY_ID=(\S+)\s+AWS_SECRET_ACCESS_KEY=(\S+)", text)
    return found.groups() if found else None


def copy_on_the_road(stack):
    """LocalStack has no private road. So copy the server's role without that one condition, to see that the rest works.
    It has to be a copy, because LocalStack remembers its first answer for a role."""
    iam = stack.client("iam")
    iam.create_role(RoleName="kelip-web-copy", AssumeRolePolicyDocument=rules(
        {"Effect": "Allow", "Principal": {"Service": "ec2.amazonaws.com"}, "Action": "sts:AssumeRole"}))
    for name in iam.list_role_policies(RoleName="kelip-web")["PolicyNames"]:
        policy = iam.get_role_policy(RoleName="kelip-web", PolicyName=name)["PolicyDocument"]
        for statement in policy["Statement"]:
            if "aws:SourceVpce" in statement.get("Condition", {}).get("StringEquals", {}):
                del statement["Condition"]
        iam.put_role_policy(RoleName="kelip-web-copy", PolicyName=name, PolicyDocument=json.dumps(policy))
    return "kelip-web-copy"


def act_as(stack, tester, role):
    """Become the web server. Its rights stay the same, only "who may be the server" changes for this test."""
    stack.client("iam").update_assume_role_policy(RoleName=role, PolicyDocument=rules(
        {"Effect": "Allow", "Principal": {"AWS": f"arn:aws:iam::{cloud.ACCOUNT}:user/tester"}, "Action": "sts:AssumeRole"}))
    keys = stack.client("sts", *tester).assume_role(
        RoleArn=f"arn:aws:iam::{cloud.ACCOUNT}:role/{role}", RoleSessionName="test")["Credentials"]
    return [keys["AccessKeyId"], keys["SecretAccessKey"], keys["SessionToken"]]


def bring_back(stack, invoice, text):
    """Is the old text still there after someone wrote over it?"""
    s3 = stack.client("s3")
    versions = s3.list_object_versions(Bucket=invoice["Bucket"], Prefix=invoice["Key"])["Versions"]
    texts = [s3.get_object(**invoice, VersionId=v["VersionId"])["Body"].read() for v in versions]
    if s3.get_object(**invoice)["Body"].read() == text:
        sys.exit("The invoice was not overwritten, so this test proves nothing.")
    return "yes" if text in texts else "no"


def listen(stack, topic):
    """Subscribe to one alarm. Returns a function that says which events it reported since the last time."""
    sqs = stack.client("sqs")
    queue = sqs.create_queue(QueueName=topic)["QueueUrl"]
    arn = sqs.get_queue_attributes(QueueUrl=queue, AttributeNames=["QueueArn"])["Attributes"]["QueueArn"]
    sqs.set_queue_attributes(QueueUrl=queue, Attributes={"Policy": rules(
        {"Effect": "Allow", "Principal": {"Service": "sns.amazonaws.com"}, "Action": "sqs:SendMessage", "Resource": arn})})
    stack.client("sns").subscribe(TopicArn=f"arn:aws:sns:ap-southeast-1:{cloud.ACCOUNT}:{topic}", Protocol="sqs", Endpoint=arn)

    def heard():
        names = set()
        for _ in range(3):
            for m in sqs.receive_message(QueueUrl=queue, WaitTimeSeconds=2, MaxNumberOfMessages=10).get("Messages", []):
                detail = json.loads(json.loads(m["Body"])["Message"])["detail"]
                names.add(detail.get("test") or detail["eventName"])
                sqs.delete_message(QueueUrl=queue, ReceiptHandle=m["ReceiptHandle"])
        return names
    return heard


def ring(stack):
    """Send events the way AWS would: harmless ones, dangerous ones, strange ones, and one about a silenced alarm."""
    events, iam = stack.client("events"), stack.client("iam")
    # LocalStack doesn't say which account is asking, so it refuses the right one too. The roles get a copy without that condition.
    for role in ("kelip-alarm-sends", "kelip-guard-sends"):
        trust = iam.get_role(RoleName=role)["Role"]["AssumeRolePolicyDocument"]
        for statement in trust["Statement"]:
            del statement["Condition"]
        iam.update_assume_role_policy(RoleName=role, PolicyDocument=json.dumps(trust))
    alarm, guard = listen(stack, "kelip-alarm"), listen(stack, "kelip-guard")

    def send(kind, *details):
        events.put_events(Entries=[{"Source": "test", "DetailType": kind, "Detail": json.dumps(d)} for d in details])

    def happens(*names):
        send("AWS API Call via CloudTrail", *({"eventName": name} for name in names))

    def login(name, who, second_step):
        return {"test": name, "eventName": "ConsoleLogin", "userIdentity": {"type": who},
                "additionalEventData": {"MFAUsed": second_step}}

    happens("CreateBucket", "StopLogging")
    send("AWS Console Sign In via CloudTrail", login("main login", "Root", "Yes"),
         login("only a password", "IAMUser", "No"), login("normal login", "IAMUser", "Yes"))
    send("GuardDuty Finding", {"test": "serious", "severity": 8}, {"test": "small", "severity": 2})
    first = alarm()
    if first & {"CreateBucket", "normal login", "small"}:
        sys.exit("The alarm also rings for harmless things.")
    strange = {"main login", "only a password", "serious"}
    events.disable_rule(Name="kelip-alarm")
    happens("DisableRule")
    if alarm():
        sys.exit("The alarm still rings after it was switched off, so this test proves nothing.")
    guarded = guard() == {"DisableRule"}
    # Now the other way: the guard loses its right to send, and the alarm must report it.
    events.enable_rule(Name="kelip-alarm")
    iam.delete_role_policy(RoleName="kelip-guard-sends", PolicyName="send")
    happens("DeleteRolePolicy")
    guarded = guarded and alarm() == {"DeleteRolePolicy"}
    if guard():
        sys.exit("The guard still sends without the right to send, so this test proves nothing.")
    return {"alarm": "yes" if "StopLogging" in first else "no", "strange": "yes" if strange <= first else "no",
            "guard": "yes" if guarded else "no"}


def try_version(version):
    with LocalStack() as stack, tempfile.TemporaryDirectory() as folder:
        state = Path(folder, "practice.tfstate")
        cloud.terraform(stack, version, state, "apply", "-auto-approve")
        result = {"changes_noticed": changes_by_hand(stack, version, state)}
        result["log_deleted"] = delete_a_log(stack) if version == "after" else "there is no log"
        result.update(ring(stack) if version == "after" else dict.fromkeys(("alarm", "strange", "guard"), "there is no alarm"))
        owner, invoice = stack.client("s3"), {"Bucket": cloud.BUCKET, "Key": KEY}
        owner.put_object(**invoice, Body=b"Invoice 0001, made up")

        # Someone who saw the code tries the key in it, from their own computer.
        key = key_in_code(stack)
        result["code_reads"] = allowed(stack.client("s3", *key).get_object, **invoice) if key else "there is no key"

        # The stranger may do everything in their own account, so only our rules can stop them.
        stranger = stack.client("s3", *make_user(stack, STRANGER, "stranger", "s3:*"))
        result["stranger_reads"] = allowed(stranger.get_object, **invoice)

        # First with the server's key on this computer, which is not on the private road. Then as the server itself.
        tester = make_user(stack, cloud.ACCOUNT, "tester", "sts:AssumeRole")
        result["stolen_key"] = allowed(stack.client("s3", *act_as(stack, tester, "kelip-web")).get_object, **invoice)
        server = act_as(stack, tester, copy_on_the_road(stack))
        storage = stack.client("s3", *server)
        result["server_reads"] = allowed(storage.get_object, **invoice)
        result["server_saves"] = allowed(storage.put_object, **invoice, Body=b"Invoice 0001, changed")
        result["brought_back"] = bring_back(stack, invoice, b"Invoice 0001, made up")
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
