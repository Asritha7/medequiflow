"""Publish CP 8.5 evidence from the approved statistics, plus one prescribed ledger trace."""
import csv
import gzip
import hashlib
import json
import math
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET

# Support the original repository-root script invocation as well as module execution.
if not __package__:
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.analyze_phase8 import verified
from scripts.phase8_attribution import frozen_integrity, supplemental_tables

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "artifacts/phase8"
PIN = "ec6718a513dd1526c132ce6681d60f019daa493974c38150472f67574edba66a"
NAMES = dict(none="No transfer", nearest="Nearest-first", largest="Largest-surplus-first",
             safe_greedy="Safety-constrained greedy", base_only="Base-only optimization",
             primary="Primary-only optimization", full="Full ContinuityProof")
UNITS = dict(affected_donor_pair_days="facility/SKU-days", blocked_line_units="tablets",
             cost_minor_units="minor cost units", dispatched_units="tablets", expiry="tablets",
             expiry_fraction="fraction of supply", incremental_shortfall="tablet-days",
             incremental_unmet="tablets", line_count="allocation lines", normalized_service="fraction",
             proposed_units="tablets", recipient_unmet="tablets", reserve_unit_days="tablet-days",
             stockout_days="facility/SKU-days", trips="directed trips", unmet="tablets", worst_service="fraction")
CMP = "comparisons_full_minus_comparator"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def checked(path, digest):
    data = path.read_bytes()
    if sha(data) != digest:
        raise ValueError(f"Digest mismatch for {path}")
    return data


def table(path, records):
    rows = list(records)
    fields = list(dict.fromkeys(k for r in rows for k in r))
    with path.open("w", newline="", encoding="utf8") as f:
        w = csv.DictWriter(f, fields, lineterminator="\n", restval="NA")
        w.writeheader()
        for r in rows:
            w.writerow({k:"NA" if v is None else v for k,v in r.items()})
    with path.open(newline="",encoding="utf8") as f:
        for actual, source in zip(csv.DictReader(f), rows, strict=True):
            assert all(actual[k] == ("NA" if source.get(k) is None else str(source[k])) for k in fields)


def tables(s, out):
    contrasts, seeds = [], []
    for comp, groups in s[CMP].items():
        for group, metrics in groups.items():
            assert metrics.keys() == UNITS.keys()
            for key, r in metrics.items():
                base = dict(comparator=comp, scope=group, metric=key, unit=UNITS[key])
                assert r["wins"]+r["losses"]+r["ties"]+r["unknown"] == r["scheduled"]
                assert math.isclose(r["candidate_mean"]-r["comparator_mean"], r["absolute_delta"]["value"], abs_tol=1e-12)
                row = dict(base, **{k:v for k,v in r.items() if k not in ("absolute_delta","relative_improvement_pct","seed_deltas")})
                for field in ("absolute_delta","relative_improvement_pct"):
                    estimate = r[field]
                    limits = estimate["ci95"] or (None,None)
                    row.update({field:estimate["value"],field+"_lo":limits[0],field+"_hi":limits[1],
                                field+"_undefined_draws":estimate["undefined_draws"]})
                contrasts.append(row)
                for seed,delta in zip(s["reproduction"]["seeds"],r["seed_deltas"],strict=True):
                    seeds.append(dict(base,seed=seed,full_minus_comparator=delta))
    table(out/"contrasts.csv",contrasts)
    table(out/"seed_differences.csv",seeds)
    for key,file,index in [("sku_sums","sku_totals","sku"),("movement_units","batch_movements","sku_batch"),
                           ("by_case","scenario_disposition","scenario"),("outcomes","benefit_rates","outcome")]:
        rows = []
        for a,p in s["profiles"].items():
            for name,r in p[key].items():
                row = dict(strategy=a, **{index:name}, **r)
                if key=="by_case":
                    for k in ("blocked","policy_fallback","donor_harm","benefit_with_harm","benefit_without_harm"):
                        row[k] = r.get(k,0)
                    for k in ("dispatches","risk","fallback","no_benefit_tie","unknown","worsening"):
                        row[k] = r.get(k,0)
                    row["fallback_pct"] = 100*row["policy_fallback"]/r["scheduled"]
                if key=="movement_units":
                    row.update({k:r.get(k,0) for k in ("proposed","executed","blocked")})
                if key=="outcomes":
                    row.update(scheduled=p["scheduled_cases"],dispatches=p["counts"].get("dispatches",0))
                rows.append(row)
        table(out/(file+".csv"),rows)
    table(out/"resources.csv",(dict(strategy=a,metric=m,unit="MiB" if m=="peak_rss_mib" else "seconds",**v)
                              for a,r in s["held_out_resources"].items() for m,v in r.items()))
    table(out/"forecast_daily.csv",(dict(method_sku_horizon=k,**r) for k,r in s["synthetic_daily_forecasts"]["sku_horizon"].items()))
    count_fields = sorted(set().union(*(p["counts"] for p in s["profiles"].values()),
                                     {"worsening","unknown","incomplete","abstained"}))
    table(out/"decisions.csv",(dict(strategy=a,decisions=p["decisions"],rejected=p["required"].get("rejected",0),
                                    rejection_rate=p["required_rejection_rate"],fallback_rate=p["fallback_rate"],
                                    **{k:p["counts"].get(k,0) for k in count_fields}) for a,p in s["profiles"].items()))
    table(out/"targets.csv",[
        *(dict(metric=m,unit="percent reduction", threshold=r["threshold_pct"],rule=">=",estimate=r["value"],
               lo95=r["ci95"][0],hi95=r["ci95"][1],status=r["status"], paired=s[CMP]["none"]["overall"][m]["paired"],
               comparator_sum=s[CMP]["none"]["overall"][m]["comparator_sum"]) for m,r in s["targets"].items()),
        *(dict(metric=k+"_median_planning",unit="seconds",threshold=3,rule="<",estimate=v["median"],status=v["status"],
               attempts=len(v["samples"])) for k,v in s["local_demo_seconds"].items()),
        dict(metric="accepted_invalid_or_required_violation",unit="violations",threshold=0,rule="=",
             estimate=s["integrity_target"]["accepted_invalid"]+s["integrity_target"]["required_violations_among_accepted"]+s["integrity_target"]["failed_baseline_balances"],
             status=s["integrity_target"]["status"])])
    table(out/"demo_attempts.csv",(dict(fixture=k,attempt=i,**r) for k,rows in s["execution_coverage"]["observations"].items()
                                   for i,r in enumerate(rows,1)))
    return len(contrasts)


