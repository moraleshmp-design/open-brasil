# Open BRASIL

Open-source tools for emergency departments to score, audit and own the risk
models they use, starting from the **BRASIL score**: a transparent
seven-variable points score for in-hospital mortality in adult emergency
patients.

> Status: early prototype. This repository holds a reference implementation of
> the published score and the first piece of a local audit kit. It is not a
> medical device and it is not cleared for clinical use.

## The BRASIL score

BRASIL (Brazilian Risk Assessment Severity Index and Length of stay) was
derived in a retrospective cohort of 50,709 adults admitted through the
emergency departments of 12 hospitals in southern and southeastern Brazil
(2019–2020). It uses seven variables available at arrival:

age · sex · respiratory rate · heart rate · oxygen saturation · blood pressure · body temperature

Published risk bands: **green (low) up to 3**, **yellow (moderate) up to 7**, **red (high) above 7** points.
In-hospital mortality in the derivation cohort: 2,376 of 50,709 (4.7%).
Reported discrimination: AUC 0.743 (95% CI 0.726–0.761), versus 0.697 for NEWS2.

Reference: Negreiros PHR, Hilgert MR, Guerra B, de Carvalho M, Morales HMP,
Marques GL. *The Brazilian risk assessment severity index score: a novel tool
for predicting in-hospital mortality in emergency departments.* World J Emerg
Med 2026;17(2):154–161. https://doi.org/10.5847/wjem.j.1920-8642.2026.036

## What is here

| File | What it does |
| --- | --- |
| `brasil_score.py` | Scores patients from a CSV, returns points per variable, total and risk band |
| `points_table.json` | Ranges and points from Table 3 of the article |
| `audit()` in `brasil_score.py` | Mortality and AUC overall and by subgroup (age group, sex, site, arrival route) |
| `tests/` | Unit tests, including checks against the published table |

The point values are kept in a separate table, copied from Table 3 of the
article (maximum 8.3 points; male sex 0.3 and temperature 32.0–35.0 °C 0.2
are fractional). Figure 1 of the article shows slightly different cut-offs
(age 65–100, heart rate 90–130 and 131–150, temperature 37–39 °C, SpO2 <97%);
this table follows Table 3, the regression output. Values outside the
published ranges are flagged for clinical review, not scored.

## Use

```
python3 brasil_score.py --table points_table.json --input patients.csv --output scored.csv --audit-by sex age_group
python3 tests/test_brasil_score.py
```

`patients.csv` needs the columns `age, sex, respiratory_rate, heart_rate,
oxygen_saturation, systolic_bp, temperature`; add `outcome` (1 = in-hospital
death, 0 = alive) to run the audit. Data stay on your own computer.

## Local validation comes first

A score built in one population can perform worse in another. Before any
clinical use, each emergency department should check the score on its own
retrospective data (discrimination, calibration and subgroup performance),
then run it in shadow mode, with clinicians always deciding. The audit
function here is the first step of that process.

## Roadmap

1. Published points table and reference implementation (this release)
2. Local audit kit: calibration, subgroup report, drift over time
3. A shared open machine-learning model that each site recalibrates and
   compares against the BRASIL score before switching it on
4. Open adoption playbook for municipalities and regulators

## License

MIT. See `LICENSE`.
