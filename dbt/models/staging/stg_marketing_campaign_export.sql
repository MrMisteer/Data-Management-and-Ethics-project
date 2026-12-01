select
    try_cast(customer_id as bigint)                  as customer_id,
    nullif(trim(email), '')                            as email,
    nullif(trim(first_name), '')                        as first_name,
    nullif(trim(loyalty_tier), '')                       as loyalty_tier,
    nullif(trim(campaign), '')                            as campaign
from {{ source('raw', 'marketing_campaign_export') }}
