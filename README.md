# CloudPulse: cloud cost intelligence on real FOCUS billing data

**Status: in progress (Day 1 of 4).** Data loaded and profiled; dbt models, anomaly detection and dashboard are next.

CloudPulse turns raw cloud billing data into answers a FinOps or finance team needs: where the money goes, which team owns it, what changed unexpectedly, and where to save.

It is built on the [FinOps Foundation FOCUS sample data](https://github.com/FinOps-Open-Cost-and-Usage-Spec/FOCUS-Sample-Data): 100,000 rows of anonymized real cloud billing from AWS and Oracle, plus Microsoft's published sample, all in the [FOCUS 1.0](https://focus.finops.org/) open billing standard.

## Why this project

At Dollar General I mapped Azure billing to the FOCUS standard and recommended it as the default for cloud-cost reporting. CloudPulse takes that further: a tested data model on real FOCUS data, cost allocation, anomaly detection and savings analysis.

## Data issues found (Day 1)

Before modelling anything I profiled the raw file and documented 12 issues, each with how it is handled. Highlights:

- Missing values stored as the text `"NULL"` in 30 of 44 columns
- AWS promotional credits of -$1,196 against $2,028 of usage, pushing 5 days below zero if they are not separated
- 37 Oracle charges from 30 September assigned to the October billing period, most likely a time-zone offset
- 31% of rows untagged, and tag keys spelled several ways (`env` vs `environment`, `" org"` with a leading space)

Full list: [docs/data_issues.md](docs/data_issues.md). Re-run the counts with `python scripts/profile_raw.py`.

## Run it

```bash
python -m venv .venv
.venv\Scripts\activate        # Windows
pip install -r requirements.txt
python scripts/load_raw.py     # loads raw.focus_charges into cloudpulse.duckdb
python scripts/profile_raw.py  # prints every count in docs/data_issues.md
```

## Roadmap

- [x] Day 1: load and profile real FOCUS data, document data issues
- [ ] Day 2: dbt models and tests (cost by service and account, tag cleanup, allocation)
- [ ] Day 3: hourly anomaly detection, commitment coverage, savings recommendations
- [ ] Day 4: dashboard, write-up

## Data source and license

FOCUS sample data by the [FinOps Foundation](https://www.finops.org/insights/focus-sandbox/), licensed [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The data is anonymized; this project does not modify the raw file.
