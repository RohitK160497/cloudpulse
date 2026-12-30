-- The daily mart must add up to staging for the analysis month, for both cost measures.
with stg as (
    select sum(billed_cost) b, sum(effective_cost) e
    from {{ ref('stg_focus__charges') }} where is_in_analysis_period
),
mart as (
    select sum(billed_cost) b, sum(effective_cost) e from {{ ref('fct_daily_cost') }}
)
select * from stg, mart
where abs(stg.b - mart.b) > 0.0001 or abs(stg.e - mart.e) > 0.0001
