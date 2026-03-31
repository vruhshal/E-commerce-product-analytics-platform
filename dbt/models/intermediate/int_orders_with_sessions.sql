-- models/intermediate/int_orders_with_sessions.sql
-- Joins Shopify orders to the GA4 session that preceded each order.
-- This is the key join that enables attribution analysis.

WITH orders AS (
    SELECT * FROM {{ ref('stg_shopify_orders') }}
    WHERE financial_status IN ('paid', 'partially_paid')
),

sessions AS (
    SELECT * FROM {{ ref('stg_ga4_sessions') }}
),

-- For each order, find the most recent session on the same day
-- that belongs to the same customer (last-touch attribution)
sessions_ranked AS (
    SELECT
        *,
        ROW_NUMBER() OVER (
            PARTITION BY user_id, session_date
            ORDER BY session_duration_seconds DESC   -- longest session = most engaged
        ) AS session_rank
    FROM sessions
),

best_session_per_customer_day AS (
    SELECT * FROM sessions_ranked WHERE session_rank = 1
),

joined AS (
    SELECT
        o.order_id,
        o.customer_id,
        o.order_date,
        o.net_revenue,
        o.gross_revenue,
        o.total_discounts,
        o.shipping_country,
        o.line_item_count,
        -- Attribution columns from GA4
        COALESCE(s.first_channel, 'direct / none')      AS acquisition_channel,
        COALESCE(s.campaign_name, 'organic')             AS campaign_name,
        COALESCE(s.landing_page, '/')                    AS landing_page,
        s.session_duration_seconds,
        s.pages_viewed,
        s.device_category,
        -- Flag whether we could attribute this order
        CASE WHEN s.session_id IS NOT NULL THEN 1 ELSE 0 END AS is_attributed
    FROM orders o
    LEFT JOIN best_session_per_customer_day s
        ON o.customer_id = s.user_id
        AND o.order_date  = s.session_date
)

SELECT * FROM joined
