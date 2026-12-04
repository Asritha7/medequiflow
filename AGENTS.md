# MedEquiFlow engineering rules

Mission: improve modeled essential medicine continuity through equitable, donor-risk-aware redistribution. Tagline: Every medicine. Every community. Every tomorrow.

- Read docs/PRODUCT_SPEC.md and docs/PROGRESS.md before implementing an authorized milestone. Inspect only relevant code.
- Phase 1 specification and ContinuityProof refinement approved. Phases 2–6 are closed. CP 6.1 through CP 6.5 are approved. CP 6.6 received final technical approval and Phase 6 merged through PR #5 at 17c7af2. CP 7.1–7.9 are approved, including owner visual acceptance in Light, Dim and Dark. CP 7.10 and Phase 7 have final owner technical approval. Phase 7 closed through PR #6 at f9e4c23. CP 8.1–8.5 are approved. CP 8.6 and Phase 8 have final owner technical approval. Phase 8 technical work is complete and the Git merge is pending. Phase 9 requires separate authorization. Do not skip checkpoint gates.
- No additional spending, paid APIs, credits, infrastructure, or billing changes. Local development first; zero mandatory runtime LLM calls.
- Planned stack: Python 3.12, uv, FastAPI, Pydantic, NumPy, OR-Tools CP-SAT, React/TypeScript/Vite, Tailwind/shadcn, Recharts, pytest, Vitest, Playwright, GitHub Actions; SQLite local only as needed, Docker for release. Pin dependencies after compatibility checks. Justify additions.
- Synthetic or authorized non-sensitive data only; no employer data, patient records, clinical advice, substitutions, controlled or temperature-sensitive products, real dispatch or live hospital integrations.
- ContinuityProof is the signature feature: quantify transfer-induced donor shortfall versus no-transfer replay under matched scenarios, show dynamic transferable stock, equity and reproducible evidence. No absolute safety or formal proof claims.
- Exact SKU and batch tracking, independent validation, donor protection, expiry and route checks; fail closed on missing or invalid inputs. Approval is simulated only.
- Keep hard constraints distinct from optimization objectives. Never fabricate test, benchmark, solver, or healthcare outcomes. Label simulated data and risks. Do not call this production-ready or claim regulatory compliance.
- Write focused regression and invariant checks. Keep deterministic seeds, explicit units, dates and model versions. Preserve held-out evaluation scenarios.
- Keep main working. No commit, push, merge, deployment, external data download, or account/billing changes without authorization. Use targeted diffs; never reveal secrets.
- Report changed files, actual checks, limitations and next gate concisely. Update PROGRESS.md; stop at the authorized milestone.
