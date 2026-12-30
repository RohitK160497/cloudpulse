# CloudPulse: cloud cost intelligence on real FOCUS billing data

**Status: in progress (Day 2 of 4).** Data profiled and modelled in dbt with 31 passing checks; anomaly detection and dashboard are next.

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

## What the data shows so far (Day 2)

From the dbt models, September 2024, effective (amortized) cost, credits excluded:

- **Dev costs 4.5× more than prod**: $1,395 tagged `dev` vs $311 tagged `prod`, out of $2,104 total spend.
- **31% of rows are untagged, but only 3.6% of spend is** ($75). The bigger gap is spend that is tagged but has no environment tag: $316, or 15%.
- **Compute is 75% of spend** ($1,579), and a single application accounts for $1,256 of it.
- **Promotional credits offset 57% of spend** (-$1,189 effective), which is why they are reported separately rather than netted into daily totals.

## Data model

| Layer | Model | What it does |
|---|---|---|
| Staging | `stg_focus__charges` | Converts the text `"NULL"` to real nulls, casts types, normalises values to FOCUS 1.0 spelling and adds data-quality flags. Keeps every row. |
| Intermediate | `int_charge_tags` | Parses the tag JSON and maps 8 raw key spellings and 7 environment spellings to standard values using two seed files. |
| Marts | `fct_daily_cost` | Daily cost by provider, account, service and charge category, with credits in their own cost type. |
| | `fct_cost_allocation` | Showback by environment and application, with an explicit Untagged bucket. |
| | `fct_hourly_cost` | Hourly spend for hourly-billed providers, the input to anomaly detection. |
| | `rpt_data_quality` | One row per data-quality check with rows and cost affected. |

**31 checks** run on every build, including:
- staging keeps all 100,000 rows
- no `"NULL"` text survives cleaning
- the daily mart reconciles to staging for both billed and effective cost
- every non-credit dollar lands in exactly one allocation bucket
- only the one known case of charges falling outside their billing period

## Run it

```bash
python -m venv .venv
.venv\Scripts\activate        # Windows
pip install -r requirements.txt
python scripts/load_raw.py     # loads raw.focus_charges into cloudpulse.duckdb
python scripts/profile_raw.py  # prints every count in docs/data_issues.md
cd transform
dbt build                      # seeds, models and 31 checks
```

## Roadmap

- [x] Day 1: load and profile real FOCUS data, document data issues
- [x] Day 2: dbt models and tests (cost by service and account, tag cleanup, allocation)
- [ ] Day 3: hourly anomaly detection, commitment coverage, savings recommendations
- [ ] Day 4: dashboard, write-up

## Data source and license

FOCUS sample data by the [FinOps Foundation](https://www.finops.org/insights/focus-sandbox/), licensed [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The data is anonymized; this project does not modify the raw file.
