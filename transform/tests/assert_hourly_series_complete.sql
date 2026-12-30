-- Every series must have exactly one row per hour of the analysis month (720),
-- otherwise the rolling baseline would compare against the wrong window.
select provider_name, service_category, count(*) as hours, count(distinct charge_hour) as distinct_hours
from {{ ref('int_hourly_cost_series') }}
group by all
having count(*) <> 720 or count(distinct charge_hour) <> 720
