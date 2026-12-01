select
    try_cast(product_id as bigint)                  as product_id,
    nullif(trim(sku), '')                            as sku,
    nullif(trim(product_name), '')                   as product_name,
    nullif(trim(category), '')                        as category,
    try_cast(unit_price_eur as double)                as unit_price_eur,
    nullif(trim(supplier), '')                        as supplier,
    case upper(trim(is_active))
        when 'Y' then true
        when 'N' then false
        when 'TRUE' then true
        when 'FALSE' then false
        else null
    end                                                as is_active
from {{ source('raw', 'products') }}
