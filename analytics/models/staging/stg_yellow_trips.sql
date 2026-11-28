with source as (
    select * from {{ source('raw_nyc_taxi', 'yellow_tripdata') }}
),

cleaned as (
    select
        -- Generate a deterministic surrogate key from natural attributes
        {{ dbt_utils.generate_surrogate_key(
            ['VendorID', 
            'tpep_pickup_datetime', 
            'tpep_dropoff_datetime', 
            'PULocationID', 
            'DOLocationID', 
            'fare_amount']) 
        }} as trip_sk,

        md5(concat(
            coalesce(cast(VendorID as varchar), ''), '-',
            coalesce(cast(tpep_pickup_datetime as varchar), ''), '-',
            coalesce(cast(tpep_dropoff_datetime as varchar), ''), '-',
            coalesce(cast(PULocationID as varchar), ''), '-',
            coalesce(cast(DOLocationID as varchar), ''), '-',
            coalesce(cast(fare_amount as varchar), '')
        )) as trip_id,

        -- Identifiers
        cast(VendorID as integer) as vendor_id,
        cast(RatecodeID as integer) as rate_code_id,
        cast(PULocationID as integer) as pickup_location_id,
        cast(DOLocationID as integer) as dropoff_location_id,

        -- Timestamps
        cast(tpep_pickup_datetime as timestamp) as pickup_at,
        cast(tpep_dropoff_datetime as timestamp) as dropoff_at,

        -- Trip attributes
        coalesce(cast(passenger_count as integer), 1) as passenger_count,
        cast(trip_distance as double) as trip_distance_miles,
        store_and_fwd_flag,

        -- Payment & Financials
        cast(payment_type as integer) as payment_type_id,
        cast(fare_amount as decimal(10, 2)) as fare_amount,
        cast(extra as decimal(10, 2)) as extra_amount,
        cast(mta_tax as decimal(10, 2)) as mta_tax,
        cast(tip_amount as decimal(10, 2)) as tip_amount,
        cast(tolls_amount as decimal(10, 2)) as tolls_amount,
        cast(improvement_surcharge as decimal(10, 2)) as improvement_surcharge,
        cast(congestion_surcharge as decimal(10, 2)) as congestion_surcharge,
        cast(Airport_fee as decimal(10, 2)) as airport_fee,
        cast(cbd_congestion_fee as decimal(10, 2)) as cbd_congestion_fee,
        cast(total_amount as decimal(10, 2)) as total_amount

    from source
    where 
        -- Filter out bad records and system test rows
        tpep_pickup_datetime is not null
        and tpep_dropoff_datetime is not null
        and tpep_dropoff_datetime >= tpep_pickup_datetime
        and trip_distance > 0
        and fare_amount > 0
)

-- Deduplicate exact duplicate rows in raw Parquet
select *
from cleaned
qualify row_number() over (partition by trip_id order by pickup_at) = 1
