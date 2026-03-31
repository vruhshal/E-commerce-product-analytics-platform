-- ─────────────────────────────────────────────────────────────────────────────
-- models/marts/mart_revenue.sql
-- Daily revenue by channel and country — the main marketing dashboard table.
-- ─────────────────────────────────────────────────────────────────────────────

WITH orders AS (
    SELECT * FROM {{ ref('stg_shopify_orders') }}
    WHERE financial_status IN ('paid', 'partially_paid')
),

sessions AS (
    SELECT * FROM {{ ref('stg_ga4_sessions') }}
),

-- Join orders to the GA4 session that preceded each order
orders_with_channel AS (
    SELECT
        o.order_id,
        o.customer_id,
        o.order_date,
        o.net_revenue,
        o.gross_revenue,
        o.total_discounts,
        o.shipping_country,
        COALESCE(s.first_channel, 'direct')  AS acquisition_channel,
        COALESCE(s.campaign_name, 'organic') AS campaign_name,
        COALESCE(s.landing_page, '/')        AS landing_page
    FROM orders o
    LEFT JOIN sessions s
        ON o.customer_id = s.user_id
        AND o.order_date  = s.session_date
)

SELECT
    order_date,
    acquisition_channel,
    campaign_name,
    shipping_country,
    COUNT(DISTINCT order_id)                              AS order_count,
    COUNT(DISTINCT customer_id)                           AS unique_customers,
    ROUND(SUM(net_revenue), 2)                            AS total_net_revenue,
    ROUND(SUM(gross_revenue), 2)                          AS total_gross_revenue,
    ROUND(SUM(total_discounts), 2)                        AS total_discounts,
    ROUND(AVG(net_revenue), 2)                            AS avg_order_value,
    ROUND(SUM(net_revenue) / COUNT(DISTINCT order_id), 2) AS revenue_per_order
FROM orders_with_channel
GROUP BY 1, 2, 3, 4
ORDER BY order_date DESC, total_net_revenue DESC
