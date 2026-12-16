# MedEquiFlow live demonstration

A facility has enough medicine for today, but a shipment from its usual source will arrive too late. Another facility has the exact medicine in stock. **Can a planner cover the recipient’s shortage without moving that shortage to the donor?** Follow one batch decision through the five screens, then keep the decision fixed and change the world around it.

## Before the audience arrives

- Use the approved Linux ARM64 local release, one vCPU and 1 GiB RAM. From the repository root run `bash scripts/local-release.sh health`. Expect status ok, API v1 and synthetic true. Open [the local application](http://127.0.0.1:5173/) in a clean browser window.
- Confirm the container `medequiflow-local` has release label cp9.6 and exposes 8000 only at 127.0.0.1:5173. Check its image identity against the [approved release identities](DEPLOYMENT_SPEC.md). The capture used index `sha256:004a97b6c03546b74b7352182d5e74a1fcfb72fa8faaf8c4839ec186759e969f` and ARM64 runnable manifest `sha256:04076a35acff1a12be57f49ff2106c5e79f2cf0a2d6848e9189097cd463f3eaa`.
- Check **Synthetic data**, **API reachable**, selected profile and origin December 1, 2026. Keep the profile fixed through each export. Leave time for the verification request to finish. Simulated review stays pending.
- If the managed container is stopped, use `bash scripts/local-release.sh start` then `bash scripts/local-release.sh health`. If the image is missing, first run `bash scripts/local-release.sh restore artifacts/phase9/cp98/platform.tar` with the verified owner-held archive. If a running promotion needs rollback, use `bash scripts/local-release.sh rollback`. If identity or health cannot be confirmed, present the indexed stills as recorded local evidence. Shut down after use with `bash scripts/local-release.sh stop`. [Recovery prerequisites](DEPLOYMENT_SPEC.md)

## Core journey · suggested four minutes

Use Signature for the core. Follow the bold controls in order. Allow another five minutes for Development and the detailed checks below. Both timings are internal rehearsal recommendations. The published challenge requires public source history, a Codex Evidence Pack and a live URL or runnable release. Exact cutoff and form-specific fields remain open. [Requirements investigation](COMPETITION_REQUIREMENTS.md)

| Screen | Action | Speaker narration |
| --- | --- | --- |
| Command Centre | Choose **signature · cp6.2-v1** under **Synthetic profile**. Filter **Facility → F03**, **Medicine → S01**. Expand batch F03-S01-0 and choose **Open Shortage Radar**. | “These 500 tablets are physical opening stock. F04 has 700 and F02 starts with 120. To know what can leave, we need the donor’s demand and the recipient’s arrival date.” |
| Shortage Radar | Read **Signature uses authored demand**. Choose **Open Continuity Planner →**. | “This deliberately small example has a known demand schedule. F02 needs 40 tablets a day for seven days. Its opening stock covers three days.” |
| Continuity Planner | Choose **Generate candidate** once. Inspect **Proposed movement** and the shipment table. Expand the decision reference. Choose **Check this decision**. In **Required case**, compare **base** and **delayed**, SKU **S01**. | “On December 1, F03 sends 40 from F03-S01-0 and F04 sends 120 from F04-S01-0 to F02. The first lot arrives December 2. The larger lot arrives December 4, or December 5 if delayed. In each required case empty dispatch leaves 160 tablets unmet. With both shipments the recipient has zero unmet.” |
| Scenario Laboratory | Choose **Examine residual risk**, select **Combined disruption**, then **Run simulation**. Inspect the baseline and candidate totals and the dated recipient chart. | “We keep the two shipment lines. Combined disruption leaves 230 tablets unmet with empty dispatch and 90 with the plan. The transfer still helps, but the shortage remains.” |
| Impact & Evidence | Choose **Open Impact & Evidence for this scope**. Set **Report scope → Full registered suite**. Choose **Prepare numerical summary**, then **Download text**. Choose **Prepare canonical JSON**, then **Download JSON**. | “Required checks passed. The full packet retains the risk findings and pending simulated review. Its digest lets another reviewer check the same content.” |

**Optional Signature checks.** In Planner’s delayed case, select F03 then F04 under **Donor facility**, then inspect F02’s recipient ledger. Across required cases, incremental donor unmet and peak incremental donor reserve shortfall are both zero. In Laboratory run **Route closure** to see the F04 → F02 line blocked: batch F04-S01-0, 120 tablets, baseline 160 unmet, candidate unavailable. Run **Stale inventory** to see rejection with both arms unavailable. Select the full report scope explicitly after any single challenge. Missing candidate evidence provides no numerical estimate.

## Extended journey · Development

1. **Command Centre.** Navigate to Command Centre and choose **development · cp6.2-v1**. Select F03/S01, expand F03-S01-0 (90 tablets), and follow **Open Shortage Radar**. “A new profile starts a new decision. This time the loads come from history.”
2. **Shortage Radar.** Choose **Run forecast**. Read **Historical evidence** and expand **Daily forecast and inventory table**. November 3–30 supplies 201 observed tablets in 28 days, with zero missing or stockout-censored days. The mean is 201/28 tablets/day. Rounded base demand is 8/day and assumed stress is 10/day. F03 opens with 146 S01 tablets across both lots. The base day-one usable close is 138, and the projected donor stock remains above its 15-tablet reserve throughout the week. “The chart makes the donor buffer visible before dispatch.”
3. **Continuity Planner.** Choose **Open Continuity Planner for F03**, expand **Opening stock and route envelope**, select **Envelope destination → F01**, then **Assess route envelope**. The modeled S01 maximum is 61 tablets. Choose **Generate candidate**, inspect the reference, then **Check this decision**. The plan sends 33 S01 tablets from F03-S01-1 to F01 (December 2) and 24 S19 tablets from F03-S19-1 to F12 (December 4). In **stress**, S01 shows 33 versus 0 unmet. Across all scoped SKUs the report shows 22 versus 0 in base and 57 versus 0 in stress. “The maximum for one route and the actual joint allocation answer different questions.”
4. **Scenario Laboratory.** Follow **Examine residual risk**, select **Receipt delay**, then **Run simulation**. Read 43 baseline versus 21 candidate unmet tablets across scoped SKUs. “Even with the fixed transfers, a late receipt leaves demand unserved.”
5. **Impact & Evidence.** Follow **Open Impact & Evidence for this scope**. Change **Report scope** from receipt to **Full registered suite**. Choose **Prepare numerical summary** first. Then choose **Prepare canonical JSON**. The full JSON returns HTTP 500 with `output_limit`. Use the retained **Download text** link for the verified 1,453-byte full-suite summary. “This download preserves the requested scope. The format and delivery limit are visible.” Use the [scientific brief](SCIENTIFIC_BRIEF.md) for held-out population estimates. The two live profiles illustrate individual decisions.

## Release evidence and screenshot inventory

Each reference consists of the profile, revision `cp6.2-v1` and full decision digest. Browser requests for validation, simulation and reports carried the exact reference returned by that profile’s optimize request.

| Profile | Decision digest | Export check |
| --- | --- | --- |
| Signature | `f3f6f960b4681e8485fa96f605e231e009740d994a5f0f97dc480179152f5823` | Summary 1,433 bytes. Canonical JSON payload SHA-256 `69928c5df9cb0ba032a527337a5350ccebbfe32a94a443e0d977f1d358f3c316`. Download SHA-256 `630da3a939591fdee4b30c1684df1f1424f799e5506da84705eded0b624d85de`. |
| Development | `027a6da05d7e70841ade0fb5607db0dfa5f5dab4c49dc26a66e65b2de8912f8a` | Retained text downloaded after the JSON limit matched the verified summary response byte for byte. |

Original screenshots reside under `artifacts/phase10/cp105/` on the capture machine. Desktop is 1440 × 1000 CSS pixels and mobile is 390 × 900, both at device scale 1. Mobile shows the responsive browser layout. These are unedited viewport captures. For standalone detail slides, retain the caption “Synthetic local demonstration · human review pending.”

| Filename | Profile | Theme / viewport | Demonstrated outcome and presentation use |
| --- | --- | --- | --- |
| 01-opening.png | Signature | Light / desktop | Filtered dated lot and 500 physical tablets. Introduce the planning decision. |
| 02-mobile-opening.png | Signature | Light / mobile | Synthetic profile, catalogue status and inventory controls. Introduce responsive navigation. |
| 03-shipments.png | Signature | Dim / desktop | Proposed two-donor shipment diagram and arrival table. Explain timing before discussing validation. |
| 04-assessment.png | Signature | Dim / desktop | Independent delayed-case comparison, donor reserve and recipient arrivals. Establish the required outcome. |
| 05-residual.png | Signature | Dark / desktop | Combined case, 230 versus 90 and daily recipient chart. Show the residual shortage. |
| 06-blocked.png | Signature | Dark / desktop | Closure blocks 120 tablets. Explain the unavailable candidate arm. |
| 07-stale.png | Signature | Dark / desktop | Stale input rejected with both arms unavailable. Show the evidence boundary. |
| 08-forecast.png | Development | Dim / desktop | Closing inventory trajectories and history coverage. Explain forecast assumptions. |
| 09-mobile-forecast.png | Development | Dim / mobile | Responsive forecast chart and observed-day counts. Show small-screen readability. |
| 10-receipt.png | Development | Dark / desktop | Late receipt, 43 versus 21. Illustrate unresolved demand in the larger network. |
| 11-canonical.png | Signature | Light / desktop | Verified JSON, payload digest, simulated review and numerical summary. Close the core journey. |
| 12-summary-recovery.png | Development | Light / desktop | Full-suite limit and retained text download. Demonstrate honest delivery failure and recovery. |
