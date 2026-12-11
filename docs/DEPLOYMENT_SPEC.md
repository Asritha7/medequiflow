# Phase 9 deployment and release specification

**Current status.** The owner approved CP 9.1 and the subsequent local release through CP 9.7. CP 9.8 awaits final owner approval. The sections below retain the December 4 design against Phase 8 PR #7 (`b74e7ea`) and dated checkpoint evidence. Public deployment and hosted CI remain pending.

## Release unit and request path

Ship one stateless Linux container on one port. The browser fetches the Vite production build and relative API requests from one origin. For a public host, its existing TLS ingress terminates HTTPS and forwards HTTP/1.1 to one Uvicorn process. Use a small outer ASGI dispatcher with the existing Starlette static-file capability. Delegate the entire API namespace (including unknown paths) and the existing OpenAPI contract to the existing FastAPI app with the original scope, receive and send. Serve only the compiled distribution from the static branch. Root serves index.html, hash links resolve in the browser, missing files return 404. Account for static connections at ingress with bounded concurrency and timeouts. Avoid a runtime Node server, separate proxy container, database, shared volume, queue or external service.

Run the release entry point from the equivalent of `backend/`. Invoke the installed Uvicorn executable directly with the proposed dispatcher as the ASGI target, `--host 0.0.0.0`, the assigned unprivileged port, `--workers 1 --loop asyncio --http medequiflow.api:DeliveryProtocol`. Disable reload and extra replicas. This working directory and interpreter also resolve the child invocation `python -m medequiflow.api_service`. Use a single active release, draining the old instance before replacement if simultaneous instances would exceed capacity or multiply admission. A brief maintenance interval is acceptable for the demo.

Preserve these semantics through every hop. [API contract](API_SPEC.md) · [Frontend contract](FRONTEND_SPEC.md)

- One API process admits eight requests total and one heavy POST, including serialization and response delivery. Excess receives immediate 503 with Retry-After. A missing delivery adapter fails heavy admission with typed 503. One transient, killable Python child performs the heavy work, with one CP-SAT search worker, seed 25 and the existing five-second solver budget.
- Keep the 1 KiB query, empty GET body, 4 KiB streamed POST, five-second body-read, 20-second heavy processing and separate five-second response-write limits. Keep the 4 MiB response and domain caps. Retain admission while cancelled synchronous reads finish. On heavy timeout, disconnect or cancellation, cancel pipe readers, kill a surviving child, drain and reap it. Verify the next request acquires its slot.
- The h11 adapter waits for the server transport write buffer to drain or aborts the transport and awaits connection loss. Its delivery boundary ends at the kernel handoff. Preserve status, content length/type, exact download bytes and Retry-After. Disable API cache, transformations, upstream retries and buffering where configurable. Probe the actual ingress for cancellation and slow-client behavior. Document any downstream buffering and reject a path that loses required cleanup or bounds.
- Budget ingress request time beyond processing plus delivery with transit margin. Keep the browser's 10 s read and 35 s POST deadlines. A lost/truncated response is discarded. Readiness must establish a warm service before the demonstration begins.

## Reproducible image and lifecycle

Use an allowlisted build context from the reviewed revision. Pin builder and runtime base images by platform and digest, including an exact compatible Python 3.12 slim Linux image, Node 22.20.0, npm 11.13.0 and uv 0.13.10. Start compatibility checks with recorded Python 3.12.16. Record actual image digests, architecture, dependency-lock and fixture hashes, source revision, build command and resulting image digest. Distinct CPU architectures require separate validated builds.

1. Node build stage installs in `frontend/` using `npm ci --engine-strict --strict-peer-deps --no-audit --no-fund`, then `npm run build`. Copy only the resulting dist, including appearance.js and lazy-loaded chunks. Check the public file inventory and absence of source maps or embedded configuration secrets.
2. Python build stage installs from `backend/pyproject.toml` and `backend/uv.lock` with `uv sync --locked --no-dev`. Keep the same interpreter ABI, libc, absolute venv path and platform in the runtime. Verify locked native wheels and shared libraries by importing and actually exercising OR-Tools, NumPy and the pinned Uvicorn adapter. Fail builds on unavailable compatible pins. Lock updates require review.
3. Final stage contains the interpreter, necessary system libraries, runtime environment, serving/domain modules, static assets and the one approved `datasets/synthetic/development.json` at the relative location resolved by synthetic.py. Both profiles use that file, with the signature opening derived by the existing recipe. Check SHA-256 against the approved fixture binding. Exclude test/dev tools, compilers, package caches, Git metadata, offline experiment tooling and research artifacts from the final image. Inspect layers as well as the served file tree. Mount only dist for HTTP file serving.
4. Use a fixed non-root UID/GID, read-only application and root filesystem, bounded temporary storage if required, dropped capabilities, no privilege escalation and host CPU, memory and PID limits. Run Uvicorn as PID 1 via exec. Use a standard-library HTTP health probe with a short timeout on `/api/health`, allowing a measured startup window. Health is liveness only. Use bounded failures before restart and check catalogue discovery and both profiles separately in release verification.
5. On SIGTERM remove the instance from new traffic, drain existing work and allow time for worker cleanup. Set the server grace period above the 20 + 5 s budgets with measured cleanup margin and the platform kill deadline above the server grace period. Test idle and in-flight stops, process exit and clean restart. Record unsupported lifecycle behavior as a hosting blocker.

## Capacity and hosting decision

