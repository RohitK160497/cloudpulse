# CloudPulse: cloud cost intelligence on real FOCUS billing data

**[Open the live dashboard](https://cloudpulse-fazzfu9b2vh2sslnxs29ad.streamlit.app/)**

Data profiled and modelled in dbt with 42 passing checks, cost anomalies detected and tested with planted spikes, a savings list computed from the data, and an interactive Streamlit dashboard.

CloudPulse turns raw cloud billing data into answers a FinOps or finance team needs: where the money goes, which team owns it, what changed unexpectedly, and where to save.

It is built on the [FinOps Foundation FOCUS sample data](https://github.com/FinOps-Open-Cost-and-Usage-Spec/FOCUS-Sample-Data): 100,000 rows of anonymized real cloud billing from AWS and Oracle, plus Microsoft's published sample, all in the [FOCUS 1.0](https://focus.finops.org/) open billing standard.

## Why this project

At Dollar General I mapped Azure billing to the FOCUS standard and recommended it as the default for cloud-cost reporting. CloudPulse takes that further: a tested data model on real FOCUS data, cost allocation, anomaly detection and savings analysis.

## Data issues found

Before modelling anything I profiled the raw file and documented 12 issues, each with how it is handled. A 13th turned up on Day 3. Highlights:

- Missing values stored as the text `"NULL"` in 30 of 44 columns
- AWS promotional credits of -$1,196 against $2,028 of usage, pushing 5 days below zero if they are not separated
- 37 Oracle charges from 30 September assigned to the October billing period, most likely a time-zone offset
- 31% of rows untagged, and tag keys spelled several ways (`env` vs `environment`, `" org"` with a leading space)

Full list: [docs/data_issues.md](docs/data_issues.md). Re-run the counts with `python scripts/profile_raw.py`.

## What the data shows

September 2024, **billed cost** (see [why not effective cost](#a-finding-that-changed-the-numbers)), credits excluded unless stated. Total spend: $2,623.

- **Dev costs 3.5× more than prod**: $1,671 tagged `dev` vs $473 tagged `prod`.
- **Dev compute runs around the clock.** 63% of its cost ($966 of $1,523) falls outside weekday business hours, almost exactly the 64% of the week those hours make up. Scheduling it off is the largest savings opportunity, as an upper bound.
- **18% of spend has no owner**: $165 untagged plus $308 tagged without an environment.
- **Compute is 71% of spend** ($1,858), and one application accounts for $1,375 of it.
- **17 cost anomalies** in total AWS hourly spend, $178 above baseline. The largest: $31.80 in one hour on 26 September against a $5.56 baseline.
- **Promotional credits offset 46% of spend** (-$1,196), which is why they are reported separately rather than netted into daily totals.
- **Only 2.2% of AWS compute** is covered by Savings Plans or Reservations.

## Savings and action list

From `rpt_savings_opportunities`. Each row has a method column so the assumption can be challenged.

| # | Action | Amount | What the amount is |
|---|---|---|---|
| 1 | Schedule dev compute off outside weekday 8:00-20:00 UTC | $966 / month | Savings estimate, upper bound |
| 2 | Investigate the 27 cost anomalies (AWS and Oracle) | $199 | Spend above baseline, not yet proven waste |
| 3 | Fix tagging so all spend can be allocated | $473 | Spend no team owns, not a saving |
| 4 | Review 164 Oracle charges billed above list price | $53 | Possible overcharge |
| 5 | Evaluate commitment coverage for AWS compute | none | No estimate: the discount rate can't be measured in this data |

## Anomaly detection, and how well it works

Each hour of spend is compared with the previous 72 hours of the same series (per provider and service category, plus a total). An hour is flagged when it is more than 3 standard deviations above that baseline **and** at least $1 above it. A rolling baseline matters here because AWS spend grew about 6× during the month (from an average of $22 a day in the first week to $127 in the last): a fixed threshold would flag most late-September hours.

To check it, `scripts/check_anomaly_detector.py` first confirms that an independent pandas version flags exactly the same hours as the dbt model (0 disagreements), then plants spikes of known size into the real AWS hourly series, one at a time, 300 times per size:

| Spike added to one hour | Caught |
|---|---|
| $2 | 6% |
| $5 | 40% |
| $10 | 77% |
| $20 | 99.7% |

For context, AWS spend averages $2.82 an hour. The detector reliably catches spikes of several times a normal hour and misses small ones. On the unmodified data it flags 2.8% of hours. A lower threshold would catch more small spikes at the cost of more false alarms; there are no labelled anomalies in this data to tune against, so the threshold is a documented choice, not an optimised one.

## A finding that changed the numbers

On Day 3, checking the inputs to anomaly detection showed that **AWS `EffectiveCost` is zero on 61,246 of 62,064 AWS usage rows that have a billed cost**, and the rest are whole dollars. It is almost certainly a side effect of anonymization. The Day 2 findings had been computed on effective cost, so they were recomputed on billed cost. The story held, but the numbers moved: dev vs prod went from 4.5× to 3.5×, and the untagged share of spend from 3.6% to 6.3%. This is issue 13 in [docs/data_issues.md](docs/data_issues.md).

## Dashboard

An interactive Streamlit app with five tabs: daily spend by service, spend by owner (environment tag), hourly anomalies with the baseline band and an incident list, the savings list, and data health. A provider filter applies across spend and ownership.

It reads small Parquet exports of the dbt marts (`app/data`), so it can be hosted for free without dbt or a database.

## Data model

| Layer | Model | What it does |
|---|---|---|
| Staging | `stg_focus__charges` | Converts the text `"NULL"` to real nulls, casts types, normalises values to FOCUS 1.0 spelling and adds data-quality flags. Keeps every row. |
| Intermediate | `int_charge_tags` | Parses the tag JSON and maps raw key and value spellings to standard values using two seed files. |
| Marts | `fct_daily_cost` | Daily cost by provider, account, service and charge category, with credits in their own cost type. |
| | `fct_cost_allocation` | Showback by environment and application, with an explicit Untagged bucket. |
| | `fct_hourly_cost` | Hourly spend for hourly-billed providers, the input to anomaly detection. |
| | `rpt_data_quality` | One row per data-quality check with rows and billed cost affected. |
| Intermediate | `int_hourly_cost_series` | Gap-free hourly series (720 hours) per provider and service, with an All services total. |
| Marts | `fct_cost_anomalies` | Every hour with its rolling baseline, z-score and anomaly flag. |
| | `fct_anomaly_incidents` | Consecutive anomalous hours grouped into incidents for triage. |
| | `rpt_savings_opportunities` | Prioritised action list with the method behind each number. |

**42 checks** run on every build, including:
- staging keeps all 100,000 rows
- no `"NULL"` text survives cleaning
- the daily mart reconciles to staging for both billed and effective cost
- every non-credit dollar lands in exactly one allocation bucket
- only the one known case of charges falling outside their billing period
- every hourly series has exactly 720 hours, and filling gaps does not change the total
- incidents account for every anomalous hour exactly once

## Run it

```bash
python -m venv .venv
.venv\Scripts\activate        # Windows
pip install -r requirements.txt -r app/requirements.txt
python scripts/load_raw.py     # loads raw.focus_charges into cloudpulse.duckdb
python scripts/profile_raw.py  # prints every count in docs/data_issues.md
cd transform
dbt build                      # seeds, models and 42 checks
cd ..
python scripts/check_anomaly_detector.py   # planted-spike test
python scripts/export_marts.py             # refresh the dashboard data
streamlit run app/streamlit_app.py         # open the dashboard locally
```

## Roadmap

- [x] Day 1: load and profile real FOCUS data, document data issues
- [x] Day 2: dbt models and tests (cost by service and account, tag cleanup, allocation)
- [x] Day 3: hourly anomaly detection, commitment coverage, savings recommendations
- [x] Day 4: Streamlit dashboard, write-up

## Data source and license

FOCUS sample data by the [FinOps Foundation](https://www.finops.org/insights/focus-sandbox/), licensed [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The data is anonymized; this project does not modify the raw file.
