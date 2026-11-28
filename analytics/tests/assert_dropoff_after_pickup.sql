/*
    Data-quality test:
    Verify that every trip has a dropoff timestamp that is not earlier than
    its pickup timestamp.

    This test fails if any row in fct_trips has a dropoff_at value before
    pickup_at. The returned trip ID and timestamps identify the invalid rows.
*/

SELECT 
    trip_id, 
    pickup_at, 
    dropoff_at
FROM {{ ref('fct_trips') }}
WHERE dropoff_at < pickup_at