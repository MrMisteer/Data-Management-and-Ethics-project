select
    try_cast(order_item_id as bigint)                as order_item_id,
    try_cast(order_id as bigint)                      as order_id,
    try_cast(product_id as bigint)                     as product_id,
    try_cast(quantity as integer)                       as quantity,
    try_cast(unit_price_eur as double)                   as unit_price_eur
from {{ source('raw', 'order_items') }}
