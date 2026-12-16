# MedEquiFlow architecture

The working unit is a dated batch transfer between two facilities. The browser follows that transfer from a synthetic inventory snapshot through a planning decision, matched daily replay and a scoped evidence download. The held-out policy study runs offline.

## System context and components

```mermaid
flowchart LR
    Planner[District planner or pharmacist] --> UI[React and TypeScript browser UI]
    Release[Local release adapter] -->|compiled Vite assets| UI
    UI -->|same-origin API requests| Release
    Release --> API[FastAPI routes]
    API -->|bounded heavy request| Worker[Short-lived Python worker]
    Profiles[Server-resolved synthetic profiles] --> Worker
    Worker --> Engine[Forecast and CP-SAT planning]
    Worker --> Verifier[Independent replay and evidence]
```

The release adapter serves compiled assets and passes API requests to FastAPI under Uvicorn. The server resolves permitted profile revisions. Signature supplies authored loads. Development uses a published synthetic fixture. The browser supplies selectors and plan references. A local Python worker performs heavy operations under a deadline. [Release adapter](../backend/medequiflow/release.py) · [API](../backend/medequiflow/api.py) · [Service and worker operations](../backend/medequiflow/api_service.py)

## ContinuityProof decision lifecycle

```mermaid
flowchart TD
    Profile[Admit profile and freeze original request] --> Demand[Authored demand or observed-history forecast]
    Demand --> Plan[CP-SAT shared day-zero allocation]
    Demand --> Envelope[Donor envelope for selected conditions]
    Plan --> Receipt[Capture allocation and producer claims]
    Receipt --> Ref[Complete reproducible decision reference]
    Ref --> Check[Regenerate decision and match fingerprint]
    Check -->|match| Verify[Independently validate joint transfers]
    Check -->|mismatch| Conflict[Return conflict]
    Verify --> Verdict[Required verdict and dated findings]
```

In Development, the forecast averages observed historical units for the facility/SKU and provides a base projection and assumed stress demand. Insufficient observations yield insufficient evidence. The donor envelope answers how many eligible units could leave under the selected conditions. Joint transfers still require aggregate inventory and reserve checks. [Forecasting](FORECASTING_SPEC.md) · [Envelope implementation](../backend/medequiflow/envelope.py)

The solver enforces exact SKU and batch eligibility, stock, route and donor constraints. Its staged objectives consider shortage, worst service, expiry and dispatch costs before tie-breaking. Independent validation checks the original snapshot, receipts and commitments. Continuation requests carry profile, revision and decision digest. The stateless service regenerates the decision and compares fingerprints before returning evidence. An incomplete solve cannot supply a reusable reference. [Optimization](OPTIMIZATION_SPEC.md) · [Verification](VERIFICATION_SPEC.md) · [API continuation contract](API_SPEC.md)

## Scenario replay and evidence

```mermaid
flowchart TD
    Case[Original snapshot and registered case] --> Base[Empty dispatch]
    Case --> Fixed[Check fixed batch lines under case]
    Fixed -->|admissible| Candidate[Candidate dispatch]
    Fixed -->|blocked| Finding[Reason and affected line]
    Base --> B[Daily baseline ledger]
    Candidate --> C[Daily candidate ledger]
    B --> Diff[Compare available arms by day and exact SKU]
    C --> Diff
    Diff --> Packet[Scoped evidence and simulated review status]
    Finding --> Packet
    Packet --> Export[Verified text summary or bounded canonical JSON]
```

Required scenarios establish the decision verdict. Exploratory challenges test the same allocation under disruption. Daily replay accounts for expiry, arrivals, first-expiring-first-out consumption, in-transit units and closing balances. Matched arms expose recipient benefit, incremental donor unmet demand and incremental reserve shortfall. A blocked line or missing arm yields a finding and unavailable comparisons. The export identifies the decision and selected scope. [Independent replay implementation](../backend/medequiflow/verification.py) · [Screen and export contracts](FRONTEND_SPEC.md)

The offline experiment seals decisions before exposing realized scenarios. Paired replay feeds stored ledgers, seed-level statistics and a manifest-bound report. Those aggregate results are distinct from the active profile’s evidence packet. Metric definitions and replay code were frozen before execution. The statistical aggregation implementation received its recorded binding later. [Evaluation protocol](EVALUATION_SPEC.md) · [Approved evidence record](PROGRESS.md)

## Local deployment and recovery

```mermaid
flowchart TD
    Archive[Owner-held platform archive] --> Restore[Verify checksum and import]
    Restore --> Identity[Check approved ARM64 runnable manifest]
    Store[Original image in local Docker store] --> Identity
    Rebuild[Locked source rebuild] --> Identity
    Identity -->|approved digest| Container[Local container with bounded resources]
    Identity -->|different digest| Review[Separate replacement review]
    Browser[Browser on IPv4 loopback port 5173] -->|container port 8000| Container
    Container --> Server[One non-root Uvicorn process]
    Server -->|admit one heavy operation| Child[Deadline-bound child process]
```

The launcher starts with pulling disabled. Docker enforces one vCPU, 1 GiB RAM, zero swap, a read-only root, bounded temporary storage and bounded logs. The server limits heavy-work concurrency and cleans up child processes after interruption. Rollback replaces the managed container on the same loopback port and checks health. CP 9.6 promoted the previously verified runtime bytes, so rollback changes the release configuration label. Archive recovery preserves the approved runnable identity. Source rebuilds can acquire a different digest. [Docker build](../Dockerfile) · [Launcher](../scripts/local-release.sh) · [Resource trials and recovery](DEPLOYMENT_SPEC.md)
