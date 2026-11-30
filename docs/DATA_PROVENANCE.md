# MedEquiFlow — Data Provenance

## Source

Chung et al. (2026).
Data from: Improving access to essential medicines
via decision-aware machine learning. Dryad.

DOI: https://doi.org/10.5061/dryad.h9w0vt4tw

Research paper:
https://www.nature.com/articles/s41586-026-10433-7

Licence: CC0 under Dryad publication policy.
https://datadryad.org/publication_policy

## Verified structural audit

- Facility records: 1280
- Facilities represented in S2: 1091
- Districts: 16
- Products: 36
- Historical records: 457225
- Duplicate facility IDs: 0
- Duplicate facility-product-date keys: 0
- Unmatched facility references: 0
- Malformed rows: 0
- Missing values detected: 0
- Negative or invalid audited quantities: 0
- Stockout flag 0: 395269 records
- Stockout flag 1: 61956 records
- Median observations per series: 14

## Chronological audit

- Earliest parsed date: 2019-10-01
- Latest parsed date: 2023-11-01
- Distinct dates: 50
- Distinct calendar months: 50
- Missing months at dataset level: 0
- Dates on first day of month: 50
- Zero consumption with stockout flag 0: 52336
- Zero consumption with stockout flag 1: 710

## Approved usage

- Historical consumption analysis.
- Monthly forecasting evaluation.
- Data quality and stockout research.
- Aggregate research statistics.

## Restrictions and limitations

- Raw files remain local and excluded from Git.
- No real facility identifiers or coordinates in the public demo.
- No raw records sent to AI services.
- Monthly observations are not observed daily demand.
- Missing periods must not be treated as zero demand.
- Stockouts can censor observed consumption.
- Stockout field semantics require further validation.
- Exclude normAvg and normStd from forecast inputs
  unless their temporal provenance is established.
- Use chronological evaluation splits.
- Batch expiry, daily demand, transport and transfer
  scenarios are explicitly synthetic.
- No claims of validated real-world patient outcomes.

## File fingerprints (SHA-256)

- README.md: 1d2e711a5ff5cb926c95063e8cb4ff49c8bc1fe7c68e1305a8133d25d7ed3026

- S1.csv: c241ad9af470b5e89e9c9ece06dd9a4aed4a50652df731358b6167b3ba205637

- S2.csv.zip: 0de3e685007288d12cc0b3d8e02f8fe3b090928c4c1cd208c87c498739109236
