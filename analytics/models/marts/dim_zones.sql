SELECT
    location_id,
    borough,
    borough_known_flag,
    zone,
    service_zone
FROM {{ ref('taxi_zones_snapshot') }}
WHERE dbt_valid_to IS NULL
