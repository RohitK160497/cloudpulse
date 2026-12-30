-- Filling gaps with zeros must not change the total: the series' All services
-- rows must add up to the hourly mart, per provider.
with a as (select provider_name, sum(billed_cost) c from {{ ref('fct_hourly_cost') }} group by 1),
     b as (select provider_name, sum(billed_cost) c from {{ ref('int_hourly_cost_series') }}
           where service_category = 'All services' group by 1)
select * from a join b using (provider_name) where abs(a.c - b.c) > 0.0001
