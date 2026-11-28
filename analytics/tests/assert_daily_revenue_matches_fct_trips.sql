/*
    Reconciliation test:
    Verify that the daily revenue mart agrees with the trip fact table.

    This test compares aggregate trip counts and total revenue. It fails if
    fct_daily_revenue contains a different number of trips or a revenue
    difference greater than $0.01, which allows for decimal rounding.
*/

WITH fct_totals AS (
    -- Source-of-truth totals aggregated directly from the trip fact table.
    SELECT
        count(trip_id) AS expected_trips,
        sum(total_amount) AS expected_revenue
    FROM {{ ref('fct_trips') }}
),

mart_totals AS (
    -- Roll up all pickup-date and grouping dimensions in the daily mart.
    SELECT
        sum(total_trips) AS actual_trips,
        sum(total_revenue) AS actual_revenue
    FROM {{ ref('fct_daily_revenue') }}
)

SELECT
    f.expected_trips,
    m.actual_trips,
    f.expected_revenue,
    m.actual_revenue
FROM fct_totals f
CROSS JOIN mart_totals m
-- Return mismatched values so dbt reports exactly what differs.
WHERE f.expected_trips != m.actual_trips
    OR abs(f.expected_revenue - m.actual_revenue) > 0.01
