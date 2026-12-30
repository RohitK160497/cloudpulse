-- Daily cost by provider, account, service and charge type for the analysis month.
-- Credits stay in the data but sit in their own cost_type, so a credit never
-- hides spend (data issue 3). Both cost measures are kept (data issue 4):
--   billed_cost:    invoice cost, the primary measure in this project
--   effective_cost: amortized cost, kept for reference only, because AWS
--                   EffectiveCost is zero or rounded on most rows (data issue 13)
select
    charge_date,
    provider_name,
    sub_account_id,
    sub_account_name,
    coalesce(service_category, 'Unknown')                      as service_category,
    coalesce(service_name, 'Unknown')                          as service_name,
    charge_category,
    case when charge_category = 'Credit' then 'Credit' else 'Spend' end as cost_type,
    count(*)                                                   as charge_rows,
    sum(billed_cost)                                           as billed_cost,
    sum(effective_cost)                                        as effective_cost,
    sum(list_cost)                                             as list_cost
from {{ ref('stg_focus__charges') }}
where is_in_analysis_period
group by all
