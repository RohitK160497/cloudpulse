-- One row per data-quality check, with the rows and cost affected.
-- Feeds the "data health" panel of the dashboard.
with s as (select * from {{ ref('stg_focus__charges') }}),
checks as (
    select 'Charges outside their billing period' as check_name, 6 as issue_no,
           count(*) filter (where is_outside_billing_period) as rows_affected,
           sum(effective_cost) filter (where is_outside_billing_period) as effective_cost_affected from s
    union all
    select 'Charges outside the analysis month', 7,
           count(*) filter (where not is_in_analysis_period),
           sum(effective_cost) filter (where not is_in_analysis_period) from s
    union all
    select 'Billed above list price', 5,
           count(*) filter (where is_billed_above_list),
           sum(billed_cost - list_cost) filter (where is_billed_above_list) from s
    union all
    select 'Untagged charges (cost excludes credits)', 8,
           count(*) filter (where is_untagged),
           sum(effective_cost) filter (where is_untagged and charge_category <> 'Credit') from s
    union all
    select 'Zero-cost charges', 10,
           count(*) filter (where is_zero_cost), 0 from s
    union all
    select 'Usage charges without a resource ID', 12,
           count(*) filter (where resource_id is null and charge_category = 'Usage'),
           sum(effective_cost) filter (where resource_id is null and charge_category = 'Usage') from s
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
    round(coalesce(effective_cost_affected, 0), 2)             as cost_affected
from checks
order by issue_no
