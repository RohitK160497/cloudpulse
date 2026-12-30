-- Groups anomalous hours into incidents: consecutive anomalous hours in the
-- same series count as one incident. This is the list a FinOps team would triage.
with flagged as (
    select *,
        charge_hour - interval 1 hour * row_number() over (
            partition by provider_name, service_category order by charge_hour) as run_key
    from {{ ref('fct_cost_anomalies') }}
    where is_anomaly
)

select
    provider_name,
    service_category,
    min(charge_hour)                          as incident_start,
    max(charge_hour) + interval 1 hour        as incident_end,
    count(*)                                  as anomalous_hours,
    round(sum(billed_cost), 2)                as billed_cost,
    round(sum(excess_cost), 2)                as excess_cost,
    round(max(z_score), 1)                    as peak_z_score
from flagged
group by provider_name, service_category, run_key
