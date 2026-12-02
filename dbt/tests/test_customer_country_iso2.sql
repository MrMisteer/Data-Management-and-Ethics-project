select customer_id, country
from {{ ref('stg_customers') }}
where country is not null
  and not regexp_full_match(trim(country), '^[A-Z]{2}$')
