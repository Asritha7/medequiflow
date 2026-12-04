"""Immutable inputs for the offline synthetic comparison. This module never runs strategies."""
from dataclasses import asdict, dataclass
import hashlib
import json
import os
import platform
from importlib.metadata import version
from pathlib import Path
from tempfile import TemporaryDirectory

from .models import Dataset, KINDS
from .forecasting import ForecastPolicy
from .optimization import ScreeningLimits
from .synthetic import generate
from .validation import digest, require, validate

STRATEGIES = ("none", "nearest", "largest", "safe_greedy", "primary", "full", "base_only")
SEEDS = range(9000, 9100)
ROOT = Path(__file__).resolve().parents[2]


def encode(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


@dataclass(frozen=True)
class Fixture:
    seed: int
    split: str
    dataset_sha256: str
    snapshot_sha256: str
    origin_sha256: str
    realization_sha256: str
    scenario_sha256: dict[str, str]

    def read(self, directory, part):
        require(part in ("origin", "realization"), "unknown fixture part")
        path = directory / str(self.seed) / (part + ".json")
        require(path.stat().st_size <= 64 * 1024**2, "fixture byte limit")
        raw = path.read_bytes()
        require(sha(raw) == getattr(self, part + "_sha256"), "fixture integrity mismatch")
        return raw


def partition(data):
    """Only the admission layer handles both partitions; retain the original split and seed."""
    validate(data)
    s = data.snapshot
    origin = s.model_copy(update={"demand": []})
    planning = Dataset(snapshot=origin, snapshot_hash=digest(origin), scenarios=[]).model_dump_json().encode()
    overlays = {row.id: row.model_dump(mode="json") for row in data.scenarios}
    require(tuple(row.id for row in data.scenarios) == KINDS, "unexpected scenario order")
    realized = encode(dict(demand=[row.model_dump(mode="json") for row in s.demand],
                           scenarios=[overlays[k] for k in KINDS]))
    fixture = Fixture(s.seed, s.split, sha(data.model_dump_json().encode()), data.snapshot_hash,
                      sha(planning), sha(realized), {k: sha(encode(overlays[k])) for k in KINDS})
    return fixture, planning, realized


def write_fixture(data, directory):
    fixture, origin, realized = partition(data)
    folder = directory / str(fixture.seed)
    folder.mkdir()
    (folder / "origin.json").write_bytes(origin)
    (folder / "realization.json").write_bytes(realized)
    return fixture


def freeze(out, protocol):
    require(protocol.resolve() == ROOT / "docs/EVALUATION_SPEC.md", "unregistered protocol")
    require(not out.exists(), "freeze destination already exists")
    out.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=out.parent) as tmp:
        stage = Path(tmp) / "sealed"
        stage.mkdir()
        sources = [*sorted((ROOT / "backend/medequiflow").glob("*.py")),
                   ROOT / "backend/scripts/benchmark_optimization.py", ROOT / "backend/scripts/evaluate_phase8.py",
                   ROOT / "backend/uv.lock", protocol.resolve()]
        config = dict(version="phase8-freeze-v1", generator="cp2.4-v1", policy="synthetic-v1",
                      origin="2026-12-01", days=7, facilities=12, skus=20, split="held_out",
                      seeds=list(SEEDS), scenarios=list(KINDS), case_weight="1/8", seed_weight="1/100",
                      strategies=list(STRATEGIES), primary_rows=5600, planning_cases=["base", "stress"],
                      stress_multiplier="1.30", minimum_observations=14, solver_seed=25, workers=1,
                      planning_seconds=5, verification_seconds=5, limits=ScreeningLimits().model_dump(mode="json"),
                      forecast_policy=ForecastPolicy().model_dump(mode="json"),
                      diagnostics={"combined": ["demand_surge", "delayed_replenishment"],
                                   "stale": "first sorted opening site/batch at origin minus max_age_days minus one"},
                      versions={name: version(name) for name in ("numpy", "ortools", "pydantic")},
                      python=platform.python_version(), schema="phase8-decision/seed/scenario-v1",
                      fallback="independently_replayed_empty_dispatch", simulated_review="pending",
                      hashes="SHA-256 over exact UTF-8 file bytes; scenario objects use sorted compact JSON",
                      sources={str(p.relative_to(ROOT)): sha(p.read_bytes()) for p in sources})
        entries = []
        for seed in SEEDS:
            fixture = write_fixture(generate(seed, split="held_out"), stage)
            for part in ("origin", "realization"):
                fixture.read(stage, part)
            entries.append(asdict(fixture))
        raw = encode(dict(configuration=config, fixtures=entries))
        (stage / "freeze.json").write_bytes(raw)
        os.rename(stage, out)
    return sha(raw)


def load_freeze(directory, expected_sha256):
    """Authenticate the entire manifest against a separately retained digest before using paths."""
    raw = (directory / "freeze.json").read_bytes()
    require(sha(raw) == expected_sha256, "freeze manifest integrity mismatch")
    manifest = json.loads(raw)
    config = manifest["configuration"]
    require(config["version"] == "phase8-freeze-v1" and config["seeds"] == list(SEEDS)
            and config["scenarios"] == list(KINDS) and config["strategies"] == list(STRATEGIES),
            "unregistered evaluation configuration")
    entries = tuple(Fixture(**row) for row in manifest["fixtures"])
    require([f.seed for f in entries] == list(SEEDS) and all(f.split == "held_out" for f in entries),
            "frozen seed coverage mismatch")
    require(all(set(f.scenario_sha256) == set(KINDS) for f in entries), "frozen scenario coverage mismatch")
    return entries
