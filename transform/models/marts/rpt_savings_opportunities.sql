-- Savings and action list. Every estimate is computed from the data, and the
-- method column says how, so a reader can challenge the assumption.
with charges as (
    select s.*, t.environment
    from {{ ref('stg_focus__charges') }} s
    left join {{ ref('int_charge_tags') }} t using (charge_id)
    where s.is_in_analysis_period
),

dev_compute as (
    select
        sum(billed_cost) as total,
        sum(billed_cost) filter (
            where dayofweek(charge_hour) in (0, 6)
               or hour(charge_hour) <  {{ var("business_hours_start") }}
               or hour(charge_hour) >= {{ var("business_hours_end") }}) as off_hours
    from charges
    where environment = 'dev' and service_category = 'Compute'
      and charge_category = 'Usage' and is_hourly_grain
),

commitment as (
    select
        sum(list_cost) filter (where commitment_discount_id is not null) as covered_list,
        sum(list_cost)                                                    as total_list
    from charges
    where provider_name = 'AWS' and service_category = 'Compute' and charge_category = 'Usage'
),

allocation as (
    select
        sum(billed_cost) filter (where is_untagged or environment is null) as unallocated,
        sum(billed_cost)                                                   as total
    from charges where charge_category <> 'Credit'
),

overcharge as (
    select sum(billed_cost - list_cost) as excess, count(*) as n
    from charges where is_billed_above_list and provider_name = 'Oracle'
),

anomalies as (
    select sum(excess_cost) as excess, count(*) as n
    from {{ ref('fct_anomaly_incidents') }}
    where service_category = 'All services'
)

select 1 as priority, 'Schedule dev compute off outside business hours' as opportunity,
       'Savings estimate (upper bound)' as amount_type,
       round(off_hours, 2) as amount_usd,
       'Dev compute billed outside weekdays ' || {{ var("business_hours_start") }} || ':00-'
         || {{ var("business_hours_end") }} || ':00 UTC: ' || round(100 * off_hours / total, 1)
         || '% of $' || round(total, 2) || '. Dev runs around the clock, so this is an upper bound; '
         || 'some dev workloads cannot be stopped and the team time zone is unknown.' as method
from dev_compute
union all
select 2, 'Investigate the cost anomalies', 'Spend above baseline',
       round(excess, 2),
       n || ' incidents in total AWS and Oracle hourly spend; impact is billed cost above the '
         || 'rolling 72-hour baseline. Each needs a cause before it counts as waste.'
from anomalies
union all
select 3, 'Fix tagging so all spend can be allocated', 'Unallocated spend',
       round(unallocated, 2),
       round(100 * unallocated / total, 1) || '% of spend is untagged or has no environment tag. '
         || 'Not a saving: this is spend no team currently owns.'
from allocation
union all
select 4, 'Review Oracle charges billed above list price', 'Possible overcharge',
       round(excess, 2),
       n || ' Oracle charges billed above their list price. Could be a pricing-data issue or an overcharge.'
from overcharge
union all
select 5, 'Evaluate commitment coverage for AWS compute', 'No estimate',
       null,
       'Only ' || round(100 * covered_list / total_list, 1) || '% of AWS compute (by list cost) is covered '
         || 'by a Savings Plan or Reservation. No dollar estimate: the discount rate cannot be measured '
         || 'reliably because AWS effective cost is rounded in this dataset (data issue 13).'
from commitment
