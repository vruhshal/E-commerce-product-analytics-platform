"""
test_connectors_and_data.py
Tests for the Shopify connector logic and e-commerce data simulator.
Run: pytest tests/ -v
"""

import pytest
import json
import os
import sys
from datetime import datetime

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'connectors'))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'data'))

from shopify_connector import ShopifyConnector
from simulate_ecommerce_data import make_orders, make_ga4_sessions, make_meta_ads_spend, make_customer_pool


class TestShopifyConnectorFlatten:
    """Test the order flattening logic without hitting the real API."""

    def setup_method(self):
        self.connector = ShopifyConnector(
            store_url="demo.myshopify.com",
            api_key="fake_key",
            api_secret="fake_secret",
        )

    def _raw_order(self, overrides=None):
        base = {
            "id": 123456789,
            "created_at": "2025-03-15T10:30:00+05:30",
            "updated_at": "2025-03-15T10:35:00+05:30",
            "financial_status": "paid",
            "fulfillment_status": "fulfilled",
            "total_price": "1500.00",
            "total_discounts": "100.00",
            "customer": {"id": 999, "email": "test@example.com"},
            "shipping_address": {"city": "Mumbai", "country_code": "IN"},
            "line_items": [{"id": 1}, {"id": 2}],
        }
        if overrides:
            base.update(overrides)
        return base

    def test_flatten_extracts_order_id(self):
        flat = self.connector._flatten_order(self._raw_order())
        assert flat["order_id"] == "123456789"

    def test_flatten_computes_net_revenue(self):
        flat = self.connector._flatten_order(self._raw_order())
        assert flat["gross_revenue"] == 1500.0
        assert flat["total_discounts"] == 100.0
        assert flat["net_revenue"] == 1400.0

    def test_flatten_counts_line_items(self):
        flat = self.connector._flatten_order(self._raw_order())
        assert flat["line_item_count"] == 2

    def test_flatten_handles_missing_customer(self):
        raw = self._raw_order({"customer": None})
        flat = self.connector._flatten_order(raw)
        assert flat["customer_id"] == ""
        assert flat["customer_email"] == ""

    def test_flatten_handles_missing_shipping(self):
        raw = self._raw_order({"shipping_address": None})
        flat = self.connector._flatten_order(raw)
        assert flat["shipping_city"] == ""
        assert flat["shipping_country"] == ""

    def test_flatten_adds_source_and_extracted_at(self):
        flat = self.connector._flatten_order(self._raw_order())
        assert flat["_source"] == "shopify"
        assert "_extracted_at" in flat


class TestSimulateOrders:

    def setup_method(self):
        self.customers = make_customer_pool(100)

    def test_generates_correct_count(self):
        orders = make_orders(self.customers, 500)
        assert len(orders) == 500

    def test_order_has_required_fields(self):
        orders = make_orders(self.customers, 1)
        o = orders[0]
        required = ["order_id", "customer_id", "created_at",
                    "financial_status", "gross_revenue", "net_revenue"]
        for f in required:
            assert f in o, f"Missing field: {f}"

    def test_net_revenue_equals_gross_minus_discounts(self):
        orders = make_orders(self.customers, 100)
        for o in orders:
            expected = round(o["gross_revenue"] - o["total_discounts"], 2)
            assert abs(o["net_revenue"] - expected) < 0.01

    def test_financial_status_valid(self):
        orders = make_orders(self.customers, 100)
        valid = {"paid", "partially_paid", "pending", "refunded"}
        for o in orders:
            assert o["financial_status"] in valid

    def test_gross_revenue_positive(self):
        orders = make_orders(self.customers, 50)
        for o in orders:
            assert o["gross_revenue"] > 0

    def test_customer_ids_from_pool(self):
        pool = make_customer_pool(10)
        orders = make_orders(pool, 50)
        pool_set = set(pool)
        for o in orders:
            assert o["customer_id"] in pool_set


class TestSimulateGA4Sessions:

    def setup_method(self):
        self.customers = make_customer_pool(100)

    def test_generates_correct_count(self):
        sessions = make_ga4_sessions(self.customers, 200)
        assert len(sessions) == 200

    def test_channel_is_valid(self):
        sessions = make_ga4_sessions(self.customers, 100)
        valid_channels = {
            "organic_search", "paid_search", "paid_social",
            "email", "direct", "referral"
        }
        for s in sessions:
            assert s["first_channel"] in valid_channels

    def test_duration_is_positive(self):
        sessions = make_ga4_sessions(self.customers, 50)
        for s in sessions:
            assert s["session_duration_seconds"] >= 0

    def test_is_bounce_is_binary(self):
        sessions = make_ga4_sessions(self.customers, 50)
        for s in sessions:
            assert s["is_bounce"] in (0, 1)


class TestSimulateAdSpend:

    def test_generates_records_for_each_day(self):
        records = make_meta_ads_spend(days_back=30)
        # 3 campaigns * 30 days = 90 records
        assert len(records) == 90

    def test_spend_is_positive(self):
        records = make_meta_ads_spend(days_back=7)
        for r in records:
            assert r["daily_spend"] > 0

    def test_clicks_less_than_impressions(self):
        records = make_meta_ads_spend(days_back=7)
        for r in records:
            assert r["clicks"] <= r["impressions"]

    def test_ctr_is_percentage(self):
        records = make_meta_ads_spend(days_back=7)
        for r in records:
            assert 0 <= r["ctr"] <= 100
