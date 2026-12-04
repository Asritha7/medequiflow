from copy import deepcopy

import pytest

from scripts import run_phase8 as runner
from scripts.phase8_attribution import integrity, weekly_attribution


def records():
    decision = dict(required="passed_modeled_checks", native_verdict="passed_modeled_checks",
                    producer_status="candidate_unvalidated", allocations=[{"units":1}], receipt_sha256="receipt")
    row = dict(policy_arm="candidate", required=decision["required"], producer_status=decision["producer_status"],
               status="risk", fallback_reason=None, receipt_sha256="receipt",
               evidence={"baseline":{"object_sha256":"base"}, "candidate":{"object_sha256":"candidate"}})
    return decision, row


def verdict(decision, row, balance=lambda _:True):
    controls = {"invalid":"rejected", "valid":"passed_modeled_checks"}
    return integrity({(1000,"full"):decision}, {(1000,"full","ordinary_shortage"):row}, controls, controls, balance)


@pytest.mark.parametrize(("field","value"),[("required","rejected"),("native_verdict","rejected"),
                                             ("producer_status","incomplete"),("receipt_sha256","different")])
def test_contradictory_executed_decision_fails(field,value):
    d,row = records()
    assert verdict(d,row)["status"]=="met"
    d[field]=value
    result=verdict(d,row)
    assert result["status"]=="not met" and result["required_violations_among_accepted"]==1


def test_missing_assessment_and_bad_balance_do_not_pass():
    d,row=records()
    missing=deepcopy(d)
    missing["native_verdict"]=None
    assert verdict(missing,row)["status"]=="inconclusive"
    assert verdict(d,row,lambda name:name!="candidate")["required_violations_among_accepted"]==1
    assert verdict(d,row,lambda name:name!="base")["status"]=="not met"


def test_attribution_keeps_all_ties_and_screened_skus():
    weekly={("A","S1"):(4,2),("B","S2"):(8,4),("C","S1"):(5,5),("D","S2"):(0,0)}
    unresolved,ties,unmet=weekly_attribution(weekly,{("B","S2"),("C","S1")})
    assert unresolved==2 and ties==[("A","S1"),("B","S2")]
    assert unmet=={"S1":0,"S2":4}


def test_recover_interrupted_timing_once_without_execution(tmp_path,monkeypatch):
    monkeypatch.setattr(runner,"OUT",tmp_path)
    monkeypatch.setattr(runner,"child",lambda *args:pytest.fail("unexpected solver call"))
    path=runner.plan_path(1000,"full")
    runner.save(path,dict(seed=1000,decision=dict(strategy="full")))
    original=path.read_bytes()
    runner.plan_checkpoint(1000,"full")
    timing=runner.seed_dir(1000)/"plan-time-full.json"
    assert runner.read(timing)["whole_process_s"] is None
    assert "interrupted" in runner.read(timing)["reason"]
    recovered=timing.read_bytes()
    runner.plan_checkpoint(1000,"full")
    assert timing.read_bytes()==recovered and path.read_bytes()==original
