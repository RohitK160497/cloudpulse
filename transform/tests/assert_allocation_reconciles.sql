-- Every non-credit dollar in the month must land in exactly one allocation bucket,
-- including 'Untagged'. Nothing may be lost or double counted by the tag join.
with stg as (
    select sum(effective_cost) e from {{ ref('stg_focus__charges') }}
    where is_in_analysis_period and charge_category <> 'Credit'
),
alloc as (select sum(effective_cost) e from {{ ref('fct_cost_allocation') }})
select * from stg, alloc where abs(stg.e - alloc.e) > 0.0001
