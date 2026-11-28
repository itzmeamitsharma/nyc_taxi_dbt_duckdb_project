{#
    Generic data-quality test:
    Verify that a numeric column contains no negative values.

    Arguments:
      - model: The dbt model on which the test is applied.
      - column_name: The numeric column that must be greater than or equal to zero.

    The test fails and returns each row with a negative value in the specified
    column.
#}

{% test non_negative(model, column_name) %}

SELECT 
    *
FROM {{ model }}
WHERE {{ column_name }} < 0

{% endtest %}