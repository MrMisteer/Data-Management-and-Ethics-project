select
    try_cast(payment_id as bigint)                   as payment_id,
    try_cast(order_id as bigint)                      as order_id,
    try_cast(payment_date as date)                     as payment_date,
    nullif(trim(method), '')                             as method,
    try_cast(amount as double)                           as amount,
    upper(nullif(trim(currency), ''))                     as currency,
    nullif(trim(card_last4), '')                          as card_last4,
    nullif(trim(status), '')                              as status
from {{ source('raw', 'payments') }}
