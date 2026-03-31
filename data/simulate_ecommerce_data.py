"""
simulate_ecommerce_data.py
Generates fake Shopify orders, GA4 sessions, and Meta Ads spend data.
Run: python simulate_ecommerce_data.py --num-orders 5000 --output-dir data/
"""

import json
import random
import argparse
import os
from faker import Faker
from datetime import datetime, timedelta, date

fake = Faker("en_IN")
random.seed(42)

CHANNELS = ["organic_search", "paid_search", "paid_social", "email", "direct", "referral"]
CAMPAIGNS = ["summer_sale", "diwali_offer", "new_arrivals", "retargeting_q1", "brand_awareness"]
PRODUCTS = ["T-Shirt", "Kurta", "Jeans", "Saree", "Sneakers", "Watch", "Bag", "Sunglasses"]
CHANNEL_WEIGHTS = [25, 20, 20, 15, 10, 10]


def random_date(days_back=180) -> date:
    return (datetime.utcnow() - timedelta(days=random.randint(0, days_back))).date()


def make_customer_pool(n=1000):
    return [f"USR_{fake.uuid4()[:8]}" for _ in range(n)]


def make_orders(customer_pool, num_orders: int):
    orders = []
    for i in range(num_orders):
        customer_id = random.choice(customer_pool)
        order_date = random_date()
        num_items = random.randint(1, 4)
        gross = round(sum(random.uniform(200, 5000) for _ in range(num_items)), 2)
        discount = round(gross * random.uniform(0, 0.20), 2)
        orders.append({
            "order_id":           f"ORD{str(i+1).zfill(7)}",
            "customer_id":        customer_id,
            "created_at":         f"{order_date}T{random.randint(8,22):02d}:{random.randint(0,59):02d}:00",
            "financial_status":   random.choices(
                ["paid", "partially_paid", "pending", "refunded"],
                weights=[80, 5, 10, 5]
            )[0],
            "fulfillment_status": random.choices(
                ["fulfilled", "unfulfilled", "partial"],
                weights=[75, 20, 5]
            )[0],
            "gross_revenue":      gross,
            "total_discounts":    discount,
            "net_revenue":        round(gross - discount, 2),
            "line_item_count":    num_items,
            "shipping_city":      fake.city(),
            "shipping_country":   "IN",
            "_source":            "shopify_mock",
            "_extracted_at":      datetime.utcnow().isoformat(),
        })
    return orders


def make_ga4_sessions(customer_pool, num_sessions: int):
    sessions = []
    for i in range(num_sessions):
        session_date = random_date()
        channel = random.choices(CHANNELS, weights=CHANNEL_WEIGHTS)[0]
        sessions.append({
            "session_id":              f"SES{str(i+1).zfill(8)}",
            "user_id":                 random.choice(customer_pool),
            "session_date":            str(session_date),
            "first_channel":           channel,
            "campaign_name":           random.choice(CAMPAIGNS) if channel in ["paid_search","paid_social"] else None,
            "landing_page":            random.choice(["/", "/sale", "/new-arrivals", "/products"]),
            "session_duration_seconds":random.randint(30, 900),
            "pages_viewed":            random.randint(1, 15),
            "is_bounce":               1 if random.random() < 0.40 else 0,
            "device_category":         random.choices(["mobile", "desktop", "tablet"], weights=[60, 35, 5])[0],
            "_source":                 "ga4_mock",
            "_extracted_at":           datetime.utcnow().isoformat(),
        })
    return sessions


def make_meta_ads_spend(days_back=180):
    spend_records = []
    for d in range(days_back):
        spend_date = (datetime.utcnow() - timedelta(days=d)).date()
        for campaign in CAMPAIGNS[:3]:  # 3 active campaigns
            daily_budget = random.uniform(500, 5000)
            impressions = int(daily_budget * random.uniform(100, 500))
            clicks = int(impressions * random.uniform(0.01, 0.05))
            spend_records.append({
                "ad_spend_id":   f"AD_{spend_date}_{campaign}",
                "spend_date":    str(spend_date),
                "campaign_name": campaign,
                "daily_spend":   round(daily_budget, 2),
                "impressions":   impressions,
                "clicks":        clicks,
                "ctr":           round(clicks / impressions * 100, 3) if impressions else 0,
                "cpc":           round(daily_budget / clicks, 2) if clicks else 0,
                "_source":       "meta_ads_mock",
                "_extracted_at": datetime.utcnow().isoformat(),
            })
    return spend_records


def main(num_orders: int, output_dir: str):
    os.makedirs(output_dir, exist_ok=True)

    customers = make_customer_pool(1000)
    orders    = make_orders(customers, num_orders)
    sessions  = make_ga4_sessions(customers, num_orders * 3)
    ad_spend  = make_meta_ads_spend(days_back=180)

    def save(data, name):
        path = f"{output_dir}/{name}.json"
        with open(path, "w") as f:
            json.dump(data, f, indent=2)
        print(f"  {len(data):>7,} rows  →  {path}")

    print(f"\nGenerated fake e-commerce data:")
    save(orders,   "shopify_orders")
    save(sessions, "ga4_sessions")
    save(ad_spend, "meta_ads_spend")
    print()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--num-orders",  type=int, default=5000)
    parser.add_argument("--output-dir",  type=str, default="data")
    args = parser.parse_args()
    main(args.num_orders, args.output_dir)
