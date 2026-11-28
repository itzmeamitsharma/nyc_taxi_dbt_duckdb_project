WITH source AS (
    SELECT * FROM {{ ref('taxi_zone_lookup') }}
),

cleaned AS (
    SELECT
        CAST(LocationID AS INTEGER) AS location_id,
        Zone AS zone,
        service_zone,
        CASE
            WHEN Borough IN ('Unknown', 'N/A') OR Borough IS NULL THEN 'Out of NYC'
            ELSE Borough
        END AS borough,
        CASE
            WHEN Borough IN ('Unknown', 'N/A') OR Borough IS NULL THEN FALSE
            ELSE TRUE
        END AS borough_known_flag
    FROM source
)

SELECT * FROM cleaned
