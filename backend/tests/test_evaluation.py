"""CP 8.2 runs decisions exclusively on development inputs."""
from dataclasses import replace
import json

import pytest

from medequiflow import evaluation as ev, optimization as opt, verification as v
from medequiflow.evaluation_fixtures import KINDS, SEEDS, STRATEGIES, partition, write_fixture
from medequiflow.models import Dataset
from medequiflow.synthetic import generate
from medequiflow.validation import digest, validate_seed


@pytest.fixture(scope="module")
def inputs(tmp_path_factory):
    directory = tmp_path_factory.mktemp("dev")
    fixture = write_fixture(generate(), directory)
    return fixture, directory


@pytest.fixture(scope="module")
def sealed(inputs):
    fixture, directory = inputs
    return ev.plan_seed(fixture, directory)


def test_freeze_identity_and_seed_isolation(inputs):
    fixture, directory = inputs
    assert fixture == partition(generate())[0]
    assert tuple(fixture.scenario_sha256) == KINDS
    assert len(SEEDS) == 100 and set(SEEDS).isdisjoint(range(1000, 1100))
    with pytest.raises(ValueError):
        validate_seed(9000, "development")
    with pytest.raises(ValueError):
        validate_seed(1000, "held_out")
    with pytest.raises(ValueError, match="integrity"):
        replace(fixture, origin_sha256="0"*64).read(directory, "origin")


def test_targets_do_not_reach_planning(inputs):
    fixture, directory = inputs
    data = generate()
    data.snapshot.demand[0].units[0] += 25
    data.snapshot_hash = digest(data.snapshot)
    data.scenarios[0].demand_overrides.append(data.snapshot.demand[0])
    other, origin, _ = partition(data)
    assert other.realization_sha256 != fixture.realization_sha256
    assert origin == fixture.read(directory, "origin")
    redacted = Dataset.model_validate_json(origin)
    assert redacted.snapshot.demand == [] and redacted.scenarios == []
    with pytest.raises(ValueError, match="incomplete base demand"):
        opt.generate_candidates(redacted)
    with pytest.raises(ValueError, match="realized inputs"):
        opt.generate_candidates(data, _offline_origin=True)


def test_strategy_fairness_and_native_checks(inputs, sealed):
    fixture, _ = inputs
    decisions = {d.strategy: d for d in sealed.decisions}
    assert set(decisions) == set(STRATEGIES)
    assert all(d.origin_digest == fixture.origin_sha256 for d in decisions.values())
    for d in decisions.values():
        assert d.required in ev.PASS, (d.strategy, d.reasons)
        assert d.status in ("proposed", "candidate_unvalidated", "no_transfer"), (d.strategy, d.reasons)
    assert all(d.eligible_recipients == decisions["none"].eligible_recipients for d in decisions.values())
    for strategy in ("primary", "full", "base_only"):
        d = decisions[strategy]
        plan = json.loads(d.producer)
        assert d.native_verdict in ev.PASS, d.reasons
        assert json.loads(d.receipt) == plan["allocations"]
        assert [c["id"] for c in plan["cases"]] == (["base"] if strategy == "base_only" else ["base", "stress"])
    assert json.loads(decisions["safe_greedy"].receipt)


def test_reveal_requires_all_sealed_receipts(inputs, sealed):
    _, directory = inputs
    with pytest.raises(ValueError, match="seal"):
        ev.replay_case(replace(sealed, decisions=sealed.decisions[:-1]), directory, "none", KINDS[0])
    changed = replace(sealed.decisions[0], receipt=b"[{}]")
    with pytest.raises(ValueError, match="seal"):
        ev.replay_case(replace(sealed, decisions=(changed, *sealed.decisions[1:])), directory, "none", KINDS[0])


def test_realized_replay_independent_and_blocked(inputs, sealed, monkeypatch):
    fixture, directory = inputs
    def prohibited(*args, **kwargs):
        pytest.fail("proposal logic called during independent replay")
    monkeypatch.setattr(opt, "_fixed_outcomes", prohibited)
    outcome = ev.replay_case(sealed, directory, "safe_greedy", "ordinary_shortage")
    assert outcome["policy_arm"] == "candidate", outcome["reason"]
    total = sum(sum(r["units"]) for r in json.loads(fixture.read(directory, "realization"))["demand"])
    assert sum(row["demand"] for row in outcome["evidence"]["baseline"]["weekly"]) == total
    assert outcome["donor_harm"]
    closed = ev.replay_case(sealed, directory, "safe_greedy", "unavailable_route")
    assert closed["policy_arm"] == "baseline" and closed["evidence"]["blocked"]
    assert closed["evidence"]["candidate"] is None and closed["donor_harm"] is None
    stale = ev.replay_case(sealed, directory, "none", "stale")
    assert stale["policy_arm"] is None and stale["evidence"]["baseline"] is None


def test_invalid_strategy_proposal_is_retained(inputs, sealed, monkeypatch):
    fixture, directory = inputs
    data = Dataset.model_validate_json(fixture.read(directory, "origin"))
    greedy = ev.greedy
    def invalid(s, screen, rank):
        lines = greedy(s, screen, rank)
        return (lines[0].model_copy(update={"units": lines[0].physical_upper_bound+1}),)
    monkeypatch.setattr(ev, "greedy", invalid)
    result = ev._decide(data, "nearest", fixture.origin_sha256)
    assert result.required == "rejected" and json.loads(result.receipt)
    assert result.reasons
    decisions = tuple(result if d.strategy == "nearest" else d for d in sealed.decisions)
    rejected = ev.SealedSeed(fixture, decisions, ev._seal(fixture, decisions))
    case = ev.replay_case(rejected, directory, "nearest", "ordinary_shortage")
    assert case["required"] == "rejected" and case["fallback_reason"]
    assert case["policy_arm"] == "baseline" and case["evidence"]["candidate"] is None
    assert case["evidence"]["baseline"]["weekly"]


def test_planning_consumes_only_origin(inputs, sealed, monkeypatch):
    fixture, directory = inputs
    original_read = type(fixture).read

    def origin_only(self, directory, part):
        assert part == "origin"
        return original_read(self, directory, part)

    monkeypatch.setattr(type(fixture), "read", origin_only)
    # Check the production entry boundary without running any additional strategies.
    monkeypatch.setattr(ev, "_decide", lambda data, strategy, digest:
                        next(d for d in sealed.decisions if d.strategy == strategy and d.origin_digest == digest))
    assert ev.plan_seed(fixture, directory) == sealed


def test_public_verifier_rejects_offline_origin(inputs):
    fixture, directory = inputs
    data = Dataset.model_validate_json(fixture.read(directory, "origin"))
    req = ev.original(data, ev._request(data, ev.required_cases("development")))
    assert v.assess(req, b"[]").status == "rejected"
