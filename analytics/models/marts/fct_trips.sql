{{
    config(
        materialized='incremental',
        unique_key='trip_id',
        on_schema_change='append_new_columns'
    )
}}

SELECT
    trip_id,
    vendor_id,
    pickup_location_id,
    dropoff_location_id,
    pickup_at,
    dropoff_at,
    trip_duration_minutes,
    pickup_borough,
    pickup_zone,
    dropoff_borough,
    dropoff_zone,
    payment_type_description,
    passenger_count,
    trip_distance_miles,
    fare_amount,
    tip_amount,
    tolls_amount,
    improvement_surcharge,
    congestion_surcharge,
    airport_fee,
    cbd_congestion_fee,
    total_amount,
    extra_amount,
    mta_tax,
    tip_percentage,
    {# -- Incremental Audit Metadata #}
    current_timestamp as dbt_loaded_at,
    '{{ invocation_id }}' as dbt_invocation_id
FROM {{ ref('int_trips_enriched') }}

{% if is_incremental() %}
    -- Only process trips newer than the latest pickup_at already in the table
    WHERE pickup_at > (SELECT max(pickup_at) FROM {{ this }})
{% endif %}
