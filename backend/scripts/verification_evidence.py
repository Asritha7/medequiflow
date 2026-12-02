"""Generate and independently replay the two local synthetic CP 5.5 reports."""
import argparse
import json
from pathlib import Path
from tempfile import NamedTemporaryFile

from medequiflow import verification as v
from medequiflow.synthetic import OUTPUT, apply_signature_opening
from medequiflow.validation import load_dataset
from medequiflow.planning_fixtures import (BASE, D, DATES, compute, demo, original, request,
                                           challenge_manifest, representative_challenges)


def computed_plan(fixture):
    data = load_dataset(OUTPUT)
    if fixture == "signature":
        apply_signature_opening(data)
    return compute(data, fixture)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("fixture", choices=("signature", "development"))
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    frozen, plan = computed_plan(args.fixture)
    raw_plan = plan.model_dump_json().encode()
    retained_lines = json.dumps([a.model_dump(mode="json") for a in plan.allocations]).encode()
    suite = challenge_manifest(representative_challenges(args.fixture))
    report = v.build_evidence(frozen, raw_plan, suite)
    v.verify_evidence(report.json_bytes, frozen, raw_plan, retained_lines, suite)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=args.output.parent, delete=False) as tmp:
        temporary = Path(tmp.name)
        try:
            tmp.write(report.json_bytes)
            tmp.flush()
            temporary.replace(args.output)
        finally:
            temporary.unlink(missing_ok=True)
    print(report.summary)
    print(f"SHA-256 {report.content_digest}")


if __name__ == "__main__":
    main()
