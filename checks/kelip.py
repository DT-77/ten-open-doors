"""Own rules for Checkov, for what it does not ask by itself. They look at every part, also at parts added later."""
import json

from checkov.common.models.enums import CheckCategories, CheckResult
from checkov.terraform.checks.resource.base_resource_check import BaseResourceCheck


def one(value):
    return value[0] if isinstance(value, list) and value else value


def as_list(value):
    return value if isinstance(value, list) else [value]


def statements(conf):
    """The rules inside a policy. None means that Checkov could not work out the text."""
    policy = one(conf.get("policy"))
    if isinstance(policy, str):
        try:
            policy = json.loads(policy)
        except json.JSONDecodeError:
            return None
    return as_list(policy["Statement"]) if isinstance(policy, dict) and "Statement" in policy else None


class NothingToEverywhere(BaseResourceCheck):
    def __init__(self):
        super().__init__(name="Nothing inside may send traffic to the whole internet", id="CKV_KELIP_1",
                         categories=[CheckCategories.NETWORKING],
                         supported_resources=["aws_vpc_security_group_egress_rule"])

    def scan_resource_conf(self, conf):
        everywhere = one(conf.get("cidr_ipv4")) == "0.0.0.0/0" or one(conf.get("cidr_ipv6")) == "::/0"
        return CheckResult.FAILED if everywhere else CheckResult.PASSED


class OnlyEncrypted(BaseResourceCheck):
    def __init__(self):
        super().__init__(name="Every bucket policy refuses connections that are not encrypted", id="CKV_KELIP_2",
                         categories=[CheckCategories.ENCRYPTION], supported_resources=["aws_s3_bucket_policy"])

    def scan_resource_conf(self, conf):
        for s in statements(conf) or []:  # a text that can't be read fails, so nobody overlooks it
            secure = s.get("Condition", {}).get("Bool", {}).get("aws:SecureTransport")
            if s["Effect"] == "Deny" and s.get("Principal") == "*" and s.get("Action") == "s3:*" \
                    and str(secure).lower() == "false":
                return CheckResult.PASSED
        return CheckResult.FAILED


class NoWildcardRights(BaseResourceCheck):
    def __init__(self):
        super().__init__(name="No role gets every right of a service", id="CKV_KELIP_3",
                         categories=[CheckCategories.IAM],
                         supported_resources=["aws_iam_role_policy", "aws_iam_policy"])

    def scan_resource_conf(self, conf):
        found = statements(conf)
        if found is None:
            return CheckResult.FAILED
        rights = [a for s in found if s["Effect"] == "Allow" for a in as_list(s.get("Action", "*"))]
        return CheckResult.FAILED if any(a.endswith("*") for a in rights) else CheckResult.PASSED


class NoPermanentKeys(BaseResourceCheck):
    def __init__(self):
        super().__init__(name="Nobody gets a key that never expires", id="CKV_KELIP_5",
                         categories=[CheckCategories.SECRETS], supported_resources=["aws_iam_access_key"])

    def scan_resource_conf(self, conf):
        return CheckResult.FAILED


for rule in (NothingToEverywhere, OnlyEncrypted, NoWildcardRights, NoPermanentKeys):
    rule()
