-- Data issue 1: the raw file stores missing values as the text 'NULL'.
-- After staging, no text column may still contain it.
select charge_id
from {{ ref('stg_focus__charges') }}
where 'NULL' in (provider_name, sub_account_id, service_category, service_name,
                 resource_id, region_id, commitment_discount_id, tags_json, billing_currency)
