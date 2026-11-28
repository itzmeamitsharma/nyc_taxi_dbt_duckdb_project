WITH trips AS (
    SELECT * FROM {{ ref('stg_yellow_trips') }}
),

zones AS (
    SELECT * FROM {{ ref('stg_taxi_zones') }}
),

enriched AS (
    SELECT
        t.trip_id,
        t.vendor_id,
        t.pickup_at,
        t.dropoff_at,

        -- Calculate trip duration in minutes
        round(date_diff('second', t.pickup_at, t.dropoff_at) / 60.0, 2) AS trip_duration_minutes,

        -- Location IDs & Enriched Names
        t.pickup_location_id,
        pz.borough AS pickup_borough,
        pz.Zone AS pickup_zone,

        t.dropoff_location_id,
        dz.borough AS dropoff_borough,
        dz.Zone AS dropoff_zone,

        -- Map Payment Type IDs to Human-Readable Descriptions
        CASE t.payment_type_id
            WHEN 1 THEN 'Credit Card'
            WHEN 2 THEN 'Cash'
            WHEN 3 THEN 'No Charge'
            WHEN 4 THEN 'Dispute'
            WHEN 5 THEN 'Unknown'
            ELSE 'Other'
        END AS payment_type_description,

        -- Trip Metrics
        t.passenger_count,
        t.trip_distance_miles,
        t.fare_amount,
        t.tip_amount,
        t.tolls_amount,
        t.improvement_surcharge,
        t.congestion_surcharge,
        t.airport_fee,
        t.cbd_congestion_fee,
        t.total_amount,
        t.extra_amount,
        t.mta_tax,

        -- Derived Business Metric: Tip Percentage
        CASE 
            WHEN t.fare_amount > 0 THEN round((t.tip_amount / t.fare_amount) * 100, 2)
            ELSE 0 
        END AS tip_percentage

    FROM trips t
    LEFT JOIN zones pz
        ON t.pickup_location_id = pz.location_id
    LEFT JOIN zones dz
        ON t.dropoff_location_id = dz.location_id
)

SELECT * FROM enriched
