-- Incidents must account for every anomalous hour exactly once.
select *
from (select count(*) n from {{ ref('fct_cost_anomalies') }} where is_anomaly) a,
     (select sum(anomalous_hours) n from {{ ref('fct_anomaly_incidents') }}) b
where a.n <> coalesce(b.n, 0)
