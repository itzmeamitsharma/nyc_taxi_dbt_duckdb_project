WITH mart_totals AS (
    SELECT
        sum(total_trips) AS actual_trips,
        sum(total_revenue) AS actual_revenue
    FROM {{ ref('fct_daily_revenue') }}
)

SELECT * FROM mart_totals