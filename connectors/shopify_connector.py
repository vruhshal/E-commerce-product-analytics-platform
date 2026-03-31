"""
shopify_connector.py
Custom Python connector for Shopify REST API.
Handles pagination, rate limits, retries, and incremental sync.

Usage:
  python shopify_connector.py \
    --store-url mystore.myshopify.com \
    --start-date 2025-01-01 \
    --output-path data/shopify_orders.json
"""

import json
import time
import logging
import argparse
import os
from datetime import datetime
from typing import Generator, Optional
import requests
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger(__name__)

# Shopify leaky-bucket: 40 req capacity, refills at 2/sec
RATE_LIMIT_HEADER = "X-Shopify-Shop-Api-Call-Limit"
RATE_LIMIT_SLOWDOWN_THRESHOLD = 0.80   # slow down at 80% full


class ShopifyConnector:
    def __init__(self, store_url: str, api_key: str, api_secret: str, api_version: str = "2024-01"):
        self.base_url = f"https://{store_url}/admin/api/{api_version}"
        self.session = requests.Session()
        self.session.auth = (api_key, api_secret)
        self.session.headers.update({"Content-Type": "application/json"})

    def _check_rate_limit(self, response: requests.Response):
        """Slow down proactively if bucket is getting full."""
        header = response.headers.get(RATE_LIMIT_HEADER, "0/40")
        used, total = map(int, header.split("/"))
        usage_ratio = used / total
        if usage_ratio > RATE_LIMIT_SLOWDOWN_THRESHOLD:
            sleep_time = 0.5 + (usage_ratio - RATE_LIMIT_SLOWDOWN_THRESHOLD) * 5
            log.warning(f"Rate limit at {usage_ratio:.0%} ({used}/{total}) — sleeping {sleep_time:.1f}s")
            time.sleep(sleep_time)

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=30),
        retry=retry_if_exception_type(requests.exceptions.RequestException),
    )
    def _get(self, endpoint: str, params: dict = None) -> dict:
        url = f"{self.base_url}/{endpoint}"
        response = self.session.get(url, params=params)

        if response.status_code == 429:
            retry_after = int(response.headers.get("Retry-After", 2))
            log.warning(f"429 rate limited — sleeping {retry_after}s")
            time.sleep(retry_after)
            response.raise_for_status()

        response.raise_for_status()
        self._check_rate_limit(response)
        return response.json()

    def get_orders(
        self,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        status: str = "any",
        limit: int = 250,
    ) -> Generator[dict, None, None]:
        """
        Paginate through all orders using cursor-based pagination.
        Yields one order dict at a time.
        """
        params = {
            "limit": limit,
            "status": status,
            "fields": "id,created_at,updated_at,financial_status,fulfillment_status,"
                      "total_price,total_discounts,customer,line_items,shipping_address",
        }
        if start_date:
            params["created_at_min"] = f"{start_date}T00:00:00Z"
        if end_date:
            params["created_at_max"] = f"{end_date}T23:59:59Z"

        page = 1
        total = 0

        while True:
            log.info(f"Fetching orders page {page} (fetched so far: {total})")
            data = self._get("orders.json", params=params)
            orders = data.get("orders", [])

            if not orders:
                break

            for order in orders:
                yield self._flatten_order(order)
                total += 1

            # Shopify uses link headers for cursor pagination
            # In production: parse Link header for next page cursor
            # For simplicity here we check if we got a full page
            if len(orders) < limit:
                break

            page += 1
            params["since_id"] = orders[-1]["id"]   # cursor

        log.info(f"Total orders fetched: {total}")

    def _flatten_order(self, order: dict) -> dict:
        """Flatten nested Shopify order to a simple dict."""
        customer = order.get("customer") or {}
        return {
            "order_id":           str(order.get("id", "")),
            "created_at":         order.get("created_at", ""),
            "updated_at":         order.get("updated_at", ""),
            "financial_status":   order.get("financial_status", ""),
            "fulfillment_status": order.get("fulfillment_status", ""),
            "gross_revenue":      float(order.get("total_price", 0)),
            "total_discounts":    float(order.get("total_discounts", 0)),
            "net_revenue":        float(order.get("total_price", 0)) - float(order.get("total_discounts", 0)),
            "customer_id":        str(customer.get("id", "")),
            "customer_email":     customer.get("email", ""),
            "shipping_city":      (order.get("shipping_address") or {}).get("city", ""),
            "shipping_country":   (order.get("shipping_address") or {}).get("country_code", ""),
            "line_item_count":    len(order.get("line_items", [])),
            "_source":            "shopify",
            "_extracted_at":      datetime.utcnow().isoformat(),
        }

    def get_customers(self, limit: int = 250) -> Generator[dict, None, None]:
        """Fetch all customers."""
        params = {"limit": limit, "fields": "id,email,created_at,orders_count,total_spent,tags"}
        data = self._get("customers.json", params=params)
        for c in data.get("customers", []):
            yield {
                "customer_id":   str(c.get("id", "")),
                "email":         c.get("email", ""),
                "created_at":    c.get("created_at", ""),
                "orders_count":  c.get("orders_count", 0),
                "total_spent":   float(c.get("total_spent", 0)),
                "tags":          c.get("tags", ""),
                "_source":       "shopify",
                "_extracted_at": datetime.utcnow().isoformat(),
            }


def main(store_url, api_key, api_secret, start_date, end_date, output_path):
    connector = ShopifyConnector(store_url, api_key, api_secret)
    orders = list(connector.get_orders(start_date=start_date, end_date=end_date))
    log.info(f"Writing {len(orders)} orders to {output_path}")
    with open(output_path, "w") as f:
        json.dump(orders, f, indent=2)
    log.info("Done.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--store-url",  default=os.getenv("SHOPIFY_STORE_URL", "demo.myshopify.com"))
    parser.add_argument("--api-key",    default=os.getenv("SHOPIFY_API_KEY", "demo_key"))
    parser.add_argument("--api-secret", default=os.getenv("SHOPIFY_API_SECRET", "demo_secret"))
    parser.add_argument("--start-date", default="2025-01-01")
    parser.add_argument("--end-date",   default=datetime.utcnow().strftime("%Y-%m-%d"))
    parser.add_argument("--output-path",default="data/shopify_orders.json")
    args = parser.parse_args()
    main(args.store_url, args.api_key, args.api_secret,
         args.start_date, args.end_date, args.output_path)
