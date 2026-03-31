-- models/marts/mart_attribution.sql
-- Multi-touch attribution: ties ad spend to revenue per campaign.
-- Powers the ROAS and CPA dashboard for the marketing team.

WITH orders_attributed AS (
    SELECT * FROM {{ ref('int_orders_with_sessions') }}
),

ad_spend AS (
    SELECT * FROM {{ ref('stg_meta_ads_spend') }}
),

revenue_by_campaign AS (
    SELECT
        order_date,
        campaign_name,
        acquisition_channel,
        COUNT(DISTINCT order_id)       AS orders,
        COUNT(DISTINCT customer_id)    AS unique_customers,
        ROUND(SUM(net_revenue), 2)     AS revenue
    FROM orders_attributed
    WHERE campaign_name IS NOT NULL
    GROUP BY 1, 2, 3
),

spend_by_campaign AS (
    SELECT
        spend_date,
        campaign_name,
        ROUND(SUM(daily_spend), 2)     AS spend,
        SUM(impressions)               AS impressions,
        SUM(clicks)                    AS clicks
    FROM ad_spend
    GROUP BY 1, 2
),

joined AS (
    SELECT
        r.order_date,
        r.campaign_name,
        r.acquisition_channel,
        r.orders,
        r.unique_customers,
        r.revenue,
        COALESCE(s.spend, 0)           AS spend,
        COALESCE(s.impressions, 0)     AS impressions,
        COALESCE(s.clicks, 0)          AS clicks
    FROM revenue_by_campaign r
    LEFT JOIN spend_by_campaign s
        ON r.order_date    = s.spend_date
        AND r.campaign_name = s.campaign_name
)

SELECT
    order_date,
    campaign_name,
    acquisition_channel,
    orders,
    unique_customers,
    revenue,
    spend,
    impressions,
    clicks,
    -- Key marketing metrics
    ROUND(SAFE_DIVIDE(revenue, spend), 2)                         AS roas,
    ROUND(SAFE_DIVIDE(spend, orders), 2)                          AS cpa,
    ROUND(SAFE_DIVIDE(clicks, impressions) * 100, 3)              AS ctr_pct,
    ROUND(SAFE_DIVIDE(orders, clicks) * 100, 2)                   AS conversion_rate_pct,
    ROUND(SAFE_DIVIDE(revenue, unique_customers), 2)              AS revenue_per_customer
FROM joined
ORDER BY order_date DESC, revenue DESC