CP 6.5 measured loopback report requests. RSS is per-process high-water memory in MiB. Times include the HTTP operation on the local machine. [Original measurement table and CP 6.6 interpretation](PROGRESS.md)

| Measured workload | HTTP seconds | API peak MiB | Child peak MiB |
| --- | ---: | ---: | ---: |
| Signature full JSON | 0.818 | 107.83 | 164.02 |
| Development full JSON, typed output_limit | 2.611 | 107.91 | 228.06 |
| Development full-suite summary | 2.695 | 107.92 | 228.53 |
| Same summary plus seven simultaneous development inventory reads | 2.725 | 362.17 | 228.11 |

The last row sums to 590.28 MiB as a rough sizing signal. High-water times can differ and RSS can double-count shared pages. Container memory, page cache, ingress overhead and instantaneous combined peak need direct measurement. On Apple M4, five fresh optimizer runs per profile gave median planning times of 25.69 ms and 233.20 ms. A historical first small probe took 26.25 s end to end. Neither measure gives Linux container startup, hosted wake time or throughput on fractional CPUs. [Timing scope](SOLVER_FEASIBILITY.md) · [Phase 8 evidence record](PROGRESS.md)

| Candidate | Decision and required evidence |
| --- | --- |
| Existing local Docker-capable machine | Recommended first release and offline demonstration. Run one image on loopback, with no public exposure or added hosting charge. Start profiling at **1 GiB and one vCPU** as a test configuration. Capacity remains unverified. |
| Same image on an already available, owner-authorized host with HTTPS ingress | Preferred public route if available at zero marginal cost. Confirm isolation, quota, maintenance owner, ingress controls and restart/rollback support. Availability and permission to publish remain open. |
| One managed Render Free Docker web service | Conditional candidate. Published specs list 512 MB and 0.1 CPU. The documented 15-minute idle policy and roughly one-minute wake threaten the first visit. Shared build and traffic allowances can trigger suspension or charges depending on the account. Verify effective limits, timeout, quotas, cost controls and terms before selection. [Compute plans](https://render.com/docs/compute-plans) · [Free service lifecycle and billing](https://render.com/docs/free) |

At CP 9.5 record candidate OS/architecture, cgroup limits in bytes, CPU quota, PID cap, free disk/image limits, build time, egress and included usage, sleep/wake, TLS, request and termination timeouts, log retention and any payment requirement. Use the release digest locally with equivalent enforced limits. From clean starts measure time to health, first root/catalogue and first successful heavy operation separately. Repeat at least five cold and five warm journeys per profile. Exercise the eight-request mix above repeatedly, overload, slow clients, aborted work and recovery. Record sample count, median, worst latency, errors by category, cgroup memory.current/peak and OOM events, CPU time/throttling, parent/child RSS and live PIDs. Check for growth after repeated cycles. Keep actual edge/wake timings pending until authorized deployment.

Proposed acceptance margin is whole-container peak ≤80% of the candidate's enforced memory limit under the supported mix, zero OOM/restarts/leaked workers, successful warm workflows within existing client/server deadlines, and only expected typed errors in negative checks. Record measured startup and a reproducible manual warm-up if needed. Require a documented zero-cost stop at quota exhaustion, including Actions, registry/storage, builds and bandwidth. Unconfirmed pricing, account entitlements or enforceable limits block selection. If no public option qualifies, retain local delivery and record public deployment and verification as pending owner disposition.

## Release checks and operations

GitHub Actions should run on pull requests and candidate revisions with read-only repository access, pinned action commit SHAs, bounded job times and artifacts with short retention. Confirm available included minutes and storage before enabling workflows. Keep untrusted PR jobs isolated from release credentials and owner machines.

- **Backend.** From backend/ use the tested Python and uv versions, check the lock, sync locked with dev tools, verify the dependency environment, and run `uv run --locked python -m pytest -q` with loopback networking. Include real transport and cleanup tests. Full baseline is 420 recorded passes. CI uses synthetic tests and published fixtures. An offline research run has no place in the release pipeline.
- **Frontend.** From frontend/ use the strict clean npm install above, `npm ls --all`, `npm run lint`, `npm run typecheck`, `npm test` and `npm run build`. Baseline is 74 recorded unit passes. Review lockfile deltas and package integrity, license and engine compatibility. Fail on lock mutation or fixture digest drift. Existing lint is ESLint. Any Python lint tool needs a reviewed dev-only pin.
- **Browser.** Run the real five-screen journeys serially against the candidate image. The existing Playwright configuration uses port 5173, Chrome and one worker. The zoom test also hardcodes loopback. At CI implementation make the test origin configurable wherever used. Separate portable functional assertions from screenshot calls embedded in the signature journey. Preserve both-profile functionality, keyboard, contrast, zoom and System-mode checks. Run all 30 pixel comparisons at 1440 and 320 CSS px with macOS system fonts, Chrome 158.0.8127.89, Playwright 1.62.1, scale 1 and existing zero-difference settings. Use a compatible authorized runner or a recorded local check bound to the same revision, with snapshot updates off. Linux functional results and Darwin visual results have separate statuses. Missing matching runner leaves visual acceptance pending. New platform baselines require separate owner visual review.
- **Image and promotion.** Clean build, verify pins and layer inventory, run as non-root under limits, check health, both profiles, missing assets, typed API errors, successful heavy POST, evidence bytes, oversized response, concurrent busy, disconnect/recovery and SIGTERM. Preserve the tested digest and checksums. Release is an explicitly authorized manual promotion of that digest after required checks, with no deploy on PR or automatic paid fallback. Record revision, digest, date, host limits, checks and prior known-good digest. Verify the actual TLS URL, assets, API headers, workflows and release identity after rollout. On failure drain and restore the previous verified digest, or withdraw an initial release and use loopback. Verify restored health and a real workflow.

Serve only public synthetic inputs. Exclude raw datasets, held-out seeds/fixtures, ledgers, local artifacts, credentials, environment files and repository contents from context, images, logs, CI artifacts and HTTP routes. Keep existing fixed catalogue/revision, exact SKU and batch validation, independent replay and simulated review boundary. The public app requires no tokens, uploads, user accounts, persistence, runtime LLM or outbound data calls. If a platform requires release authorization, use an owner-approved least-privilege platform identity scoped to the release job.

Set nosniff, Referrer-Policy no-referrer, frame-ancestors none, and a restrictive Permissions-Policy. Scope CSP scripts and connects to self, block objects and base overrides, test CSS allowances against Recharts inline styles and all palettes. Enable HSTS at the confirmed HTTPS origin. Send no-store for API results and revalidate index.html and appearance.js. Give long immutable caching only to content-hashed assets. Test headers on error responses as well. Return the existing safe typed errors without echoing input, stack traces, paths or environment. The browser must handle upstream non-JSON errors and incomplete bodies safely.

Emit bounded structured JSON to stdout using existing logging facilities. Include UTC time, release ID, allowlisted route template, method, status, duration in ms through delivery, bytes and a bounded category (busy, invalid input, timeout, disconnect, output_limit, integrity, internal). Count expected development export limits separately from unexpected failures. Suppress or sanitize default access logs and review ingress logging and retention. Omit query strings, payloads, IPs, headers, download contents and credentials. Use bounded host logs and native container statistics for active slots/children, memory peak, OOM, CPU throttling and restarts. Health checks stay cheap. Diagnose rising 503s/504s or RSS from these counters, reproduce locally under the same limits and withdraw an unhealthy release. No paid telemetry.

## Demonstration and scientific interpretation

From a fresh session discover both profiles and the revision. In Command Centre inspect dated inventory. In Shortage Radar show authored signature demand and the development forecast. In Continuity Planner solve once and inspect exact-SKU batches, transferable stock, equity and donor effects. In Scenario Laboratory replay the same complete plan_ref under required and exploratory scenarios, including blocked/unavailable arms. In Impact & Evidence verify the same reference, summary scope, review status and downloads. Repeat after a profile change, check stale decisions clear, exercise hash navigation/refresh, Light/Dim/Dark and live System changes, keyboard and mobile widths. Compare downloaded bytes to response bytes across fresh runs. Full signature JSON SHA-256 is `630da3a939591fdee4b30c1684df1f1424f799e5506da84705eded0b624d85de`. Full-suite signature/development summaries are 1,433/1,453 bytes. Development full JSON is 5,541,117 bytes before admission to delivery and must produce typed HTTP 500 output_limit with the verified summary still available. [Approved workflow evidence](PROGRESS.md)

Keep the reviewed image locally before a demonstration and rehearse both journeys on loopback with external networking unavailable. The existing source fallback in prepared environments starts from backend/ with `uv run --locked uvicorn medequiflow.api:app --host 127.0.0.1 --loop asyncio --http medequiflow.api:DeliveryProtocol`, then from frontend/ with `npm run dev` using the locked install. Open http://127.0.0.1:5173/. Record which release and delivery path the audience saw.

Preserve the approved findings and scope wherever scientific results are presented. Seven-day synthetic matched replays across 100 seeds and eight equally weighted cases gave full-policy reductions versus no transfer of 47.04% in unmet tablets (95% interval 46.02–48.02%) and 53.33% in stockout days (51.49–55.09%). Expiry reduction was 0% (0–0%), missing the 20% target. Full had higher network unmet than primary-only (52.33 versus 48.675 tablets/case) and lower induced donor unmet (7.4875 versus 10.5375). Of 800 full-policy cases, recipient benefit occurred without donor harm in 500 and with harm in 200. The other 100 fell back to empty dispatch. Harm affected 200/700 actual dispatches. Preserve adverse outcomes alongside modeled benefits and the recorded distinction between prior metric-definition freeze and later statistical-code binding. Keep preliminary demo benchmarks, forecast accuracy and held-out policy findings labeled separately. Evidence is synthetic, bounded and unsigned. Required checks and bounded optimization establish neither clinical effectiveness nor global optimality. Human review is simulated and pending, with no real dispatch authority. [Evaluation protocol and provenance](EVALUATION_SPEC.md) · [Approved results and limitations](PROGRESS.md)

## Sequential owner checkpoints

Each row ends at owner review. Approval of one deliverable requires separate authorization to begin the next. Keep actual evidence and unresolved failures in PROGRESS.md.

| CP | Deliverable and acceptance |
| --- | --- |
| 9.1 · Specification | Owner reviews release unit, safeguards, capacity test and margin, conditional hosting choices, visual evidence route and subsequent gates. Stop here. |
| 9.2 · Containerization | Build locally from locks and digests. Verify native imports, fixture path/hash, public layer inventory, one non-root process plus transient child, same-origin routes, adapter, health, bounded exports and signal-driven stop/restart. Record image size and digest. |
| 9.3 · CI | Supply Actions checks above. Demonstrate locked clean build, backend/frontend regressions, lint/types, real browser journeys, matching-platform visual evidence and smoke results on the reviewed revision. Record runtime and zero-cost allowance. |
| 9.4 · Operational safeguards | Demonstrate headers, safe logs/errors, bounded ingress, overflow, busy, timeout, cancellation and worker reaping under load. Verify no sensitive files or public research paths, SIGTERM under load, restart and local rollback rehearsal. |
| 9.5 · Hosting feasibility | Submit measured resource matrix, margin, cold/warm timing, timeout compatibility, provider terms and zero-spend disposition. Owner selects a qualified host and authorizes publication separately, or records local fallback and deferred public gates. |
| 9.6 · Deployment | Only on the authorized host, promote the tested digest. Verify public TLS, root/static/API routing, health, typed heavy response, edge cancellation, wake behavior and rollback/withdrawal. Record URL, digest and actual limits. Withdraw on failed checks. |
| 9.7 · Deployed browser verification | Exercise both five-screen journeys from a clean browser through the real public origin. Record hash navigation, four appearance settings, responsiveness/accessibility, reference identity, exact evidence downloads, expected development limit and scientific caveats. Attach platform-labeled visual comparisons and repeat the offline fallback. |
| 9.8 · Final technical closure | Reconcile release identity, CI checks, capacity, security/cleanup, deployed and local browser evidence, rollback path, cost and known limitations. Record owner verdict with any deferred public work identified. Claim public verification only for an exercised public release. Git publication or merge requires explicit authorization. |

## CP 9.2 local container commands

From the repository root, build for the verified Linux ARM64 platform and publish only to loopback. Docker Desktop must be running. The initial build fetches pinned public build inputs. The finished demo needs no external service.

```sh
docker build --platform linux/arm64 -t medequiflow:cp9.2 .
docker run -d --rm --name medequiflow-cp92 -p 127.0.0.1:5173:8000 \
  --read-only --cap-drop ALL --security-opt no-new-privileges \
  --tmpfs /tmp:rw,noexec,nosuid,size=16m --memory 1g --cpus 1 --pids-limit 128 \
  --stop-timeout 40 medequiflow:cp9.2
docker inspect -f '{{.State.Health.Status}}' medequiflow-cp92
curl --fail http://127.0.0.1:5173/api/health
```

Once healthy, open http://127.0.0.1:5173/. With the previously prepared frontend development environment and matching macOS Chrome, the following commands exercise the browser journeys and compare the preserved baselines.

```sh
(cd frontend && npm run test:e2e -- --update-snapshots=none)
docker stop -t 40 medequiflow-cp92
```

## CP 9.3 continuous integration and release evidence

One workflow, Release verification, handles pull requests and pushes to main. Its single 25-minute job uses the standard Ubuntu 24.04 x64 runner. New runs cancel older runs on the same ref. Actions use full commit SHAs, contents-read access and checkout without persisted credentials. Dependency and Docker caches are job-local. The workflow uploads no artifacts, publishes no image and requests no deployment credentials. Actions logs identify the tested Git revision, local image ID, browser version and test results.

**Private repository activation.** Before enabling hosted execution, the owner must confirm remaining included usage and an enforceable stop before paid overage on the billing account. Then set the nonsecret repository variable `ZERO_COST_CI_CONFIRMED=true` while those conditions hold. The job skips private/internal repositories without this confirmation. A skipped job provides no release evidence, even if GitHub permits a merge. Account confirmation and an executed passing check are separate requirements. Standard public-repository runners qualify directly. [GitHub Actions billing](https://docs.github.com/en/billing/concepts/product-billing/github-actions)

**Portable checks.** CI verifies both approved lock hashes and the public fixture hash, runs the complete backend regression from backend/, and exercises frontend lint, unit tests, strict typing and production build. An isolated BuildKit probe applies the actual ignore rules to empty stand-ins for sensitive and unnecessary files. Only its positive-control fixture may pass. The workflow then builds linux/amd64, checks image architecture, starts the restricted container with its original entry point, waits for Docker health, verifies UID and private/missing route responses, runs the existing six browser tests and checks clean shutdown. Successful heavy POSTs exercise the required delivery adapter. Evidence checks compare the Signature download to both approved digests and verify Development summary availability after the bounded JSON error.

**Visual sign-off.** Linux runs the functional, responsive, accessibility, theme and zoom assertions. The pixel comparisons run only on macOS with Chrome 158.0.8127.89, the approved fonts, the locked Playwright and disabled snapshot updates. Before release, record the local macOS result and 30 comparisons for the same reviewed source as the candidate. A Linux CI pass alone leaves visual sign-off pending. On a trusted machine, run the CP 9.2 container and execute from frontend/:

```sh
npm run test:e2e -- --update-snapshots=none
```

`MEDEQUIFLOW_TEST_ORIGIN` overrides the default loopback origin, including the persistent zoom context. `MEDEQUIFLOW_CHROME_PATH` can select the matching local browser executable. Review local-only changes before running them on an owner machine. No self-hosted runner is connected to PR jobs.

## CP 9.4 local operations

Build and start from the repository root. Keep the current and previous verified image IDs locally for rollback. Record the actual image ID alongside the checkpoint label in the logs.

```sh
docker build --platform linux/arm64 -t medequiflow:cp9.4 .
docker image inspect -f '{{.Id}}' medequiflow:cp9.4
docker run -d --name medequiflow-demo -p 127.0.0.1:5173:8000 \
  --read-only --cap-drop ALL --security-opt no-new-privileges \
  --tmpfs /tmp:rw,noexec,nosuid,size=16m --memory 1g --cpus 1 --pids-limit 128 \
  --log-driver local --log-opt max-size=1m --log-opt max-file=3 \
  --stop-timeout 40 medequiflow:cp9.4
docker inspect -f '{{.State.Health.Status}}' medequiflow-demo
curl -i http://127.0.0.1:5173/api/health
```

When healthy, open http://127.0.0.1:5173/. Liveness exercises the API process. A completed optimize/validate journey exercises the adapter, child interpreter, native libraries and verified fixture.

**Request diagnostics.** Each ASGI response starts with a fresh server-generated X-Request-ID. Match it to the structured stdout request record. UTC, release label, allowlisted route/method, status, bounded category, body bytes and monotonic duration in milliseconds describe the server operation. Bytes count body chunks passed to ASGI send. A write failure can follow a successful status. Duration includes work up to return or interruption, including transport drain for admitted API responses. A disconnected client may receive only part of the response. Heavy requests also produce worker_started and worker_reaped with the same ID and PID. The latter includes the return code after wait. A negative return code can accompany intentional cancellation. The parent can report an operation failure even when a child exits normally with a typed error.

```sh
docker logs --tail 100 medequiflow-demo
docker stats --no-stream medequiflow-demo
docker top medequiflow-demo -eo pid,ppid,comm
docker inspect -f 'health={{.State.Health.Status}} OOM={{.State.OOMKilled}} restarts={{.RestartCount}}' medequiflow-demo
docker exec medequiflow-demo cat /sys/fs/cgroup/memory.peak /sys/fs/cgroup/memory.events /sys/fs/cgroup/cpu.stat
```

Docker's local log driver rotates at 1 MB with three files. Rotation and container removal limit diagnostic history. Standard Uvicorn lifecycle messages accompany the JSON events. The release disables access logging, proxy header trust and the server identification header. Event fields omit URLs, query strings, bodies, client identifiers, credentials, child output and exception text. Native resource samples apply to this container. Cgroup file names above assume Linux cgroup v2.

| Observation | Local action |
| --- | --- |
| 503 busy | Allow the current request to finish, honor Retry-After, then retry manually. API admission permits eight simultaneous requests including one heavy operation. Static delivery has eight independent slots with a five-second ceiling. |
| 503 delivery_unavailable | Inspect the image command. Start the verified image with one Uvicorn process, asyncio and medequiflow.api:DeliveryProtocol. |
| 413 input_limit or invalid_request | Check the selected route, request shape and documented byte limits. Use the public UI to rediscover the supported revision. |
| 504 timeout, write_timeout, disconnected or interrupted | Discard partial output. For heavy work, match worker start/reap and check that a fresh request succeeds. Compare CPU throttling, memory events and OOM status if it recurs. |
| 500 output_limit on Development full JSON | Request the verified full-suite text summary. The 4 MiB output ceiling still applies. An integrity or internal error requires investigation against the verified image and fixture digest. |
| Liveness or recovery fails | Inspect bounded logs and container state. Stop the candidate and restore the previous verified image by ID on the same loopback port. Verify health and a real workflow before resuming the demonstration. |

All app-generated responses include nosniff, no-referrer, a restrictive Permissions-Policy, and a CSP with same-origin scripts/connections, blocked frames and base overrides. Inline styles support charts and appearance controls. API and error responses use no-store. The HTML entry and appearance bootstrap revalidate. Versioned JS/CSS assets support immutable caching. Pre-ASGI framing errors and eventual proxy responses fall outside these headers and correlation records. Public TLS, HSTS and ingress limits require verification at the eventual HTTPS edge. The 20-second heavy processing and independent five-second write deadlines remain in place.

Stop with `docker stop -t 40 medequiflow-demo`, which signals PID 1 and gives the server a 30-second graceful shutdown window plus cleanup margin. Inspect `docker inspect -f '{{.State.ExitCode}} {{.State.OOMKilled}}' medequiflow-demo`. Use `docker start medequiflow-demo` to restart. For rollback, retain the stopped candidate under another container name and repeat the run command with the previous local image ID. Recheck catalogue, optimization and verified downloads. These local controls cover application work after HTTP parsing. Public connection limits, slow handshake behavior and provider log retention remain open.

## CP 9.5 hosting feasibility assessment · 2026-12-05

### Measurement boundary

The test used the approved CP 9.4 Linux ARM64 image by immutable local ID `sha256:004a97b6c03546b74b7352182d5e74a1fcfb72fa8faaf8c4839ec186759e969f`. Docker Engine 29.9.2 ran Linux 7.0.14-linuxkit on aarch64. The VM reported ten CPUs and 8,319,504,384 bytes of RAM. The image occupied 491,823,830 bytes. The read-only overlay reported 444,612,804 KiB available on the shared VM filesystem. Build, image pull and VM boot were outside these measurements.

Each fresh container used loopback, the original release entry point, UID 10001, read-only root, dropped capabilities, bounded logs, a 16 MiB tmpfs, a 128-task cap and zero swap. The main trial enforced 1,073,741,824 bytes and a 100,000 µs CPU quota per 100,000 µs period. The smaller trial used 536,870,912 bytes and 10,000 µs per period. This gives the smaller trial at least as much memory as a nominal 512 MB offer. Provider hardware, scheduling and health checks can differ.

Launch-to-health, first root, catalogue and first successful optimize were timed independently from the start of `docker run`. These cumulative timings include loopback polling and startup instrumentation. A cold journey was the first HTTP workflow in a fresh process with the image already present. A warm journey immediately repeated it. Journey times run from the root request through the final evidence response and include downloading the bytes. The development workload includes forecast and releases seven inventory GETs and a full-suite summary POST from the same client barrier. The browser uses a smaller read fan-out in normal operation. CP 9.4 supplied the separate browser, exact visual and forced transport write-timeout evidence.

Capacity uses cgroup v2 `memory.peak` for the entire container lifetime through the final sample. The kernel accounts for the parent, ephemeral child, threads and charged cache concurrently. Acceptance requires peak ≤80% of memory.max, successful warm requests within the existing deadlines, no OOM, restart or unreaped worker, and expected negative controls only. CPU counters include startup, workers, health checks and small in-container counter reads. Throttled time can accumulate across runnable threads. Host-side RSS samples at approximately 350 ms intervals are diagnostic only. Worker ID pairs were reconciled from bounded logs and the final process list was checked.

### Public options screened against official terms

| Candidate | Resource, execution and ingress limits | Cost and selection boundary |
| --- | --- | --- |
| Render Free web service on Hobby | 0.1 CPU, 512 MB, ephemeral disk. HTTPS terminates at the load balancer and one HTTP port is forwarded. After 15 idle minutes the service sleeps and wake typically takes about a minute. HTTP responses may take up to 100 minutes. The app retains its own 20-second processing limit. Default SIGTERM grace is 30 seconds and the tested container expects 40 seconds. Rollouts can overlap. [Compute](https://render.com/docs/compute-plans) · [Lifecycle](https://render.com/docs/free) · [Ingress](https://render.com/docs/web-services) · [HTTP timeout](https://render.com/articles/why-does-my-render-app-time-out-after-30-seconds) · [Shutdown](https://render.com/docs/deploys) | 750 free instance-hours per workspace/month, 5 GB Hobby outbound bandwidth and 500 included Starter build minutes. Build disk limit 16 GB and build timeout 120 minutes. Hobby logs retained seven days. Without a payment method, egress exhaustion suspends services and exhausted build minutes pause builds. A linked payment method can permit overages. Account state, runtime image/disk ceiling and edge cancellation/buffering remain unverified. [Bandwidth](https://render.com/docs/outbound-bandwidth) · [Build limits](https://render.com/docs/build-pipeline) · [Logging](https://render.com/docs/logging) · [Billing behavior](https://render.com/docs/faq) |
| Hugging Face Docker Space on CPU Basic | Published default is 2 vCPUs, 16 GB RAM and 50 GB ephemeral disk. A Docker Space exposes one configurable app port, defaults to 7860, and documents UID 1000. The direct HTTPS app origin would be needed because our CSP blocks embedding. CPU Basic sleeps after 48 idle hours. Default startup timeout is 30 minutes. Wake latency, per-request timeout, shutdown grace, edge disconnect propagation, image/build ceiling and isolated resource caps remain unverified. [Hardware and visibility](https://huggingface.co/docs/hub/spaces-overview) · [Docker runtime](https://huggingface.co/docs/hub/spaces-sdks-docker) · [Configuration](https://huggingface.co/docs/hub/main/spaces-config-reference) · [Sleep behavior](https://huggingface.co/docs/hub/spaces-gpus) | CPU Basic has zero hourly hardware cost, but creating a Docker Space requires a paid personal or organization plan. The free personal exception applies to Gradio ZeroGPU. No existing eligible entitlement was established. Public-app bandwidth allowance, hard overage stop and log retention were not confirmed. No purchase or account inspection was undertaken. [Creation eligibility](https://huggingface.co/docs/hub/spaces-overview) |

An existing owner-operated public host would require verified spare quota, an authorized TLS ingress with bounded buffering and disconnect propagation, a zero-cost traffic/storage ceiling, and a maintenance owner. No such host was identified. No provider was contacted through an account, no image was published and no public deployment was attempted.

### Measured local capacity at 1 GiB and one vCPU

Five new containers per profile each ran one cold and one warm journey. All 20 journeys completed. Of 220 workload requests, 210 returned HTTP 200 and ten Development full JSON requests returned the expected HTTP 500 `output_limit`. The 1,453-byte verified Development summaries and Signature whole-envelope digests matched the approved release. No unexpected request errors or timeouts occurred in these journeys.

| Profile | Whole-container peak, worst | Memory headroom | Launch → health / root / catalogue / optimize, median seconds | Cold journey, median / worst s | Warm journey, median / worst s |
| --- | ---: | ---: | --- | ---: | ---: |
| Signature | 230,273,024 bytes (219.6 MiB) | 78.6% | 1.667 / 1.758 / 1.947 / 3.479 | 8.148 / 8.229 | 8.050 / 8.208 |
| Development | 399,413,248 bytes (380.9 MiB) | 62.8% | 1.668 / 1.751 / 1.914 / 3.726 | 15.431 / 15.650 | 15.147 / 15.317 |

| HTTP operation | Signature median / worst s | Development median / worst s |
| --- | ---: | ---: |
| Optimize | 1.472 / 1.573 | 1.722 / 1.826 |
| Independent validation | 1.470 / 1.509 | 1.983 / 2.039 |
| Six-case simulation | 1.536 / 1.602 | 2.146 / 2.196 |
| Full JSON | 1.729 / 1.795 | 3.716 / 3.909 (expected size rejection) |
| Verified summary | 1.703 / 1.770 | 4.270 / 4.331 (seven concurrent inventory reads) |
| Forecast | Authored demand | 1.207 / 1.249 |
| Concurrent inventory GET | Outside the Signature journey | 1.124 / 1.230 |

Each applicable operation has ten observations per profile, except the 70 inventory reads. Across the ten containers, launch to first health took at most 1.992 s. Launch to the first successful optimize took at most 3.797 s. Response body totals were approximately 0.187 MB per Signature journey and 4.788 MB per Development journey. Those totals include the scripted requests only and exclude browser assets, TLS and protocol overhead.

The ten cgroups consumed 252.93 CPU-seconds through final sampling, including the extra negative controls in the final Development run. Signature used a median 17.72 CPU-seconds per two-journey container and Development 31.97. Quota throttling affected 1,171 of 2,573 periods, with 157.36 aggregate throttled seconds. All memory.events counters for max, OOM and OOM kill were zero. All containers stopped with exit 0, zero automatic restarts and no surviving API worker. All 113 worker starts matched a reap. The largest separate API/worker RSS samples were 340.5/201.6 MiB. Cgroup peak determines the headroom verdict.

After the first and second Development journeys, memory.current ranged from 191.4–196.8 and 209.3–225.9 MiB respectively. Signature ranges were 105.3–108.4 and 112.5–115.7 MiB. Sampling includes a shell and kernel-accounted cache. The paired increase warrants distinguishing short-run capacity from long-running retention. Final task counts at sampling were 13 for Signature and 19 for Development, including threads/probe activity. An extra overlapping heavy POST received the expected 503 in 0.002 s. After the first client disconnected, a new optimize succeeded in 1.834 s. A one-second delayed reader received the complete 3,291,634-byte Development simulation. The prior CP 9.4 slow-reader write-timeout, restart and rollback results remain applicable.

A separate retention check kept one Development API process alive for eight consecutive synchronized batches. All 64 responses succeeded. After each batch, memory.current was 168.8, 202.6, 210.0, 213.1, 221.2, 225.8, 227.9 and 220.6 MiB. Peak reached 380.5 MiB and stayed there on the last batch. The process retained memory across batches. Eight batches do not establish a steady-state ceiling. The cgroup used 37.47 CPU-seconds, throttled in 206/378 periods and recorded zero OOM events or restarts.

### Reduced CPU trial and hosting decision

The initial small-container attempt missed its 60-second HTTP readiness window. Docker recorded exit 137 following stop, OOMKilled false and zero restarts. No final cgroup snapshot was retained for that attempt. With a 150-second observation window, both fresh containers reached HTTP health after 35 unsuccessful readiness polls each. The following results cover one cold journey per profile. Further repetitions were unnecessary once required operations failed.

| 512 MiB, 0.1 CPU | Signature | Development |
| --- | ---: | ---: |
| Launch to first HTTP health | 71.73 s | 70.33 s |
| Peak charged memory / remaining headroom | 389.65 MiB / 23.9% | 308.39 MiB / 39.8% |
| CPU consumption / throttled periods | 16.97 CPU-s / 1,693 of 1,705 | 21.64 CPU-s / 2,161 of 2,174 |
| Cumulative throttled time | 204.85 s | 324.13 s |
| Workload outcomes | 4 HTTP 200, 3 HTTP 504 | 2 HTTP 200, 5 HTTP 504, 8 client timeouts |

Signature optimized in 18.49 s and passed independent validation in 16.71 s. Simulation and both exports exceeded the processing deadline. Development returned only the root and catalogue successfully. Optimize, forecast, validation, simulation and full JSON returned deadline errors. After optimize failed, continuation probes used the approved Development reference to measure each operation independently. All seven inventory reads timed out at 10 s and the concurrent summary timed out at 35 s. One of six Development workers was still present at the final pre-stop sample after client timeout. Its reap was unconfirmed at that boundary. Both extended-window containers then exited 0 with zero OOM events, OOM kills or automatic restarts. Passing the memory threshold on these incomplete journeys cannot qualify the smaller configuration.

**Disposition.** Retain the local CP 9.4 release at 1 GiB and one vCPU. Its worst observed whole-container peak left 62.8% headroom, above the required 20%. The smaller Render-like budget failed the workflows on CPU time. Docker Spaces lacks a confirmed zero-additional-cost creation entitlement. Public wake, ingress behavior, native hosted execution and account-specific overage controls remain unverified. ZERO_COST_CI_CONFIRMED stays disabled. Public deployment is deferred at the CP 9.5 owner gate.

## CP 9.6 authorized local release

**Scope.** The owner authorized one Linux ARM64 container on loopback, at 1 GiB RAM and one vCPU. CP 9.6 promotes the measured CP 9.4 artifact. Its stdout release field therefore remains `cp9.4`. The local tag is `medequiflow:cp9.6-local`, the approved image index is `sha256:004a97b6c03546b74b7352182d5e74a1fcfb72fa8faaf8c4839ec186759e969f` and its runnable ARM64 manifest is `sha256:04076a35acff1a12be57f49ff2106c5e79f2cf0a2d6848e9189097cd463f3eaa`.

From the repository root with Docker Desktop running, use these commands:

```sh
bash scripts/local-release.sh build
bash scripts/local-release.sh start
bash scripts/local-release.sh health
```

Open http://127.0.0.1:5173/. Start waits for Docker health and checks the public health contract on loopback. If the release is already running, use health directly. For shutdown, use `bash scripts/local-release.sh stop`. To withdraw the running promotion and return to the previously verified local configuration, use `bash scripts/local-release.sh rollback`. Rollback gracefully replaces the managed container on the same port and verifies health. Its label becomes cp9.4. The runtime bytes and restrictions are identical because this promotion introduced no image change. To restore the cp9.6 label, stop and start.

Build writes a separate local rebuild tag. Start prefers the original immutable index. If it is absent, start looks for the restored standalone ARM64 manifest, then checks the local rebuild. Every path requires the exact approved ARM64 manifest. Build attestations can change the index even when the runnable manifest matches. A different runnable manifest requires review. Build cache and locked packages affect rebuild availability. Start uses the local image store with pulling disabled.

The launcher sets RAM and combined RAM/swap to 1 GiB (zero swap), one CPU, 128 tasks, a read-only root, a 16 MiB tmpfs, dropped capabilities, no-new-privileges, bounded local logs and 40 seconds for SIGTERM cleanup. The adapter, single worker, security headers and deadlines come from the approved image. Use the CP 9.4 diagnostics for operational troubleshooting.

**Public release pending.** The CP 9.5 lower-resource trial at 512 MiB and 0.1 CPU yielded eight HTTP 504s and eight client timeouts. Public eligibility, enforceable zero-overage terms and ingress behavior remain unverified. ZERO_COST_CI_CONFIRMED stays disabled. The owner subsequently approved CP 9.7 on the local release.

## CP 9.8 recovery and replacement review

**Exact recovery.** Retain a copy of the untagged platform archive from `artifacts/phase9/cp98/platform.tar` on owner-controlled local media independent of the Docker store. Its SHA-256 is `3b18a36bb58a9128a01e41b6a614b4b6fd015d98cd5b7d7c9cdd296fe7d2d586`. Git ignores this archive. The recorded export was `docker image save --platform linux/arm64 -o platform.tar sha256:004a97b6c03546b74b7352182d5e74a1fcfb72fa8faaf8c4839ec186759e969f`. Preserve the verified archive bytes. A newly serialized archive must pass the same checksum to use this procedure.

On an ARM64-capable Docker engine with the containerd image store and platform-aware inspect/load support, run the following from the repository root. Use an absolute path if the archive is outside the repository.

```sh
bash scripts/local-release.sh restore artifacts/phase9/cp98/platform.tar
bash scripts/local-release.sh start
bash scripts/local-release.sh health
```

Restore verifies a private copy before import and checks the platform identity afterward. It imports the exact approved config and all nine layers without tags or an index attestation. It can run while the live service is up. Start requires port 5173 to be free. The original index remains preferred. Use the existing stop and rollback commands. For an isolated rehearsal with the pinned macOS Chrome configured, run `bash scripts/check-release-recovery.sh artifacts/phase9/cp98/platform.tar medequiflow:cp98-review-rebuild`. The second argument names a locally available image with a different ARM64 manifest for the rejection check. The drill uses port 5198, exercises both browser journeys, rolls back on that port and stops the drill container.

**Source rebuild with a new digest.** File and OCI creation times differed between the approved and uncached builds. Pinned inputs alone cannot guarantee exact reproduction of the historical manifest. Keep any different digest quarantined. If the exact artifact is unavailable, the owner must authorize assessment and separately approve a named replacement digest before changing the launcher. Apply the following procedure:

1. Bind the checkout and actual Docker build context. Check the CP 9.2 lock and fixture hashes, Dockerfile SHA-256 `e13b70b79e419772a2ddd0f72face8aa0a4c8a14e37813838bcd1d5fe719e654` and .dockerignore SHA-256 `f70167327c49ebd6eb4afede3d44e7457f5990e46b7904ac484c927c295a7c81`. Export the context with a scratch stage and `COPY . /`. For the 46 regular files sorted by relative path components, hash the UTF-8 lines `<lowercase file SHA-256><two spaces><relative POSIX path><LF>`. Expected SHA-256 is `79746b4c6355305fa872ca28be0785d940ec394a4503ca055e774b3e75848609`.
2. Build ARM64 with the locked packages, a separate tag and cache disabled. Record the immutable index and runnable digest. Inspect the ARM64 manifest, image config, history and provenance separately. Compare the three resolved base/tool digests, the five base/workdir layers and runtime configuration to the approved reference. For each remaining layer compare paths, file types, bytes, links, owner/group, permissions and any extended attributes. Account for each timestamp difference. An unexplained difference, missing trusted reference or failed check ends equivalence assessment.
3. Start the assessed digest on an unused IPv4 loopback port with all CP 9.6 controls. Inspect actual health, ports, UID, restrictions and cgroups. Exercise both synthetic profiles with the returned plan references, independent checks, simulation and full-suite reports. Verify Signature canonical hashes and Development output_limit plus the retained verified summary. Stop the candidate. Rehearse rollback in isolation and retain the original artifact. The CP 9.8 findings record contains the applied comparison and results.
4. Present the candidate digest, evidence and rollback identity for explicit owner approval. Only a subsequent authorized change may pin a replacement and establish its own verified recovery archive. A passing assessment confers no launch authorization.

The review verified exact runnable recovery from the retained archive and behavioral equivalence of one separately rebuilt candidate. It did not establish a fresh-host source build that reproduces the historical digest.