def trace(s,out):
    rep = s["reproduction"]
    manifest = json.loads(checked(BASE/"run.json",rep["execution_sha256"]))
    seed,case = min(rep["seeds"]),rep["cases"][0]
    folder = f"execution/seeds/{seed}/"
    def record(name):
        return json.loads(checked(BASE/name,manifest["files"][name]))["record"]
    decision = record(folder+"decision-full.json")["decision"]
    row = record(folder+"full/"+case+".json")
    assert row["policy_arm"]=="candidate" and decision["receipt_sha256"]==row["receipt_sha256"]
    line = min(decision["allocations"],key=lambda a:(a["source"],a["destination"],a["sku"],a["batch"]))
    day_rows = []
    for kind in ("baseline","candidate"):
        digest = row["evidence"][kind]["object_sha256"]
        name = f"execution/objects/{digest[:2]}/{digest}.gz"
        raw = gzip.decompress(checked(BASE/name,manifest["files"][name]))
        assert sha(raw)==digest
        arm = json.loads(raw)
        for site,sku,day,demand,served,unmet,usable,shortfall in arm["ledger"]["pairs"]:
            if site in (line["source"],line["destination"]) and sku==line["sku"]:
                day_rows.append(dict(arm=kind,facility=site,sku=sku,day=day,demand=demand,served=served,
                                     unmet=unmet,usable_close=usable,reserve_shortfall=shortfall,ledger_sha256=digest))
    assert len(day_rows)==28
    table(out/"trace.csv",day_rows)
    def total(arm,site,key):
        return sum(r[key] for r in day_rows if r["arm"]==arm and r["facility"]==site)
    src,dst = line["source"],line["destination"]
    return (f"The predeclared example uses seed {seed}, {case.replace('_',' ')}, and the first sorted dispatch "
            f"pair under full optimization. {src} sent {line['units']} tablets of {line['sku']} "
            f"(batch {line['batch']}) to {dst}. Across the week, recipient unmet demand moved from "
            f"{total('baseline',dst,'unmet')} to {total('candidate',dst,'unmet')} tablets. Donor unmet demand "
            f"moved from {total('baseline',src,'unmet')} to {total('candidate',src,'unmet')} tablets, and donor "
            f"reserve shortfall from {total('baseline',src,'reserve_shortfall')} to "
            f"{total('candidate',src,'reserve_shortfall')} tablet-days. [Daily matched ledgers](trace.csv)")


