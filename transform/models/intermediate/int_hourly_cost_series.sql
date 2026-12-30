-- A complete hourly series for every provider and service category, plus an
-- 'All services' total per provider. Hours with no charges are filled with 0,
-- so the rolling baseline counts quiet hours instead of skipping them.
with hourly as (
    select provider_name, service_category, charge_hour, billed_cost
    from {{ ref('fct_hourly_cost') }}
    union all
    select provider_name, 'All services', charge_hour, sum(billed_cost)
    from {{ ref('fct_hourly_cost') }}
    group by all
),

hours as (
    select unnest(generate_series(
        cast('{{ var("analysis_start") }}' as timestamp),
        cast('{{ var("analysis_end") }}' as timestamp) - interval 1 hour,
        interval 1 hour)) as charge_hour
),

series as (
    select distinct provider_name, service_category from hourly
)

select
    s.provider_name,
    s.service_category,
    h.charge_hour,
    coalesce(sum(x.billed_cost), 0) as billed_cost
from series s
cross join hours h
left join hourly x
  on x.provider_name = s.provider_name
 and x.service_category = s.service_category
 and x.charge_hour = h.charge_hour
group by all
