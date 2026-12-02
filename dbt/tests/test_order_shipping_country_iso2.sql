select order_id, shipping_country
from {{ ref('stg_orders') }}
where shipping_country is not null
  and not regexp_full_match(trim(shipping_country), '^[A-Z]{2}$')