def lookup(s,path):
    for k in path.split("/"):
        s = s[int(k)] if isinstance(s,list) else s[k]
    return s


def charts(s,out):
    """Aligned dot plots, with independently scaled columns and direct numeric labels."""
    def mean(a,m,case="overall"):
        comp = "none" if a=="full" else a
        field = "candidate_mean" if a=="full" else "comparator_mean"
        return f"{CMP}/{comp}/{case}/{m}/{field}"
    def profile(a,k):
        return f"profiles/{a}/counts/{k}"
    def resource(a,m,k):
        return f"held_out_resources/{a}/{m}/{k}"
    def figure(name,title,caption,labels,panels):
        width,height = max(760,270+len(panels)*255),150+len(labels)*38
        root = ET.Element("svg",xmlns="http://www.w3.org/2000/svg",viewBox=f"0 0 {width} {height}",
                          width=str(width),height=str(height),role="img",attrib={"aria-labelledby":"title desc"})
        def add(tag,**attrs):
            return ET.SubElement(root,tag,{k:str(v) for k,v in attrs.items()})
        def txt(x,y,value,size=15,**attrs):
            add("text",x=x,y=y,fill="#20364b",**{"font-size":size,**attrs}).text=value
        add("title",id="title").text=title
        add("desc",id="desc").text=caption+" Each row has direct numeric labels. Exact values are in the accompanying CSV tables."
        add("style").text="text{font-family:Arial,Helvetica,sans-serif;font-variant-numeric:tabular-nums}"
        add("rect",width=width,height=height,fill="white")
        txt(20,34,title,24,**{"font-weight":"bold"})
        txt(20,60,caption,14)
        for i,(key,label) in enumerate(labels.items()):
            y=131+i*38
            if i%2==0:
                add("rect",x=12,y=y-21,width=width-24,height=36,fill="#eff4f6")
            txt(20,y+1,label,15,**{"font-weight":"bold" if key=="full" else "normal"})
        for j,(heading,access,scale) in enumerate(panels):
            left=245+j*255
            txt(left,95,heading,14,**{"font-weight":"bold"})
            items=[]
            for key in labels:
                refs=access(key)
                if isinstance(refs,str):
                    refs=[refs]
                vals=[]
                for path in refs:
                    try:
                        val=lookup(s,path)
                    except KeyError:
                        # Sparse disposition counters omit observed zero counts.
                        if "/counts/" not in path and "/by_case/" not in path:
                            raise
                        val=0
                    vals.append(val*scale)
                items.append((refs,vals))
            flat=[v for _,vals in items for v in vals]
            lo,hi=min(0,min(flat)),max(0,max(flat))
            def pos(v):
                return left+90*(v-lo)/(hi-lo or 1)
            for i,(paths,vals) in enumerate(items):
                y=126+i*38
                color="#006967" if list(labels)[i]=="full" else "#335678"
                add("line",x1=pos(lo),x2=pos(hi),y1=y,y2=y,stroke="#c8d2d9")
                add("line",x1=pos(0),x2=pos(0),y1=y-4,y2=y+4,stroke="#758596")
                if len(vals)==3:
                    add("line",x1=pos(vals[1]),x2=pos(vals[2]),y1=y,y2=y,stroke=color,**{"stroke-width":3})
                add("circle",cx=pos(vals[0]),cy=y,r=4.5,fill=color)
                value=" / ".join(f"{v:.2f}".rstrip("0").rstrip(".") if v else "0" for v in vals)
                txt(left+99,y+5,value,13,**{"data-paths":"|".join(paths),"data-scale":scale})
        path=out/(name+".svg")
        ET.ElementTree(root).write(path,encoding="utf-8",xml_declaration=True)
        # Re-read visible numeric labels against their frozen source paths.
        count=0
        for el in ET.parse(path).iter():
            if "data-paths" in el.attrib:
                for path,label in zip(el.attrib["data-paths"].split("|"),el.text.split(" / "),strict=True):
                    parent,key=path.rsplit("/",1)
                    obj=lookup(s,parent)
                    val=obj[int(key)] if isinstance(obj,list) else obj.get(key,0)
                    assert abs(float(label)-float(el.attrib["data-scale"])*val)<=0.00500001
                    count+=1
        return count
    count=figure("network","Network unmet demand","Mean tablets unserved per synthetic network-week · 800 cases per strategy",NAMES,
                 [("Unmet tablets",lambda a:mean(a,"unmet"),1)])
    def interval(a):
        path=f"{CMP}/{a}/overall/stockout_days/relative_improvement_pct/"
        return [path+"value",path+"ci95/0",path+"ci95/1"]
    count+=figure("stockouts","Stockout days under full optimization","Full versus each comparator · reduction % / paired 95% limits",
                  {a:n for a,n in NAMES.items() if a!="full"},[("Reduction % / low / high",interval,1)])
    count+=figure("donors","Recipient benefit and donor exposure","800 scheduled cases per strategy · induced unmet is the mean increase at dispatching donor/SKUs",NAMES,
                  [("Donor unmet · tablets",lambda a:mean(a,"incremental_unmet"),1),
                   ("Benefit without harm · cases",lambda a:profile(a,"benefit_without_harm"),1),
                   ("Benefit with harm · cases",lambda a:profile(a,"benefit_with_harm"),1)])
    count+=figure("operations","Waste, service equity and dispatch","Means per synthetic network-week · service is the least-served positive-demand facility/SKU",NAMES,
                  [(label,lambda a,m=m:mean(a,m),scale) for label,m,scale in [
                      ("Expiry · tablets","expiry",1),("Worst service · %","worst_service",100),
                      ("Trip cost · minor units","cost_minor_units",1),("Dispatch · tablets","dispatched_units",1),
                      ("Allocation lines","line_count",1)]])
    cases={c:c.replace("_"," ").capitalize() for c in s["reproduction"]["cases"]}
    count+=figure("scenarios","ContinuityProof across registered scenarios","100 cases per scenario · blocks and fallbacks overlap · each case contributes one percentage point",
                  cases,[("Unmet · tablets/case",lambda c:mean("full","unmet",c),1),
                         ("Blocked cases / 100",lambda c:f"profiles/full/by_case/{c}/blocked",1),
                         ("Fallbacks / 100 (%)",lambda c:f"profiles/full/by_case/{c}/policy_fallback",1)])
    count+=figure("resources","Local planning time and memory","Apple M4 · 100 held-out planning processes per strategy · p95 describes runs on this host",NAMES,
                  [(label,lambda a,m=m,k=k:resource(a,m,k),scale) for label,m,k,scale in [
                      ("Median planning · ms","planning_seconds","median",1000),("p95 planning · ms","planning_seconds","p95",1000),
                      ("Median peak RSS · MiB","peak_rss_mib","median",1),("Max peak RSS · MiB","peak_rss_mib","maximum",1)]])
    return count


