-- One row per charge with standard tag fields. Raw keys are trimmed and
-- lower-cased, then mapped through the tag_key_map seed (data issue 9):
-- env / Environment / ENV -> environment, ' org' -> org, CostCenter -> cost_center.
with charges as (
    select charge_id, tags_json from {{ ref('stg_focus__charges') }}
),

pairs as (
    select
        charge_id,
        lower(trim(k))                                        as raw_key,
        json_extract_string(tags_json, '$."' || k || '"')     as tag_value
    from charges, unnest(json_keys(tags_json)) as t(k)
    where tags_json is not null
),

mapped as (
    select p.charge_id, m.standard_key, nullif(trim(p.tag_value), '') as tag_value
    from pairs p
    join {{ ref('tag_key_map') }} m on p.raw_key = m.raw_key
),

pivoted as (
    select
        charge_id,
        max(tag_value) filter (where standard_key = 'environment')   as environment_raw,
        max(tag_value) filter (where standard_key = 'application')   as application,
        max(tag_value) filter (where standard_key = 'business_unit') as business_unit,
        max(tag_value) filter (where standard_key = 'org')           as org,
        max(tag_value) filter (where standard_key = 'cost_center')   as cost_center,
        max(tag_value) filter (where standard_key = 'project')       as project
    from mapped
    group by charge_id
)

select
    c.charge_id,
    p.environment_raw,
    -- Dev / Production / prod -> dev, prod. Anything else is kept visible as 'other'.
    case
        when p.environment_raw is null then null
        else coalesce(ev.standard_value, 'other')
    end                                                       as environment,
    p.application,
    p.business_unit,
    p.org,
    p.cost_center,
    p.project
from charges c
left join pivoted p on c.charge_id = p.charge_id
left join {{ ref('environment_value_map') }} ev on lower(trim(p.environment_raw)) = ev.raw_value
