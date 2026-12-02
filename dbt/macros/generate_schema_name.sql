{# Use the custom schema name as-is (e.g. "staging") instead of "<target schema>_staging".
   The governance collector and the Great Expectations runner read the `staging` schema. #}
{% macro generate_schema_name(custom_schema_name, node) -%}
    {%- if custom_schema_name is none -%}
        {{ target.schema }}
    {%- else -%}
        {{ custom_schema_name | trim }}
    {%- endif -%}
{%- endmacro %}