def report(s,example):
    t=s["targets"]
    overall=s[CMP]["none"]["overall"]
    counts=s["profiles"]["full"]["counts"]
    integrity=s["integrity_target"]
    descriptions=dict(none="Empty dispatch, independently replayed.",nearest="Ranks eligible lots by earliest base arrival.",
                      largest="Ranks donors by worst-case closing surplus above reserve.",
                      safe_greedy="Visits routes in nearest-first order, bounds joint donor commitments and retains improving increments.",
                      base_only="Uses the full objective sequence on base demand alone, then faces the common base/stress gate.",
                      primary="Minimizes normalized unmet under base and stress with a shared allocation.",
                      full="Adds service equity, expiry, cost, volume, line count and canonical tie-breaking to the shared primary objective.")
    strategy_rows=[]
    for a,label in NAMES.items():
        comp="none" if a=="full" else a
        field="candidate_mean" if a=="full" else "comparator_mean"
        v=s[CMP][comp]["overall"]
        strategy_rows.append(f"| {label} | {descriptions[a]} | {v['unmet'][field]:.2f} | {v['incremental_unmet'][field]:.2f} |")
    targets=[]
    for k,label in (("unmet","Network unmet tablets"),("stockout_days","Facility/SKU stockout days"),("expiry","Expired tablets")):
        v=t[k]
        targets.append(f"| {label} | {overall[k]['comparator_mean']:.2f} → {overall[k]['candidate_mean']:.2f} | "
                       f"{(v['value'] or 0):.2f}% ({(v['ci95'][0] or 0):.2f}–{v['ci95'][1]:.2f}%) | ≥{v['threshold_pct']}% · {v['status']} |")
    return f"""# Medicine redistribution in held-out synthetic networks

Full ContinuityProof reduced network shortages relative to empty dispatch. Recipient gains coexisted with donor shortages or reserve deficiencies, and every strategy had the same mean expiry waste.

| Primary endpoint | Mean per case, no transfer → full | Reduction (paired 95% interval) | Target |
|---|---:|---:|---|
{chr(10).join(targets)}

Both shortage reductions cleared their thresholds at the lower confidence bound. The expiry target was missed. Each interval describes variability across networks generated under the frozen design.

## What was compared

Each of 100 independent synthetic networks (seeds 9000–9099) contained 12 facilities and 20 exact SKUs. Each strategy saw identical opening stock, routes, eligibility rules, reserve policy and origin-known forecasts. All seven day-zero decisions per seed were sealed before any realized demand or disruption was opened. An independent evaluator replayed each fixed allocation and matched empty dispatch across December 1–7, 2026.

| Strategy | Frozen planning rule | Network unmet tablets/case | Induced donor unmet tablets/case |
|---|---|---:|---:|
{chr(10).join(strategy_rows)}

Eight registered scenarios each carried 1/8 weight within each seed. Each seed carried 1/100 weight. All 5,600 scheduled primary records contributed policy outcomes. The 1,400 combined-disruption and stale-data diagnostics carried zero weight. Eight rejected heuristic proposals accounted for 64 fallback cases. Another 592 cases had blocked shipments. All 656 used matched no-transfer outcomes. Candidate metrics remain unavailable on those rows.

Absolute differences are full minus comparator. Relative reductions divide the aggregate difference by the comparator total, with improvement oriented upward for service fractions. All comparisons use the same 10,000 paired whole-seed draws (PCG64 seed 801) with percentile limits. Individual zero-baseline cases remain paired. Undefined ratios and unavailable fields appear as NA. Secondary contrasts are descriptive. The intervals for strategy differences do not measure the precision of either arm in isolation.

## Where strategies differ

![Mean network unmet demand by strategy](network.svg)

Full and safety-constrained greedy tied on network unmet in every case. Full had lower mean network unmet than nearest-first, largest-surplus-first and base-only optimization. Primary-only achieved lower mean network unmet than full, while inducing more donor unmet demand and reserve shortfall. Additional objectives traded off realized network shortage against donor exposure and dispatch volume. Planning solver status describes the encoded planning objectives.

![Full versus each alternative, stockout-day reduction with paired intervals](stockouts.svg)

![Donor unmet and recipient benefit with and without donor harm](donors.svg)

Of 800 full-policy cases, **{counts['benefit_without_harm']}** reduced screened recipients' unmet demand without donor harm, **{counts['benefit_with_harm']}** reduced it with donor harm, and **{counts['policy_fallback']}** fell back to empty dispatch. Donor harm means any positive daily increase in unmet tablets or reserve shortfall at a dispatching facility/SKU relative to its matched baseline. Reserve shortfall can increase even when demand is fully served.

![Expiry, worst-pair service, route cost, volume and positive allocation lines](operations.svg)

Normalized service averages positive-demand SKU service fractions equally. Worst service is the minimum weekly served/demand fraction among positive-demand facility/SKU pairs. Higher service is favorable. Cost sums minor units once per directed trip. Volume and line counts describe the dispatch needed to achieve the reported service. Demand, expiry and dispatch volumes use synthetic tablets.

![Full-policy unmet demand, blocked cases and fallback percentages by scenario](scenarios.svg)

{example}

## Runtime and integrity

![Observed held-out local planning latency and memory](resources.svg)

On the Apple M4 host, five fresh-process demo attempts per fixture gave median planning times of {1000*s['local_demo_seconds']['signature']['median']:.2f} ms (signature) and {1000*s['local_demo_seconds']['development']['median']:.2f} ms (development). Both met the separate three-second rule. All 300 solver observations reported OPTIMAL across the three optimization configurations. The integrity target was **{integrity['status']}**. The controls yielded {integrity['accepted_invalid']}/{integrity['invalid_submitted']} invalid acceptances and {integrity['valid_wrongly_rejected']} false rejections. Among {integrity['accepted_decisions']} distinct executed decisions, {integrity['required_violations_among_accepted']} contradicted required assessments or candidate conservation. Baseline balance failures numbered {integrity['failed_baseline_balances']}, and {integrity['incomplete_records']} records lacked required evidence. Realized donor harms remain in the policy results.

The [unresolved-pair counts](unresolved_pairs.csv) and [worst-service ties](worst_service_ties.csv) compare matched baseline and policy arms by seed and case. Service uses exact weekly served/demand counts for positive-demand facility/SKUs. [Recipient benefit by exact SKU](recipient_benefit_by_sku.csv) reports baseline minus policy unmet tablets among origin-screened recipients, including ties, adverse changes and empty-dispatch fallbacks.

## Evidence scope and reproduction

The owner acknowledges that metric definitions and independent replay code were frozen before execution. The statistical aggregation implementation was bound afterward at CP 8.4. Its recorded digest authenticates the later implementation. The CP 8.6 supplement reads the original ledgers and preserves the approved comparisons.

The [signature demonstration and preliminary development benchmark](../../../docs/OPTIMIZATION_BENCHMARK.md) use authored signature loads and a development forecast fixture respectively. The [historical evaluation](../../../docs/FORECAST_EVALUATION.md) assesses monthly recorded consumption with missing and potentially censored observations. Its owner-supplied aggregates cover eligible facility/product months. The separate [daily synthetic forecast scores](forecast_daily.csv) compare sealed rolling means and persistence against original synthetic demand. Only the held-out intervention track assesses the realized consequences of redistribution across the registered scenarios.

The generator shares structural features across seeds. Scenario weights express study design. Local runtime depends on hardware, and modeled seven-day outcomes do not establish clinical effectiveness or deployment readiness. Human review remains pending and simulated. These results confer no real dispatch authority.

From the repository root, run `backend/.venv/bin/python backend/scripts/report_phase8.py` against the frozen local artifacts. The [manifest](manifest.json) binds input, generator and output hashes. [Paired contrasts](contrasts.csv) contain every endpoint and scenario, comparator sums, both arm means, signed differences, relative changes, paired intervals, undefined-draw counts and wins/ties/losses/unknowns. Movement reductions describe utilization. See also [seed differences](seed_differences.csv), [SKU totals](sku_totals.csv), [batch movements](batch_movements.csv), [decision dispositions](decisions.csv), [scenario dispositions](scenario_disposition.csv), [recipient-benefit rates](benefit_rates.csv), [resource distributions](resources.csv), [demo observations](demo_attempts.csv) and [acceptance targets](targets.csv). The [statistical artifact](../analysis/statistics.json) retains individual donor events, forecast coverage and integrity-control outcomes.
"""


