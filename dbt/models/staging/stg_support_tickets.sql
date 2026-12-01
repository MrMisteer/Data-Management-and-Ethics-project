select
    try_cast(ticket_id as bigint)                    as ticket_id,
    try_cast(customer_id as bigint)                   as customer_id,
    try_cast(created_at as timestamp)                  as created_at,
    nullif(trim(channel), '')                            as channel,
    nullif(trim(subject), '')                             as subject,
    nullif(trim(message), '')                             as message,
    nullif(trim(agent_notes), '')                         as agent_notes
from {{ source('raw', 'support_tickets') }}
