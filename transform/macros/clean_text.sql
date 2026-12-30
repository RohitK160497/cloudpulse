{# The raw file stores missing values as the text 'NULL' (data issue 1). #}
{% macro clean_text(col) -%}
    nullif(trim({{ col }}), 'NULL')
{%- endmacro %}

{% macro clean_number(col) -%}
    try_cast(nullif(trim({{ col }}), 'NULL') as double)
{%- endmacro %}