def main():
    s=json.loads(checked(BASE/"analysis/statistics.json",PIN))
    checked(BASE/"freeze.json",s["reproduction"]["freeze_sha256"])
    with TemporaryDirectory(dir=BASE) as temp:
        out=Path(temp)/"evidence"
        out.mkdir()
        _, decisions, rows = verified(BASE/"run.json")
        s["integrity_target"] = frozen_integrity(decisions, rows)
        (out/"integrity.json").write_text(json.dumps(s["integrity_target"],sort_keys=True,indent=2)+"\n")
        supplemental_tables(decisions, rows, s, table, out)
        comparisons=tables(s,out)
        labels=charts(s,out)
        (out/"REPORT.md").write_text(report(s,trace(s,out)),encoding="utf8")
        files={p.name:sha(p.read_bytes()) for p in sorted(out.iterdir())}
        manifest=dict(statistics_sha256=PIN, generator_sha256=sha(Path(__file__).read_bytes()),
                      reproduction=s["reproduction"], execution_environment=s["execution_environment"],
                      supplement_sha256=sha(Path(__file__).with_name("phase8_attribution.py").read_bytes()),
                      analysis_readback_sha256=sha(Path(__file__).with_name("analyze_phase8.py").read_bytes()),
                      comparison_rows=comparisons,verified_svg_values=labels,files=files)
        (out/"manifest.json").write_text(json.dumps(manifest,sort_keys=True,indent=2)+"\n")
        dest=BASE/"evidence-v2"
        if dest.exists():
            if {p.name:p.read_bytes() for p in dest.iterdir()}!={p.name:p.read_bytes() for p in out.iterdir()}:
                raise ValueError("Existing evidence differs from reproduced bundle")
        else:
            out.rename(dest)
        print(f"{comparisons} contrasts, {labels} verified chart values, {len(files)} hashed deliverables")


if __name__=="__main__":
    main()
