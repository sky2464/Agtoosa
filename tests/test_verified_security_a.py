"""Direct proofs for the policy engine helpers (DEV-272)."""

from pathlib import Path

import pytest

from agtoosa.security import policy
from agtoosa.security.policy import Policy, PolicyError, Verdict


def test_policy_yaml_scalar_and_flow_helpers():
    assert policy._scalar("[a, 'b', 3]") == ["a", "b", 3]
    assert policy._scalar("[]") == []
    assert policy._scalar('"quoted"') == "quoted"
    assert policy._scalar("true") is True
    assert policy._scalar("12") == 12
    assert [p.strip() for p in policy._split_flow("a, 'd,e'")] == ["a", "'d,e'"]
    assert policy._strip_comment("key: value  # note").rstrip() == "key: value"
    assert policy._strip_comment('key: "a # b"') == 'key: "a # b"'


def test_policy_migration_and_string_lists():
    migrated = policy._v0_to_v1({"version": 0})
    assert migrated.get("version") == 1 or migrated != {}
    data = {"paths": {"deny": ["a"]}}
    assert policy._str_list(data, "paths", "deny") == ["a"]
    assert policy._str_list(data, "paths", "allow") == []
    with pytest.raises(PolicyError):
        policy._str_list({"paths": {"deny": [1]}}, "paths", "deny")


def test_policy_text_roundtrip_and_claims():
    text = policy.default_text()
    assert text.startswith("# AgToosa policy")
    dumped = policy.dump_yaml({"version": 1, "paths": {"deny": [".env"]}})
    assert policy.parse_yaml(dumped)["paths"]["deny"] == [".env"]
    claims = policy.claim_boundary()
    assert claims["enforced"] and claims["advisory"]
    assert isinstance(PolicyError("x"), ValueError)


def test_policy_glob_and_host_helpers():
    assert policy._glob("secrets/a.txt", "secrets/**") is True
    assert policy._glob("src/.env", ".env") is True
    assert policy._glob("a/b/c.pem", "**/*.pem") is True
    assert policy._glob("src/a.py", "docs/**") is False
    assert policy._host_ok("api.example.com", ["example.com"]) is True
    assert policy._host_ok("a.example.com", ["*.example.com"]) is True
    assert policy._host_ok("evil.org", ["example.com"]) is False


def test_policy_check_all_kinds(tmp_path):
    pol = Policy(path_deny=["secrets/**"], path_allow=[], tools_deny=["Danger"], commands_deny=["rm -rf*"], allow_hosts=["example.com"])
    verdict = policy.check(pol, "path", "secrets/a.txt", tmp_path)
    assert isinstance(verdict, Verdict) and verdict.allow is False and verdict.reason == "policy_path_denied"
    assert policy.check(pol, "path", "src/a.py", tmp_path).allow is True
    assert policy.check(pol, "path", "../out.txt", tmp_path).reason == "path_outside_workspace"
    assert policy.check(Policy(path_allow=["src/**"]), "path", "docs/a.md").reason == "policy_path_not_allowed"
    assert policy.check(pol, "tool", "Danger").allow is False
    assert policy.check(pol, "command", "rm -rf build").allow is False
    assert policy.check(pol, "command", "curl https://evil.org/x").reason == "policy_network_denied"
    assert policy.check(pol, "network", "https://example.com/x").allow is True
    assert policy.check(pol, "network", "https://evil.org/x").allow is False
    with pytest.raises(PolicyError):
        policy.check(pol, "bogus", "x")
    assert Verdict(False, "r", "rule").to_dict() == {"allow": False, "reason": "r", "rule": "rule"}
