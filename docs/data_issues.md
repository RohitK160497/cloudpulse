# Data issues found in the FOCUS sample

13 issues. Issues 1-12 were found by profiling on Day 1; issue 13 was found on Day 3 while checking the anomaly inputs.

Profiled before any modelling. Source: `data/raw/focus_sample_100000.csv.gz`, 100,000 rows, 44 FOCUS 1.0 columns, charges from September 2024.
Every count below comes from `scripts/profile_raw.py` and can be re-run.

| # | Issue | Rows affected | How it is handled |
|---|---|---|---|
| 1 | Missing values stored as the text `"NULL"` instead of being empty. Affects 30 of 44 columns, including `Tags` (31,342), `ResourceId` (8,453) and the commitment-discount columns. | 30 columns | Staging converts `'NULL'` to a real null before any cast. A test checks that no `'NULL'` text survives. |
| 2 | The same value in different cases: `ChargeCategory` has `usage` (2 rows) next to `Usage`; `PricingCategory` has `standard` (2); `ChargeFrequency` has `Usage-based` (683, all Oracle) next to `Usage-Based`. | 687 | Normalised to the FOCUS spelling in staging. An accepted-values test enforces the spec list. |
| 3 | AWS Open Source Promotional Credits total **-$1,196** against **$2,028** of AWS usage. Mixed into daily totals, they push 5 September days below zero. | 282 | Credits are kept but separated: every mart reports usage cost, credits and net cost as separate measures, so a credit never hides spend. |
| 4 | `EffectiveCost` is higher than `BilledCost` on 867 rows (AWS 708, Oracle 146, Microsoft 13). This is expected under amortization (upfront commitment fees are spread across usage), but it means the two measures can't be swapped. | 867 | Both measures are kept. See issue 13 for why **BilledCost** became the primary measure. |
| 5 | `BilledCost` is above `ListCost` on 187 rows, i.e. paying more than list price (Oracle 164, AWS 22, Microsoft 1). Total excess: $53. | 187 | Flagged in a data-quality model rather than dropped; it may be a pricing-data issue or a real overcharge. |
| 6 | 37 Oracle charges from 21:00–23:00 on 30 September are assigned to the **October** billing period. Most likely a time-zone offset between the charge timestamp and the billing calendar. | 37 | Charges are dated by `ChargePeriodStart`; a test lists charges outside their billing period, with this known case documented. |
| 7 | Two Google Cloud rows dated March 2024, six months before everything else. | 2 | Excluded from September analysis by a documented date filter; kept in staging. |
| 8 | 31% of rows have no tags at all (31,270 of 94,351 AWS rows). | 31,342 | Reported as an "Untagged" bucket with its own cost, which is itself a FinOps KPI (tagging coverage). |
| 9 | Tag keys are inconsistent: `environment` (63,764 rows) vs `env` (3,796), `Environment` and `ENV`; `org` vs `" org"` with a leading space (1,294); `CostCenter` vs `Cost department`. Environment **values** vary too: `dev`, `Dev`, `Development`, `DevTest`, `prod`, `Production`, plus a stray `trey`. | ~12,000 | Two seeds: `tag_key_map` maps each trimmed, lower-cased key to one standard key, and `environment_value_map` maps values to `dev` or `prod`. Unmapped values show as `other` instead of disappearing. |
| 10 | 32,301 rows (32%) have both `BilledCost` and `EffectiveCost` equal to zero, e.g. free-tier and fully covered usage. | 32,301 | Kept for usage counts, excluded from cost rankings. |
| 11 | Mixed time grains: AWS and Oracle charges are hourly, Microsoft charges are daily (all 4,964 rows), and 59 AWS rows are daily. | 5,023 | Hourly anomaly detection uses hourly providers only; daily views use all providers. |
| 12 | 8,162 AWS **usage** rows (8,164 after the two lower-case Google `usage` rows are normalised) have no `ResourceId`, so their cost can't be traced to a resource. | 8,162 | Grouped as "No resource ID" in resource-level views; counted in a coverage KPI. |
| 13 | **AWS `EffectiveCost` is unreliable.** Of 62,064 AWS usage rows with a billed cost, 61,246 have an effective cost of exactly 0, and 814 of the 821 non-zero values are whole dollars (a $0.68 charge shows as $1). Almost certainly a side effect of anonymization. Found on Day 3; the Day 2 findings were first computed on effective cost and have been corrected. | 61,246 | **BilledCost is the primary measure** for all spend, allocation and anomaly analysis. EffectiveCost is kept for reference only. Commitment savings are not estimated in dollars, because the discount rate cannot be measured. |

## Known limits of this dataset

- It is a 100,000-row sample of a larger dataset, so totals are small: $2,623 of billed spend before credits, $1,427 after. The project demonstrates the method, not a dollar figure.
- Commitment discounts (Savings Plans and Reservations) cover only 243 rows, 2.2% of AWS compute by list cost. Coverage is reported, but no dollar savings are estimated (issue 13).
- AWS and Oracle rows are anonymized real billing data. The Microsoft rows come from Microsoft's published FinOps toolkit sample.
- Business unit names are anonymized and highly fragmented (1,461 distinct values), so allocation is done by environment and application first.
