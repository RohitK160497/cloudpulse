-- Showback: who owns the spend. Grain is one row per provider, environment,
-- application and service category. Untagged spend is its own bucket, because
-- tagging coverage is a FinOps KPI in itself (data issue 8). Credits are excluded
-- so teams see what they consumed, not promotional offsets.
-- Use billed_cost for analysis: in this dataset AWS EffectiveCost is zero or
-- rounded to whole dollars on most rows (data issue 13).
with charges as (
    select c.*, t.environment, t.application, t.business_unit
    from {{ ref('stg_focus__charges') }} c
    left join {{ ref('int_charge_tags') }} t using (charge_id)
    where c.is_in_analysis_period
      and c.charge_category <> 'Credit'
)

select
    provider_name,
    case
        when is_untagged then 'Untagged'
        when environment is null then 'Tagged, no environment'
        else environment
    end                                                        as environment,
    coalesce(application, case when is_untagged then 'Untagged' else 'No application tag' end)
                                                               as application,
    coalesce(service_category, 'Unknown')                      as service_category,
    count(*)                                                   as charge_rows,
    sum(effective_cost)                                        as effective_cost,
    sum(billed_cost)                                           as billed_cost
from charges
group by all
