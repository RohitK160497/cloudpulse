-- Data issue 6: 37 Oracle charges from 30 Sep 21:00-23:00 sit in the October
-- billing period. Fail if any other charge falls outside its billing period,
-- so a new problem is not hidden behind the known one.
{{ config(severity = 'warn') }}
select charge_id, provider_name, charge_period_start, billing_period_start
from {{ ref('stg_focus__charges') }}
where is_outside_billing_period
  and not (provider_name = 'Oracle'
           and charge_period_start >= timestamp '2024-09-30 21:00:00'
           and charge_period_start <  timestamp '2024-10-01 00:00:00')
