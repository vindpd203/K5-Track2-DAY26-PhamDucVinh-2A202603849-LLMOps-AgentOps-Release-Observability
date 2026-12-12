"""Boundary and evidence checks beyond the public happy paths."""

from copy import deepcopy

import pytest

from lab.bundle import compute_digest
from lab.gate import QUALITY_CHECKS, REQUIRED_METRICS, decide
from test_public import BUNDLE, FakeBundle, FakeRegistry


def test_digest_nested_order_and_all_pinned_fields():
    reordered = deepcopy(BUNDLE)
    reordered["params"] = dict(reversed(list(BUNDLE["params"].items())))
    assert compute_digest(reordered) == compute_digest(BUNDLE)
    for field, value in (("model", "logix-pro"), ("prompt", "Other prompt"),
                         ("params", {"temperature": 0.9}), ("tools", [])):
        assert compute_digest({**BUNDLE, field: value}) != compute_digest(BUNDLE)
    assert compute_digest({"model": "x"}) != compute_digest({"model": "x", "tools": None})


@pytest.mark.parametrize("side", ["baseline", "candidate"])
@pytest.mark.parametrize("key", REQUIRED_METRICS)
@pytest.mark.parametrize("missing", [True, False])
def test_missing_evidence_precedes_quality_failure(policy, metrics, side, key, missing):
    reports = {"baseline": metrics(), "candidate": metrics(tool_error_rate=1)}
    if missing:
        reports[side].pop(key)
    else:
        reports[side][key] = None
    result = decide(reports["baseline"], reports["candidate"], policy)
    assert result["decision"] == "INCONCLUSIVE"
    assert any(side in reason and key in reason for reason in result["reasons"])


def test_gate_checks_every_failure(policy, metrics):
    result = decide(metrics(), metrics(json_valid_rate=0, tool_error_rate=1, score=0,
                                      p95_latency_ms=10000, cost_per_item_usd=1), policy)
    assert result["decision"] == "FAIL"
    assert [check["name"] for check in result["checks"]] == list(QUALITY_CHECKS)
    assert len(result["reasons"]) == 5


def test_exact_policy_boundaries_pass(policy, metrics):
    baseline = metrics()
    candidate = metrics(n=policy["min_samples"], judge_coverage=policy["min_judge_coverage"],
                        json_valid_rate=policy["absolute"]["json_valid_rate_min"],
                        tool_error_rate=policy["absolute"]["tool_error_rate_max"],
                        score=baseline["score"] - policy["relative"]["score_drop_max"],
                        p95_latency_ms=baseline["p95_latency_ms"] * policy["relative"]["p95_latency_ratio_max"],
                        cost_per_item_usd=baseline["cost_per_item_usd"] * policy["relative"]["cost_ratio_max"])
    assert decide(baseline, candidate, policy)["decision"] == "PASS"


@pytest.mark.parametrize("key", ["p95_latency_ms", "cost_per_item_usd"])
@pytest.mark.parametrize("value", [0, -1])
def test_nonpositive_baseline_denominator_is_inconclusive(policy, metrics, key, value):
    assert decide(metrics(**{key: value}), metrics(), policy)["decision"] == "INCONCLUSIVE"


@pytest.mark.parametrize("decision,override,action,production", [
    ("INCONCLUSIVE", None, "paused", 1),
    ("INCONCLUSIVE", {"name": "emergency-promotion-v1", "reason": "lab simulation", "ticket": "INC-26"},
     "override-promoted", 2),
    ("FAIL", {"name": "emergency-promotion-v1", "reason": "lab simulation", "ticket": "INC-26"},
     "override-promoted", 2),
])
def test_release_audit_and_label(tmp_path, policy, decision, override, action, production):
    import json
    from lab.release import AUDIT_FIELDS, decide_and_record

    registry = FakeRegistry()
    path = tmp_path / "audit.jsonl"
    record = decide_and_record(release_id="rel-boundary", gate_result={"decision": decision},
                               candidate=FakeBundle(), baseline_entry=registry.by_label(), registry=registry,
                               audit_path=path, policy=policy, dataset_version="ds-test", evidence={},
                               actor="tester", override=override)
    assert set(record) == set(AUDIT_FIELDS)
    assert record["action"] == action
    assert record["production_version_after"] == production
    assert registry.by_label()["version"] == production
    assert record["override"] == override
    assert [json.loads(line) for line in path.read_text().splitlines()] == [record]


@pytest.mark.parametrize("override", [
    {}, {"name": "unapproved", "reason": "urgent", "ticket": "INC-26"},
    {"name": "emergency-promotion-v1", "reason": "   ", "ticket": "INC-26"},
    {"name": "emergency-promotion-v1", "reason": "urgent", "ticket": None},
])
def test_invalid_override_does_not_promote_or_audit(tmp_path, policy, override):
    from lab.release import decide_and_record

    registry = FakeRegistry()
    path = tmp_path / "audit.jsonl"
    with pytest.raises(ValueError):
        decide_and_record(release_id="rel-invalid", gate_result={"decision": "FAIL"},
                          candidate=FakeBundle(), baseline_entry=registry.by_label(), registry=registry,
                          audit_path=path, policy=policy, dataset_version="ds-test", evidence={},
                          actor="tester", override=override)
    assert registry.by_label()["version"] == 1
    assert not path.exists()
