-- Hourly cost anomaly detection on billed cost.
-- Each hour is compared with the mean and standard deviation of the previous
-- {{ var("anomaly_window_hours") }} hours of the same series. An hour is an anomaly when it is more
-- than {{ var("anomaly_z_threshold") }} standard deviations above that baseline AND at least
-- ${{ var("anomaly_min_excess_usd") }} above it, so tiny series do not raise noise.
-- A rolling baseline adapts to growth: AWS spend rose about 6x during the month.
with base as (
    select
        *,
        avg(billed_cost) over w          as baseline_mean,
        stddev_samp(billed_cost) over w  as baseline_sd,
        count(*) over w                  as history_hours
    from {{ ref('int_hourly_cost_series') }}
    window w as (
        partition by provider_name, service_category
        order by charge_hour
        rows between {{ var("anomaly_window_hours") }} preceding and 1 preceding
    )
)

select
    provider_name,
    service_category,
    charge_hour,
    billed_cost,
    baseline_mean,
    baseline_sd,
    history_hours,
    (billed_cost - baseline_mean) / nullif(baseline_sd, 0)      as z_score,
    billed_cost - baseline_mean                                 as excess_cost,
    coalesce(
        history_hours >= {{ var("anomaly_min_history_hours") }}
        and (billed_cost - baseline_mean) / nullif(baseline_sd, 0) > {{ var("anomaly_z_threshold") }}
        and billed_cost - baseline_mean >= {{ var("anomaly_min_excess_usd") }},
        false)                                                  as is_anomaly
from base
