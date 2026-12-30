-- Hourly spend for anomaly detection (Day 3). Only providers billed by the hour
-- are included, because Microsoft rows are daily (data issue 11). Credits are
-- excluded so a promotional credit does not look like a cost drop.
select
    charge_hour,
    provider_name,
    coalesce(service_category, 'Unknown')                      as service_category,
    count(*)                                                   as charge_rows,
    sum(effective_cost)                                        as effective_cost,
    sum(billed_cost)                                           as billed_cost
from {{ ref('stg_focus__charges') }}
where is_in_analysis_period
  and is_hourly_grain
  and charge_category <> 'Credit'
group by all
