WITH fct_totals AS (
    SELECT
        count(trip_id) AS expected_trips,
        sum(total_amount) AS expected_revenue
    FROM {{ ref('fct_trips') }}
)

SELECT * FROM fct_totals