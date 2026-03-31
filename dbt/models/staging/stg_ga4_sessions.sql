-- models/staging/stg_ga4_sessions.sql
-- Clean and rename raw GA4 session data.

WITH source AS (
    SELECT * FROM {{ source('ga4_raw', 'sessions') }}
)

SELECT
    CAST(session_id AS STRING)              AS session_id,
    CAST(user_id AS STRING)                 AS user_id,
    DATE(session_date)                      AS session_date,
    LOWER(first_channel)                    AS first_channel,
    campaign_name,
    landing_page,
    CAST(session_duration_seconds AS INT64) AS session_duration_seconds,
    CAST(pages_viewed AS INT64)             AS pages_viewed,
    CAST(is_bounce AS INT64)                AS is_bounce,
    LOWER(device_category)                  AS device_category,
    _extracted_at
FROM source
WHERE session_id IS NOT NULL
  AND user_id IS NOT NULL
