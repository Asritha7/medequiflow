"""Small artificial paired populations; these tests do not open benchmark inputs."""
import numpy as np
import pytest

from scripts.analyze_phase8 import contrast, draws, policy


def test_cases_share_a_seed_and_bootstrap_draw():
    a = np.array([[0.,0.],[10.,10.]])
    b = np.ones_like(a)
    weights = draws(2)
    assert np.array_equal(weights, draws(2))
    assert np.all(weights.sum(axis=1)==2)
    result = contrast(a,b,weights)
    assert result["seed_deltas"] == [-1,9]
    assert result["absolute_delta"]["value"] == 4
    assert result["absolute_delta"]["ci95"] == [-1,9]
    assert (result["wins"],result["losses"]) == (2,2)


def test_missing_pairs_are_conditional_and_never_zero():
    a = np.array([[2.,np.nan],[0.,0.]])
    b = np.array([[1.,100.],[0.,0.]])
    r = contrast(a,b,draws(2))
    assert (r["paired"],r["unknown"],r["ties"]) == (3,1,2)
    assert r["absolute_delta"]["value"] == .5
    assert r["relative_improvement_pct"]["value"] == -100
    assert 0 < r["relative_improvement_pct"]["undefined_draws"] < 10000


def test_zero_denominator_keeps_absolute_delta():
    r = contrast(np.ones((2,1)),np.zeros((2,1)),draws(2))
    assert r["relative_improvement_pct"] == dict(value=None, ci95=None, undefined_draws=10000)
    assert r["absolute_delta"]["ci95"] == [1,1]


def test_fallback_uses_matched_baseline_and_preserves_null_candidate():
    r = dict(policy_arm="baseline",fallback_reason="blocked",
             evidence=dict(baseline=dict(object_sha256="matched"),candidate=None))
    assert policy(r) == "matched"
    assert r["evidence"]["candidate"] is None
    assert policy(dict(policy_arm=None)) is None
    with pytest.raises(ValueError):
        policy(dict(r,fallback_reason=None))
