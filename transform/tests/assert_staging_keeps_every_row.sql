-- Staging must not drop or duplicate rows.
select *
from (select count(*) as raw_rows from {{ source('raw', 'focus_charges') }}) r,
     (select count(*) as stg_rows from {{ ref('stg_focus__charges') }}) s
where r.raw_rows <> s.stg_rows
