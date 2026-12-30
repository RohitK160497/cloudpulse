-- One row per data-quality check, with the rows and billed cost affected.
-- Feeds the "data health" panel of the dashboard.
with s as (select * from {{ ref('stg_focus__charges') }}),
checks as (
    select 'Charges outside their billing period' as check_name, 6 as issue_no,
           count(*) filter (where is_outside_billing_period) as rows_affected,
           sum(billed_cost) filter (where is_outside_billing_period) as cost_affected from s
    union all
    select 'Charges outside the analysis month', 7,
           count(*) filter (where not is_in_analysis_period),
           sum(billed_cost) filter (where not is_in_analysis_period) from s
    union all
    select 'Billed above list price', 5,
           count(*) filter (where is_billed_above_list),
           sum(billed_cost - list_cost) filter (where is_billed_above_list) from s
    union all
    select 'Untagged charges (cost excludes credits)', 8,
           count(*) filter (where is_untagged),
           sum(billed_cost) filter (where is_untagged and charge_category <> 'Credit') from s
    union all
    select 'Zero-cost charges', 10,
           count(*) filter (where is_zero_cost), 0 from s
    union all
    select 'Usage charges without a resource ID', 12,
           count(*) filter (where resource_id is null and charge_category = 'Usage'),
           sum(billed_cost) filter (where resource_id is null and charge_category = 'Usage') from s
    union all
    select 'AWS usage with billed cost but zero effective cost', 13,
           count(*) filter (where provider_name = 'AWS' and charge_category = 'Usage'
                            and billed_cost <> 0 and effective_cost = 0),
           sum(billed_cost) filter (where provider_name = 'AWS' and charge_category = 'Usage'
                            and billed_cost <> 0 and effective_cost = 0) from s
    union all
    select 'Promotional credits', 3,
           count(*) filter (where charge_category = 'Credit'),
           sum(billed_cost) filter (where charge_category = 'Credit') from s
)
select
    issue_no,
    check_name,
    rows_affected,
    round(100.0 * rows_affected / (select count(*) from s), 2) as pct_of_rows,
    round(coalesce(cost_affected, 0), 2)                       as billed_cost_affected
from checks
order by issue_no
