# MedEquiFlow

*Every medicine. Every community. Every tomorrow.*

A district medicine supply planner or pharmacist sees a shortage coming. Another facility has the same medicine on its shelf. **How much can arrive in time, and what will the donor have left on each day after dispatch?**

MedEquiFlow explores that decision on synthetic medicine networks. Its intended societal benefit is better continuity of essential medicines across communities, including facilities with the lowest service. **ContinuityProof** compares a proposed transfer with empty dispatch under the same demand, receipts and disruptions. Independent daily replay shows where a recipient gains, whether the transfer adds donor shortages or reserve shortfalls, and which needs remain unresolved.

[Walk through the product](#five-screen-walkthrough) · [Read the results](#held-out-results) · [Run from source](docs/JUDGE_RELEASE.md) · [Explore the architecture](docs/ARCHITECTURE.md)

![MedEquiFlow Command Centre in the approved light-theme desktop visual baseline](frontend/e2e/visual/darwin/command-centre-1440-light.png)

## Five-screen walkthrough

Start with **Signature**, an authored timing and donor-reserve example. Repeat with **Development**, which uses a seeded network and forecast demand.

| Screen | What to inspect |
| --- | --- |
| Command Centre | Select a profile and inspect the snapshot, exact SKU, dated donor lot and physical units. |
| Shortage Radar | Read the authored Signature demand. In Development, inspect F03/S01 forecast coverage and its base and stress projections. |
| Continuity Planner | Check the transferable quantity against donor reserves and route timing. Optimize and independently validate the returned plan. Inspect the batch split and arrivals. |
| Scenario Laboratory | Keep the allocation fixed and test a closed route or delayed receipt. Compare each affected donor and recipient with empty dispatch. |
| Impact & Evidence | Read the matched outcomes and simulated review status. Export Signature’s full-suite JSON. Development’s full-suite JSON exceeds the output limit, so request its verified text summary. |

Switching profiles clears the prior decision. For a reproducible walkthrough, record each profile, revision, snapshot, returned decision digest and evidence scope. [Screen contracts and walkthrough](docs/FRONTEND_SPEC.md)

## Held-out results

The frozen evaluation compared seven strategies over 100 synthetic networks, eight equally weighted cases per network and seven days. Intervals resample whole networks in matched pairs. The figures below compare the full policy with no transfer.

| Mean per case | No transfer | Full policy | Modeled reduction (paired 95% interval) |
| --- | ---: | ---: | --- |
| Network unmet demand, tablets | 98.80375 | 52.33 | **47.04%** (46.02–48.02%) |
| Facility/SKU days with unmet demand | 9.945 | 4.64125 | **53.33%** (51.49–55.09%) |
| Expired tablets | 120 | 120 | **0%** (0–0%). The 20% target was missed. |

Of **800 full-policy cases**, 500 benefited recipients without donor harm, 200 benefited recipients with donor harm, and 100 fell back to empty dispatch. Harm counts any transfer-induced daily increase in donor unmet demand or reserve shortfall. A donor can serve all demand and still fall below reserve.

Safety-constrained greedy tied the full policy on network unmet demand in every case. Primary-only optimization left fewer network tablets unmet (48.675 versus 52.33 per case), but induced more unmet demand at donors (10.5375 versus 7.4875). These estimates describe the frozen generator and scenario mix. [Evaluation protocol](docs/EVALUATION_SPEC.md) · [Approved results and evidence identities](docs/PROGRESS.md)

## Local release

For the judge workflow, use the [cross-platform source-build guide](docs/JUDGE_RELEASE.md). The following commands operate the separately retained ARM64 release.

Run from the repository root with ARM64-capable Docker, IPv4 loopback port 5173 free and the approved image already in the local store. The verified configuration uses **1 GiB RAM and one vCPU**. If the image is missing, see recovery below.

```sh
bash scripts/local-release.sh start
bash scripts/local-release.sh health
```

Open [the local application](http://127.0.0.1:5173/). Health checks Docker and the API liveness endpoint. Exercise the Planner and Evidence screens to check the decision workflow. To shut down:

```sh
bash scripts/local-release.sh stop
```

<details>
<summary>Recover the approved image, roll back, or assess a source rebuild</summary>

Exact recovery requires the owner-held, Git-ignored archive and a Docker engine with the containerd image store and platform-aware image support. The launcher verifies the archive checksum before import and the ARM64 runnable manifest afterward.

```sh
bash scripts/local-release.sh restore artifacts/phase9/cp98/platform.tar
bash scripts/local-release.sh start
bash scripts/local-release.sh health
```

To return a running managed container to the prior approved configuration on the same port, use `bash scripts/local-release.sh rollback`. To build independently from the locked sources, use `bash scripts/local-release.sh build`. This produces a separate local tag. Start checks the approved runnable digest on every path. One independently rebuilt candidate reproduced the tested behavior with a different digest and requires separate approval for promotion. Fresh-host recovery and a separate-media backup remain unverified. [Release identities, archive checksum and recovery procedure](docs/DEPLOYMENT_SPEC.md)

</details>

## Implementation and evidence

The React/TypeScript interface and FastAPI service ship in one Docker image. Development forecasts use observed consumption, with missing and stockout-censored days tracked separately. OR-Tools CP-SAT chooses batch transfers under shared base and stress scenarios. The independent verifier reconstructs daily inventory and donor effects. Disruption replay and evidence export use a digest-bound decision reference. [Architecture diagrams and source map](docs/ARCHITECTURE.md)

| Repository area | Entry point |
| --- | --- |
| Python engine, API and independent verifier | [Backend modules](backend/medequiflow/) · [API contract](docs/API_SPEC.md) |
| Browser interface and acceptance journeys | [Frontend](frontend/src/) · [Playwright checks](frontend/e2e/) |
| Data and offline evaluation | [Synthetic fixture](datasets/synthetic/development.json) · [Provenance](docs/DATA_PROVENANCE.md) · [Evaluation scripts](backend/scripts/) |
| Locked build and release | [Python lock](backend/uv.lock) · [npm lock](frontend/package-lock.json) · [Dockerfile](Dockerfile) · [Local launcher](scripts/local-release.sh) |

**Recorded local verification:** 423 backend tests, 74 frontend tests, six container browser tests and 30 macOS visual comparisons. Browser evidence covers macOS Chrome against the local ARM64 container. Public hosting, GitHub-hosted CI execution and native Linux Chrome verification remain unverified. The zero-cost CI gate (`ZERO_COST_CI_CONFIRMED`) stays disabled. [Verification record](docs/PROGRESS.md)

<details>
<summary>Reproduce the scientific report from retained evidence</summary>

With the locked backend environment and owner-held frozen artifacts available, run `backend/.venv/bin/python backend/scripts/report_phase8.py` from the repository root. It verifies the stored inputs and renders the report under `artifacts/phase8/evidence-v2/` without rerunning the held-out experiment. Compare its manifest SHA-256 with the CP 8.6 approval record. A repository checkout alone lacks these ignored artifacts. [Report generator](backend/scripts/report_phase8.py) · [Approved manifest and reproduction checks](docs/PROGRESS.md)

</details>

**Scope and development.** The demonstration uses synthetic inputs. Human review is simulated and pending. The system provides no clinical advice, substitutions, patient records, live hospital integration or real dispatch authority. Clinical effectiveness has not been established. Codex assisted development, with owner review at project checkpoints. The runtime requires no LLM calls. The published challenge requires public source history, a Codex Evidence Pack and a live URL or runnable release. Exact cutoff and form-specific fields remain open. [Product scope](docs/PRODUCT_SPEC.md) · [Competition requirements](docs/COMPETITION_REQUIREMENTS.md)
