select
    try_cast(customer_id as bigint)                as customer_id,
    nullif(trim(first_name), '')                   as first_name,
    nullif(trim(last_name), '')                    as last_name,
    nullif(trim(email), '')                        as email,
    nullif(trim(phone), '')                        as phone,
    try_cast(birth_date as date)                    as birth_date,
    nullif(trim(address), '')                       as address,
    nullif(trim(city), '')                          as city,
    nullif(trim(postal_code), '')                   as postal_code,
    case lower(nullif(trim(country), ''))
        when 'france' then 'FR'
        when 'fra' then 'FR'
        when 'allemagne' then 'DE'
        when 'germany' then 'DE'
        when 'deu' then 'DE'
        when 'belgique' then 'BE'
        when 'belgium' then 'BE'
        when 'bel' then 'BE'
        when 'espagne' then 'ES'
        when 'spain' then 'ES'
        else upper(nullif(trim(country), ''))
    end                                              as country,
    try_cast(signup_date as date)                   as signup_date,
    case lower(trim(marketing_consent))
        when 'true' then true
        when 'false' then false
        else null
    end                                              as marketing_consent,
    nullif(trim(loyalty_tier), '')                  as loyalty_tier
from {{ source('raw', 'customers') }}
