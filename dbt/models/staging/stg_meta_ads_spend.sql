-- models/staging/stg_meta_ads_spend.sql
-- Clean and rename raw Meta Ads spend data.

WITH source AS (
    SELECT * FROM {{ source('meta_ads_raw', 'ad_spend') }}
)

SELECT
    CAST(ad_spend_id AS STRING)        AS ad_spend_id,
    DATE(spend_date)                   AS spend_date,
    campaign_name,
    CAST(daily_spend AS NUMERIC)       AS daily_spend,
    CAST(impressions AS INT64)         AS impressions,
    CAST(clicks AS INT64)              AS clicks,
    ROUND(SAFE_DIVIDE(
        CAST(clicks AS FLOAT64),
        CAST(impressions AS FLOAT64)
    ) * 100, 3)                        AS ctr_pct,
    ROUND(SAFE_DIVIDE(
        CAST(daily_spend AS FLOAT64),
        CAST(clicks AS FLOAT64)
    ), 2)                              AS cpc,
    _extracted_at
FROM source
WHERE ad_spend_id IS NOT NULL
  AND CAST(daily_spend AS NUMERIC) >= 0
