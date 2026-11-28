SELECT
    CAST(date_trunc('day', pickup_at) AS DATE) AS pickup_date,
    pickup_borough,
    payment_type_description,
    count(trip_id) AS total_trips,
    sum(passenger_count) AS total_passengers,
    round(sum(trip_distance_miles), 2) AS total_miles,
    round(avg(trip_duration_minutes), 2) AS avg_duration_minutes,
    sum(fare_amount) AS total_fare_revenue,
    sum(tip_amount) AS total_tip_revenue,
    sum(total_amount) AS total_revenue
FROM {{ ref('fct_trips') }}
GROUP BY 1, 2, 3
ORDER BY 1 DESC, 10 DESC
