-- ─────────────────────────────────────────────────────────────────────────────
-- models/staging/stg_shopify_orders.sql
-- Rename, cast, and lightly clean raw Shopify orders.
-- ─────────────────────────────────────────────────────────────────────────────
-- SAVE THIS AS: dbt/models/staging/stg_shopify_orders.sql

WITH source AS (
    SELECT * FROM {{ source('shopify_raw', 'orders') }}
),

renamed AS (
    SELECT
        CAST(order_id AS STRING)                AS order_id,
        CAST(customer_id AS STRING)             AS customer_id,
        TIMESTAMP(created_at)                   AS created_at,
        DATE(created_at)                        AS order_date,
        CAST(gross_revenue AS NUMERIC)          AS gross_revenue,
        CAST(total_discounts AS NUMERIC)        AS total_discounts,
        CAST(gross_revenue AS NUMERIC)
          - CAST(total_discounts AS NUMERIC)    AS net_revenue,
        LOWER(financial_status)                 AS financial_status,
        LOWER(fulfillment_status)               AS fulfillment_status,
        shipping_city,
        shipping_country,
        line_item_count,
        _extracted_at
    FROM source
    WHERE financial_status != 'voided'
      AND CAST(gross_revenue AS NUMERIC) > 0
)

SELECT * FROM renamed
