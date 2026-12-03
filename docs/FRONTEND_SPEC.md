# MedEquiFlow frontend specification

**CP 7.1 · proposed for owner approval.** A district supply planner should be able to trace a proposed batch movement back to the dated shortage it addresses, inspect its effect on the donor under the same assumptions, and take away reproducible evidence. ContinuityProof names that modeled assessment. Every screen identifies the data as synthetic. Human review remains pending and simulated. Nothing in this workflow approves or dispatches medicine.

## Shell and visual language

Use one semantic CSS-variable palette in src/styles.css. Bind Tailwind utilities, shadcn tokens and Recharts SVG attributes to the same variables. Each resolved theme supplies the full set of role values. Components share markup, interaction and layout across themes. Use native browser APIs for theming.

| Resolved theme | Canvas and panels | Foreground, actions and comparison series |
| --- | --- | --- |
| Light | Clean off-white canvas (#F6F8F7) with white panels | Navy text and baseline (#102A43), slate secondary text (#405469), dark teal actions and candidate series (#006B65). |
| Dim | Muted slate-blue canvas (#283746) with gently raised slate panels (#334556) | Soft off-white text, pale blue-gray baseline and subdued aqua accents. Keep surface transitions gentle for extended sessions while retaining legible secondary labels and focus rings. |
| Dark | Deep navy canvas (#0B1626) with navy panels (#142538) | Pale foregrounds, light blue baseline and bright teal actions and candidate series. Use dark ink on bright filled actions. |

Define paired foreground and background tokens for page, card, popover, muted surfaces, primary actions and every status. Define roles for inputs, borders, focus rings, overlays, hover/selected rows and loading indicators. Include chart roles for series, axes, labels, grid and tooltip. Tables, forms, portaled dialogs, tooltips, alerts and loading, empty and disabled states must inherit the resolved root palette. Map each domain status to its text label plus a shape, icon or line pattern wherever color distinguishes a state. Target WCAG 2.2 AA in every palette and measure actual foreground/background combinations, including chart labels, status fills and interactive states.

Place a visibly labeled native **Theme** select in the header on every screen, reachable by keyboard at every breakpoint. Offer System (default), Light, Dim and Dark. Keep the chosen preference visible. System follows live changes to the device’s light/dark setting through prefers-color-scheme. Explicit choices take precedence, including Dim. Store only the chosen preference in one origin-local localStorage key. Missing or invalid values resolve to System. If storage is unavailable, apply changes in memory for the session.

Before first paint, a small synchronous head initializer reads the preference, resolves System, and sets the document root theme and native color-scheme (light for Light, dark for Dim and Dark). Apply the matching canvas immediately. Initialize React from that same selection to avoid a flash on cold load, refresh or direct navigation. Changing theme preserves focus, filters, pending requests and the current decision.

Make the flagship comparison recognizable by its paired baseline and candidate columns, always in that order, with aligned dates and tabular numerals. Use a system sans-serif stack, 16 px body, 14 px table labels, 20–24 px section headings and a single 28–36 px page title. Use a 4/8/12/16/24/32/48 px spacing scale, modest corner radii, thin rules between ledger rows and generous space around the primary decision. Avoid remote assets and decorative charts.

Desktop (≥1024 px) has a left navigation rail with the five named links and a header with profile/revision, origin date and synthetic label. The main column starts with the screen title, the question it answers and one primary action where applicable. Use two columns for evidence and detail. At 640–1023 px move navigation above the content and collapse secondary panels below it. Below 640 px use a keyboard-operable navigation disclosure, stacked labeled controls and a single column. Show the decision digest with a short visible prefix and accessible full value wherever a fixed decision is in use.

Use shadcn-style buttons, native selects where sufficient, disclosures, labeled field groups, status labels, inline findings and semantic tables. Teal check + “Passed required modeled checks” is scoped to independent assessment. Amber triangle + “Review required”, red stop + “Rejected”, slate dash + “Unavailable” and a text-labeled progress indicator have distinct meanings without color. Keep focus visible on all backgrounds, controls at least 44 px tall, text contrast ≥4.5:1 and essential graphics/focus contrast ≥3:1. Provide a skip link, ordered headings, current-page indication, labeled table headers/captions and status announcements through a polite live region. Move focus to the heading after navigation and to an error summary after a failed submission. Preserve focus after pagination. At narrow widths keep identity, unit and status visible, with secondary fields in row disclosures or a labeled keyboard-scrollable table. Verify at 320 px and 200% zoom.

Use Recharts for dated comparisons with solid/dashed lines, distinct markers, direct series labels and explicit axis units. Align domains across matched arms. Offer the same dated rows as an accessible table adjacent to every plot. Gaps stay gaps. All details accessible on hover must also be reachable by keyboard or in the table. Respect prefers-reduced-motion by disabling chart interpolation, shimmer and animated transitions.

## Application and transport boundary

One local React + TypeScript + Vite application with strict typing. A small hash-based navigation map gives the five screens links, back/forward and refresh without router infrastructure. On refresh, rediscover the catalogue and start without a decision. Keep profile, revision, request generation, fixed decision and its scoped results in a shell-owned reducer/context. Screen-local state owns filters, page offset and disclosures. Keep only current results in memory. Use native fetch, AbortController and Blob downloads. No global state package, query framework, persistence of decisions or API data, service worker, analytics, backend changes or runtime LLM. Synthetic-only, zero additional spending.

Run the backend **from backend/** exactly as documented:

```sh
uv run --locked uvicorn medequiflow.api:app --host 127.0.0.1 --loop asyncio --http medequiflow.api:DeliveryProtocol
```

For local development bind Vite to loopback and proxy relative /api requests unchanged to http://127.0.0.1:8000. Preserve paths, bodies, status, media type and Retry-After. Propagate aborts and allow the server deadlines to fire. For a later release serve Vite's built static assets at the same origin and route /api unchanged to the single transport-aware backend. Keep API errors outside any SPA fallback. No permissive CORS, automatic proxy retries, caching of decisions, extra workers, extended backend deadlines or larger payload limits. Hosting and provisioning belong to a later gate.

### Client contract

Keep wire types and small runtime readers at the API boundary. Pin them against the merged API routes and their local OpenAPI schema during implementation. Treat incoming data as unknown until the endpoint reader checks required fields, discriminants, finite/safe quantities, nullable arms, context and exact selector identity. Retain dates as ISO calendar strings, costs as integer minor units and rational/decimal text losslessly. A rounded chart point may link to the exact fraction in its table. Fail closed on malformed, mismatched or unexpected responses. The UI formats recorded findings and matched differences. It does not reimplement eligibility, optimization or verification.

| Endpoint under /api | Input and binding | Consumer |
| --- | --- | --- |
| GET health | No parameters. Liveness only. | Command Centre |
| GET scenarios | Discover profile/revision, required cases, assumptions and registered exploratory IDs. | Shell and Laboratory |
| GET facilities, GET medicines | Exact catalogue profile and revision on each. Use returned IDs, names, units and scope. | Shared selectors and row labels |
| GET inventory | Same selector, optional facility/SKU, offset and limit 1–200. Reset offset on filter changes, follow next_offset until null. | Centre and Planner opening lots |
| POST forecast | Development selector, facility, sku and optional distinct destination. Omit unused keys. | Radar and Planner |
| POST optimize | Only profile and revision. Fixed server planning scope, independent of display filters. | Planner |
| POST validate | Sole field plan_ref from the completed optimize response. | Planner and Evidence |
| POST simulate | Same plan_ref and optional catalogue challenge_id. Omission requests the full suite. | Laboratory |
| POST reports | Same plan_ref, format json or summary and optional challenge_id. | Evidence |

GETs have no body. Use URLSearchParams for bounded selectors and UTF-8 application/json objects for POSTs. No null optional selectors, arbitrary IDs, seeds, scenario edits, allocations or upload controls. Keep requests within the 1 KiB query and 4 KiB POST caps. Discover the revision even for the initial signature selection. Bind each contextual response to profile, revision, snapshot hash, origin and demand source. Keep the returned immutable plan_ref object (profile, revision, decision_digest) intact. Never construct it from displayed rows, hash prefixes or report content_digest. A completed no-transfer decision can continue if a reference exists.

All five POSTs share one foreground heavy-operation slot across screens. Start only on explicit action, disable conflicting submissions, consume the complete response before releasing the client slot and never queue speculative requests. Limit concurrent reads to three, below the server's eight total admissions. Each call captures a monotonically increasing generation plus its selector, operation, filters, plan identity and challenge scope as applicable. Only the current owner can commit data, errors or loading-state changes. On profile/revision change abort requests, increment generation and clear all derived results, filters, decision, export URLs and selection before loading new reads. Starting another solve invalidates every previous continuation immediately, even in the same profile. Changing filters/challenge invalidates dependent views. Navigation cancels unfinished screen work and retains only completed, still-matching shared results. Back/forward never resurrects a stale decision.

Display the operation name, scope and Cancel while waiting. Use a proposed 35 s browser deadline through complete body consumption for POSTs, allowing the server's 20 s processing and separate 5 s read/write budgets plus local overhead. Use 10 s for reads. Abort and discard partial bytes on timeout, disconnect or cancellation. Client cancellation does not attest server release. Recovery always starts a fresh user action. Distinguish these outcomes:

| State | Presentation and recovery |
| --- | --- |
| Idle, loading, empty | Prompt for the relevant action, then show labeled progress. A successful empty inventory page offers previous page/reset filters. Empty allocations use the producer's reason. |
| Incomplete or insufficient evidence | Show completed stages, bound if supplied, missing evidence, counts and reasons. Null plan_ref disables all continuation actions with continuation_reason. Verifier abstention and unavailable arms retain their own labels. |
| Modeled rejection | HTTP 200 can contain rejected findings. Preserve case, date, SKU, batch, observed/expected and reasons when present. Keep rejection visible in downstream evidence. |
| HTTP failure | Parse error.code, message, field and retryable even on a summary request. On 400/413/415/422 identify the invalid request and offer reset to registered selectors. On 404 refresh catalogue. On revision_conflict clear scope and rediscover. On decision_conflict discard the decision and dependents and offer a fresh solve. |
| Busy, unavailable or interrupted | For admission 503 honor Retry-After before enabling manual retry. For delivery_unavailable show the documented startup command. Distinguish server 504, browser timeout, cancellation, offline and invalid/truncated responses. On internal error show a safe failure with no result. Never present plain proxy/framing errors as domain findings. |

## Five screen journeys and acceptance

### Command Centre · What inventory are we starting from?

Land on the signature profile. Place the catalogue selector beside origin, demand provenance and revision. Below, show the selected profile's assumptions, required cases and facility/SKU counts from complete catalogues. Use the main table for opening inventory: facility, exact SKU/strength/form/unit, batch, physical quantity, as-of, expiry and lot status. Filter by facility/SKU and page through results. Never sum mixed SKU units into a headline. Provide links to inspect development projections or plan the current profile. Liveness failure and inventory failure each have their own recovery. **Accept** when changing profile replaces every row and selector, filtered totals match the API and no quantity implies transferable stock.

### Shortage Radar · Where does demand go unmet?

Development users select a facility and exact SKU and request a forecast. Put observation coverage, missing and stockout-censored counts beside the estimate. Display base and assumed-stress no-transfer projections by date with first unmet date, unmet quantity and reserve breaches distinguished. A completed timeline with no unmet day reads “None in modeled horizon”. An absent projection reads “Insufficient evidence” with the returned reason. Show eligible dated series only. Let users carry the exact pair into Planner for a destination-specific envelope. For signature, explain that seven days of demand are authored and link to the matched assessment. **Accept** when signature sends no forecast request, a changed pair cannot display old dates, and abstention, observed zero and no projected shortage render distinctly.

### Continuity Planner · Does the proposed movement shift the shortage?

Lead with **ContinuityProof** and three steps: compute a candidate, independently check it, then examine residual risk. Show the planning scope and required cases above the action. On development, a separate expandable stock panel pairs opening lots with a requested donor/SKU/destination envelope assuming zero prior commitments. Explain its modeled conditions and prohibit adding envelopes across destinations. For signature, use authored loads and lot lines from the decision/evidence. Show an unavailable envelope where no forecast envelope exists.

After Optimize, show actual source → recipient lines with exact SKU, batch, units, dispatch, case-specific arrival and cost. Keep the producer badge, reason, solver status, stages, completion, bounds and runtime beside the table. Objectives rank feasible choices. Hard checks cover eligibility, route, expiry, conservation and donor protection. Enable “Check this decision” only with its exact reference. Place the independent required verdict, reasons and scope above two aligned panels:

- **Donor continuity.** Choose required case and donor/SKU. Compare baseline and candidate daily unmet and reserve shortfall. Show the API's incremental_unmet and incremental_reserve separately and donor_only rows when available. Label a baseline deficiency explicitly. A reserve breach measures stock below policy reserve.
- **Recipient service.** For the same case compare exact-pair served/demand, unresolved units, first unmet date and stockout days. Pair the arrival schedule with dated service rows. Show worst positive-demand facility/SKU service and the underlying pair rows for equity review. Keep units separate by SKU.

**Accept** when the judge can trace a returned allocation through one donor day and one recipient day to their matched no-transfer rows. Display feasible/incomplete claims as returned, preserve unresolved demand and keep pending simulated human review visible. A candidate can never acquire a pass badge from a successful solve.

### Scenario Laboratory · What happens to these same lines under disruption?

With no reference, link to Planner. Otherwise pin the fixed decision lines, digest and required assessment above a selector for one registered challenge or the full suite. Show assumptions and scope, then run Simulate once. List each returned status (evaluated, risk, blocked, rejected, incomplete), findings and available matched arms. Expand a challenge to inspect dated donor/recipient effects or the blocked original batch line and reason. A stale case may have neither arm. Keep the required verdict visible alongside review_required and incomplete. **Accept** when the same reference reaches every request, no challenge triggers another solve, and a blocked candidate shows “Unavailable” while an available baseline remains readable.

### Impact & Evidence · What supports this conclusion?

Pin scope, decision, required verdict and pending simulated review. Lead with matched required results from Validate, organized by case and exact SKU. Align no-transfer, candidate and signed candidate-minus-baseline differences for comparable quantities. Show unresolved demand, service, expiry and costs where supplied. Give exact fractions and minor-unit labels. Show unavailable if either arm for a delta is absent. Show registered exploratory findings in their own section with scope. Keep preliminary benchmarks in a separate table labeled with source, case, strategy, published granularity, limitations and held-out status. Never imply the benchmark table is independent verification of the active decision.

Choose full suite or one explicitly named challenge before requesting a verified summary or JSON. Check HTTP status and media type first, enforce 4,194,304 bytes on actual received bytes, await complete transport and validate the expected representation before exposing a download. Honor declared length when provided for identity-encoded bytes. Preserve canonical JSON as original bytes, never pretty-print and reserialize for download. Show the returned content_digest for JSON, scoped filename and exact verified summary text. A digest identifies payload content. Keep report disposition (rejected, incomplete, review required or required outcome) distinct from required verdict. Clear prior download links on scope or decision change.

**Accept** when full signature JSON and verified summaries download intact. The documented full development JSON exceeds the cap (5,541,117 bytes in Phase 6): label this limitation before export, handle HTTP 500 output_limit explicitly and offer a separate full-suite summary request. Explicit selection of a single challenge changes evidence scope and digest and still obeys the cap. Never silently narrow scope, truncate rows, splice packets or substitute a summary under a JSON filename.

## Reproducible judge walkthrough

1. Start the locked adapter and local Vite UI. Select signature from the live catalogue. Record revision, origin and snapshot hash. Inspect a donor lot and its physical units in Centre. Open Radar to identify authored demand, then follow its Planner link.
2. Compute the signature candidate and record its exact reference. Read the returned batch split and case arrivals aloud. Run independent validation. Select the delayed required case and trace a recipient day against no-transfer and each donor's incremental shortfall. Explain the returned outcome, including any residual shortage. Never script quantities or a passing verdict.
3. In Laboratory select the registered closed-route case, inspect the original blocked line if returned, then request the full suite. Contrast the required verdict with residual risks. Open Evidence, read the full verified summary and download complete signature JSON. Record scope and content digest. A repeat with the same reproducible reference and scope should yield identical canonical bytes or an explicit conflict/failure.
4. Switch to development and verify the signature decision disappears. In Radar request F03/S01, inspect coverage and base/stress timelines, then request the envelope toward F01 in Planner. Compare its units with dated physical lots. Optimize the fixed development scope, validate its own reference and inspect a required pair plus the registered receipt challenge. Use the returned statuses even if the run abstains or is incomplete.
5. Inspect development preliminary benchmark limitations and held-out unavailability. Request its full verified summary and identify the full JSON cap. Finish with the two profile-specific sources of demand and pending simulated review. No held-out run, clinical conclusion or real transfer occurs. Record local versions, profile/revision, scope, decision and evidence identifiers with the demo results.

## Proposed implementation checkpoints

Paths below are relative to a future frontend/ directory. Use one entry, one shell and one module per screen. Share components only when a second screen needs the same behavior. Keep test-only responses out of application builds. Controlled component tests may exercise negative contracts from the API schema. Successful end-to-end paths must use the real locked local backend.

| Gate | Minimal files or additions | Checks required for owner review |
| --- | --- | --- |
| 7.2 Toolchain and shell | package.json, package-lock.json, index.html, tsconfig.json, vite.config.ts, src/main.tsx, src/App.tsx and src/styles.css, shell test | Check available Node/npm against Vite engines, React/DOM and TS types, Tailwind/Vite integration, shadcn primitives' peers, Recharts peers, Vitest/Vite and Playwright/browser compatibility. Review direct/transitive licenses, lock diff and local browser availability. Pin tested versions and justify each primitive/test dependency. Verify clean locked install, typecheck, build, Vitest, proxy liveness, responsive nav/back/focus. No screen success placeholders. |
| 7.3 Contracts and lifecycle | src/api/{types,client}.ts, src/state/decision.ts and adjacent tests | Compare every request/reader to local OpenAPI and canonical export contracts. Test omitted selectors, rational/null handling, late replies, superseded solves, abort/timeout, busy retry, conflict resets and one heavy slot through body consumption. |
| 7.4 Command Centre | src/screens/CommandCentre.tsx and shared selector/table/status components as reused | Component checks for loading, empty page and scoped pagination. Loopback browser check profile switch, filters, inventory units and catalogue identities. |
| 7.5 Shortage Radar | src/screens/ShortageRadar.tsx, reusable dated chart/table and tests | Compare development projection to HTTP response, test absent series and accessible rows. Verify authored profile suppresses forecast. |
| 7.6 Continuity Planner | src/screens/ContinuityPlanner.tsx and tests | Verify envelope scope, actual batch arrivals, independent matched daily rows and distinct producer/verifier states. Test no-transfer, rejection, null reference and incomplete stages. |
| 7.7 Scenario Laboratory | src/screens/ScenarioLaboratory.tsx and tests | Test registered-only choices, fixed reference, blocked/stale absent arms and independent required status retention. Verify single and full suite sequentially. |
| 7.8 Impact & Evidence | src/screens/ImpactEvidence.tsx, shared client download handling and tests | Compare matched rows and benchmark caveats. Compare downloaded bytes to same-scope API bytes, validate exact summaries, cap, typed output_limit and interrupted download disposal. |
| 7.9 Integrated browser acceptance | playwright.config.ts and e2e/workflows.spec.ts | Execute both judge journeys against real local services, assert results against observed API bodies and references. Exercise deep links/refresh, keyboard-only use, narrow tables, chart equivalents, reduced motion and rapid profile switch during pending work. Treat service failure as failure or the explicit negative path. |
| 7.10 Review and closure | Targeted fixes in preceding files, docs/PROGRESS.md and checkpoint references | Repeat locked build, strict typecheck, component and real browser suites and backend regressions. Record actual versions, timings, results, limitations and accessibility review, demonstrate both profiles and reconcile files. Stop for owner technical and Git gates. |

### Theme acceptance within the existing gates

- **7.2 shell.** Test all four preferences, cold start, reload, invalid/blocked storage and live device changes. Delay app mounting and inspect the first rendered frame with a saved Dim or Dark choice on a light device. Verify the matching canvas and native controls are already visible in that palette when rendered. Check that only System follows device changes.
- **7.4–7.8 screens.** Exercise each screen in all three palettes. Tab to the header selector, change its value with the keyboard and continue to the primary action with focus visible. Check persistence across navigation and reload on each route. Check narrow layout at 320 px and 200% zoom. Inspect chart labels, markers, line patterns, tooltips and equivalent table values wherever charts appear. Verify measured text and graphical contrast against the thresholds above, including overlays and negative states.
- **7.9–7.10 integration and closure.** Use local Playwright screenshot comparisons for all five screens × three resolved themes at desktop and narrow widths. Pin browser, fonts and viewport, disable motion, use reproducible API inputs and mask only volatile fields such as runtime. Review differences in focus, labels, panels and chart series before accepting baselines. Exercise System with both emulated device schemes, switch scheme during a pending operation and confirm the decision lifecycle stays intact. Record results and unresolved visual defects at closure.

Each row requires separate authorization to start and review before advancing. CP 7.1 seeks approval for the screen journeys, hash navigation, local-only state, deadline policy and checkpoint sequence. Exact compatible dependency pins and browser binaries remain open until 7.2. Deployment topology and measured hosting capacity remain later-phase decisions. No frontend or integration test result is claimed here.
