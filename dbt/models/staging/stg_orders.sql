select
    try_cast(order_id as bigint)                    as order_id,
    try_cast(customer_id as bigint)                  as customer_id,
    try_cast(order_date as date)                      as order_date,
    lower(nullif(trim(status), ''))                    as status,
    nullif(trim(channel), '')                           as channel,
    upper(nullif(trim(shipping_country), ''))           as shipping_country,
    try_cast(total_amount_eur as double)                as total_amount_eur
from {{ source('raw', 'orders') }}
