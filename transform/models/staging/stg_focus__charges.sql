-- One row per charge. Converts the text 'NULL' to real nulls, casts types and
-- normalises values to the FOCUS 1.0 spelling. No rows are removed here.
with src as (
    select * from {{ source('raw', 'focus_charges') }}
),

typed as (
    select
        cast(Id as bigint)                                   as charge_id,
        {{ clean_text('ProviderName') }}                     as provider_name,
        {{ clean_text('BillingAccountId') }}                 as billing_account_id,
        {{ clean_text('SubAccountId') }}                     as sub_account_id,
        {{ clean_text('SubAccountName') }}                   as sub_account_name,

        cast(BillingPeriodStart as timestamp)                as billing_period_start,
        cast(BillingPeriodEnd as timestamp)                  as billing_period_end,
        cast(ChargePeriodStart as timestamp)                 as charge_period_start,
        cast(ChargePeriodEnd as timestamp)                   as charge_period_end,

        -- Normalise casing to the FOCUS spec (data issue 2)
        case lower({{ clean_text('ChargeCategory') }})
            when 'usage' then 'Usage' when 'purchase' then 'Purchase' when 'tax' then 'Tax'
            when 'credit' then 'Credit' when 'adjustment' then 'Adjustment'
        end                                                  as charge_category,
        case lower({{ clean_text('ChargeFrequency') }})
            when 'usage-based' then 'Usage-Based' when 'one-time' then 'One-Time'
            when 'recurring' then 'Recurring'
        end                                                  as charge_frequency,
        case lower({{ clean_text('PricingCategory') }})
            when 'standard' then 'Standard' when 'dynamic' then 'Dynamic'
            when 'committed' then 'Committed' when 'other' then 'Other'
        end                                                  as pricing_category,
        {{ clean_text('ChargeDescription') }}                as charge_description,

        {{ clean_text('ServiceCategory') }}                  as service_category,
        {{ clean_text('ServiceName') }}                      as service_name,
        {{ clean_text('RegionId') }}                         as region_id,
        {{ clean_text('ResourceId') }}                       as resource_id,
        {{ clean_text('ResourceType') }}                     as resource_type,
        {{ clean_text('SkuId') }}                            as sku_id,

        {{ clean_text('CommitmentDiscountId') }}             as commitment_discount_id,
        {{ clean_text('CommitmentDiscountType') }}           as commitment_discount_type,
        {{ clean_text('CommitmentDiscountStatus') }}         as commitment_discount_status,

        {{ clean_number('BilledCost') }}                     as billed_cost,
        {{ clean_number('EffectiveCost') }}                  as effective_cost,
        {{ clean_number('ListCost') }}                       as list_cost,
        {{ clean_number('ContractedCost') }}                 as contracted_cost,
        {{ clean_number('ConsumedQuantity') }}               as consumed_quantity,
        {{ clean_text('ConsumedUnit') }}                     as consumed_unit,
        {{ clean_text('BillingCurrency') }}                  as billing_currency,

        {{ clean_text('Tags') }}                             as tags_json
    from src
)

select
    *,
    cast(charge_period_start as date)                        as charge_date,
    date_trunc('hour', charge_period_start)                  as charge_hour,
    charge_period_end - charge_period_start = interval 1 hour as is_hourly_grain,

    -- Data-quality flags, kept as columns instead of dropping rows
    charge_period_start <  billing_period_start
      or charge_period_start >= billing_period_end           as is_outside_billing_period,   -- issue 6
    charge_period_start >= cast('{{ var("analysis_start") }}' as timestamp)
      and charge_period_start <  cast('{{ var("analysis_end") }}' as timestamp)
                                                             as is_in_analysis_period,       -- issue 7
    coalesce(billed_cost > list_cost + 1e-9, false)          as is_billed_above_list,        -- issue 5
    coalesce(billed_cost, 0) = 0 and coalesce(effective_cost, 0) = 0
                                                             as is_zero_cost,                -- issue 10
    tags_json is null or tags_json = '{}'                    as is_untagged                  -- issue 8
from typed
