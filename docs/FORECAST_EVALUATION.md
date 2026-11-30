# CP 3.5 forecast evaluation

## Historical monthly consumption

The project owner manually ran the historical evaluator on the original Dryad ZIP and supplied the verified aggregate results below. This checkpoint independently exercised the CLI on synthetic archives only. To rerun from the repository root with the owner's column mappings:

```sh
backend/.venv/bin/python backend/scripts/evaluate_historical.py datasets/raw/sierra-leone/S2.csv.zip \
  --facility hf_pk --sku productID --month date --consumption consumption --stockout stockout
```

The CSV date field accepts US `M/D/YY` and `M/D/YYYY`. Two-digit years follow the CP 2.3 `%y` convention: 00–68 map to 2000–2068 and 69–99 map to 1969–1999. The day must be 1. Month and day may be zero-padded. An unsupported or invalid date stops scoring. The CLI reads the compressed archive into memory once and hashes the same bytes it evaluates. The CLI accepts one data member named `S2_Dhis2Data.csv` or `S2.csv` and ignores members inside `__MACOSX` directories.

Across 36 products, 457,225 records were accounted for. Excluding 61,956 flagged targets left 395,269 eligible targets. Both forecasts scored 129,896 of these (32.86%). The other 265,373 had insufficient evidence under the paired rule, which requires three consecutive preceding unflagged months for the same facility and product.

| Owner-reported measure | Previous month | Trailing three-month mean |
| --- | ---: | ---: |
| Mean per-product WAPE | 75.28% | 72.66% |
| Products with negative signed bias (forecast below recorded consumption on average) | 21/36 | 24/36 |

The three-month mean improved MAE and WAPE for 28 of 36 products and RMSE for 26 of 36. The WAPE summary gives each product equal weight. The comparison describes only the scored subset. Gaps, flagged history and warm-up months can affect which targets qualify. Reporting lag and the interpretation of the stockout flag remain unverified. Monthly recorded consumption can understate latent demand and provides no daily timing or donor-continuity evidence.

## Synthetic demand coverage

The published development fixture (`datasets/synthetic/development.json`, seed 1000) supplies a single forecast origin, 2026-12-01. All 240 facility–SKU pairs had sufficient pre-origin history. For each pair, the default `rolling-mean-v1` estimator used only prior consumption, with a 28-day initial window and a 14-observation minimum. Each daily operational quantity is the ceiling of the usable-history mean times 1.00 (base) or 1.30 (assumed stress). Both forecasts were compared with the same seven published demand targets for December 1–7, without scenario overlays.

A day is covered when its forecast equals or exceeds that day's target. A week is covered when the sum of the seven forecasts equals or exceeds the sum of targets **at the same facility for the same SKU**. Surplus on one day can offset a deficit on another in the weekly measure. Each SKU has 84 facility-days and 12 facility-weeks. Excess is the positive amount by which demand exceeds the forecast at the indicated horizon. Total and maximum excess are in synthetic tablets of the named SKU.

Base covered 605/1,680 days (36.0%) and 42/240 weeks (17.5%). Stress covered 1,090/1,680 days (64.9%) and 171/240 weeks (71.3%). These are descriptive frequencies from one authored development fixture. The 1.30 multiplier is a fixed scenario assumption. These results provide no probability calibration or held-out performance estimate.

### Base forecast

| SKU | Daily covered | Daily exceedances | Daily excess, total / max | Weeks covered | Week exceedances | Weekly excess, total / max |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| S01 | 0/84 (0.0%) | 84 | 224 / 4 | 0/12 (0.0%) | 12 | 224 / 28 |
| S02 | 0/84 (0.0%) | 84 | 238 / 4 | 0/12 (0.0%) | 12 | 238 / 28 |
| S03 | 0/84 (0.0%) | 84 | 196 / 4 | 0/12 (0.0%) | 12 | 196 / 28 |
| S04 | 32/84 (38.1%) | 52 | 147 / 6 | 2/12 (16.7%) | 10 | 103 / 19 |
| S05 | 37/84 (44.0%) | 47 | 113 / 5 | 2/12 (16.7%) | 10 | 81 / 22 |
| S06 | 38/84 (45.2%) | 46 | 155 / 5 | 4/12 (33.3%) | 8 | 117 / 21 |
| S07 | 37/84 (44.0%) | 47 | 139 / 6 | 3/12 (25.0%) | 9 | 95 / 16 |
| S08 | 38/84 (45.2%) | 46 | 138 / 5 | 2/12 (16.7%) | 10 | 106 / 21 |
| S09 | 31/84 (36.9%) | 53 | 175 / 6 | 2/12 (16.7%) | 10 | 137 / 32 |
| S10 | 34/84 (40.5%) | 50 | 147 / 6 | 2/12 (16.7%) | 10 | 115 / 19 |
| S11 | 34/84 (40.5%) | 50 | 142 / 5 | 1/12 (8.3%) | 11 | 102 / 23 |
| S12 | 33/84 (39.3%) | 51 | 144 / 6 | 3/12 (25.0%) | 9 | 117 / 21 |
| S13 | 36/84 (42.9%) | 48 | 141 / 6 | 4/12 (33.3%) | 8 | 110 / 24 |
| S14 | 46/84 (54.8%) | 38 | 94 / 5 | 6/12 (50.0%) | 6 | 48 / 16 |
| S15 | 34/84 (40.5%) | 50 | 161 / 6 | 1/12 (8.3%) | 11 | 126 / 23 |
| S16 | 31/84 (36.9%) | 53 | 162 / 5 | 1/12 (8.3%) | 11 | 132 / 21 |
| S17 | 37/84 (44.0%) | 47 | 133 / 5 | 2/12 (16.7%) | 10 | 87 / 22 |
| S18 | 33/84 (39.3%) | 51 | 121 / 6 | 3/12 (25.0%) | 9 | 84 / 19 |
| S19 | 41/84 (48.8%) | 43 | 135 / 6 | 3/12 (25.0%) | 9 | 99 / 27 |
| S20 | 33/84 (39.3%) | 51 | 167 / 6 | 1/12 (8.3%) | 11 | 132 / 26 |

### Stress forecast

| SKU | Daily covered | Daily exceedances | Daily excess, total / max | Weeks covered | Week exceedances | Weekly excess, total / max |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| S01 | 42/84 (50.0%) | 42 | 63 / 2 | 6/12 (50.0%) | 6 | 63 / 14 |
| S02 | 35/84 (41.7%) | 49 | 70 / 2 | 5/12 (41.7%) | 7 | 70 / 14 |
| S03 | 42/84 (50.0%) | 42 | 56 / 2 | 6/12 (50.0%) | 6 | 56 / 14 |
| S04 | 64/84 (76.2%) | 20 | 40 / 4 | 11/12 (91.7%) | 1 | 5 / 5 |
| S05 | 64/84 (76.2%) | 20 | 37 / 3 | 10/12 (83.3%) | 2 | 12 / 8 |
| S06 | 53/84 (63.1%) | 31 | 61 / 4 | 8/12 (66.7%) | 4 | 26 / 12 |
| S07 | 57/84 (67.9%) | 27 | 60 / 4 | 9/12 (75.0%) | 3 | 11 / 9 |
| S08 | 57/84 (67.9%) | 27 | 50 / 3 | 9/12 (75.0%) | 3 | 11 / 7 |
| S09 | 50/84 (59.5%) | 34 | 82 / 4 | 7/12 (58.3%) | 5 | 46 / 18 |
| S10 | 51/84 (60.7%) | 33 | 61 / 5 | 10/12 (83.3%) | 2 | 16 / 11 |
| S11 | 58/84 (69.0%) | 26 | 47 / 3 | 10/12 (83.3%) | 2 | 14 / 9 |
| S12 | 57/84 (67.9%) | 27 | 53 / 4 | 7/12 (58.3%) | 5 | 22 / 7 |
| S13 | 55/84 (65.5%) | 29 | 67 / 5 | 9/12 (75.0%) | 3 | 37 / 17 |
| S14 | 67/84 (79.8%) | 17 | 24 / 3 | 10/12 (83.3%) | 2 | 3 / 2 |
| S15 | 54/84 (64.3%) | 30 | 64 / 4 | 9/12 (75.0%) | 3 | 19 / 9 |
| S16 | 56/84 (66.7%) | 28 | 59 / 3 | 9/12 (75.0%) | 3 | 10 / 7 |
| S17 | 57/84 (67.9%) | 27 | 47 / 3 | 11/12 (91.7%) | 1 | 8 / 8 |
| S18 | 62/84 (73.8%) | 22 | 41 / 4 | 10/12 (83.3%) | 2 | 14 / 12 |
| S19 | 59/84 (70.2%) | 25 | 60 / 4 | 7/12 (58.3%) | 5 | 32 / 13 |
| S20 | 50/84 (59.5%) | 34 | 85 / 5 | 8/12 (66.7%) | 4 | 42 / 19 |

