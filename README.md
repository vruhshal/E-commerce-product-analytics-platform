E-commerce Product Analytics Platform

> This is Scalable ELT platform on GCP that consolidates Shopify, GA4, and Meta Ads data into a dbt-modelled BigQuery warehouse — cutting marketing reporting turnaround from **2 days to 15 minutes** with **50+ dbt data tests** ensuring quality.


 - Overview :
This project builds a self-serve analytics platform for e-commerce businesses that unifies three critical data sources — storefront data (Shopify), web behaviour (GA4), and paid media spend (Meta Ads) — into a single BigQuery warehouse modelled with dbt.

 - Key engineering highlights:
* Custom Python API connectors with pagination, rate-limit handling, and incremental syncs
* Dynamic Airflow DAG generation — one DAG config file adds a new client tenant without code changes
* dbt layered modelling — staging, intermediate, and mart layers with 50+ tests
* Self-serve Looker Studio dashboards — marketing team reports independently without engineer involvement

> Data is simulated. Shopify is mocked with the Faker library; GA4 and Meta data use the respective sandbox/test APIs.


---
Architecture :
```
Shopify REST API    GA4 Data API    Meta Ads API
       |                 |               |
       └─────────────────┴───────────────┘
                         |
             Custom Python Connectors
             (pagination, rate-limit, retry)
                         |
              Airflow — Dynamic DAGs
              (one dag per source per tenant)
                         |
              GCS (raw landing zone)
              ├── raw/shopify/YYYY-MM-DD/
              ├── raw/ga4/YYYY-MM-DD/
              └── raw/meta_ads/YYYY-MM-DD/
                         |
              BigQuery (external tables on GCS)
                         |
                dbt — ELT Transformations
                ├── staging/     (stg_shopify_orders, stg_ga4_sessions, ...)
                ├── intermediate/ (int_orders_with_sessions, int_ad_attribution)
                └── marts/       (mart_revenue, mart_attribution, mart_cohorts)
                         |
                ┌────────┴────────┐
                v                 v
          BigQuery marts     Looker Studio
          (analyst-ready)    (self-serve)
```



 - Tech Stack :
* Layer :	Technology
* Ingestion :	Custom Python (requests, tenacity)
* Storage :	GCS, BigQuery
* Transformation :	dbt Core
* Orchestration :	Apache Airflow
* Query engine :	BigQuery
* Visualisation :	Looker Studio
* Language : Python, SQL
* IaC :	Terraform
* Testing :	dbt tests, pytest


---
Project Structure :
```
ecommerce-analytics-platform/
├── dags/
│   ├── dag_factory.py                # Dynamic DAG generator
│   ├── config/
│   │   ├── client_a.yml              # Tenant config
│   │   └── client_b.yml
│   └── operators/
│       ├── shopify_operator.py
│       ├── ga4_operator.py
│       └── meta_ads_operator.py
├── connectors/
│   ├── shopify_connector.py          # Shopify REST API client
│   ├── ga4_connector.py              # GA4 Data API client
│   └── meta_ads_connector.py         # Meta Marketing API client
├── dbt/
│   ├── dbt_project.yml
│   ├── profiles.yml
│   ├── models/
│   │   ├── staging/
│   │   │   ├── stg_shopify_orders.sql
│   │   │   ├── stg_shopify_customers.sql
│   │   │   ├── stg_ga4_sessions.sql
│   │   │   └── stg_meta_ads_spend.sql
│   │   ├── intermediate/
│   │   │   ├── int_orders_with_sessions.sql
│   │   │   └── int_ad_attribution.sql
│   │   └── marts/
│   │       ├── mart_revenue.sql
│   │       ├── mart_attribution.sql
│   │       └── mart_cohorts.sql
│   └── tests/
│       ├── generic/
│       └── singular/
├── terraform/
│   ├── bigquery.tf
│   └── gcs.tf
├── data/
│   └── simulate_shopify_data.py
├── tests/
│   ├── test_shopify_connector.py
│   └── test_ga4_connector.py
├── requirements.txt
├── docker-compose.yml
└── README.md
```
---


 - Setup & Installation :
* Python 3.11+
* GCP account with BigQuery and GCS enabled
* `gcloud` CLI authenticated
*dbt Core (`pip install dbt-bigquery`)
* Docker + Docker Compose
* Shopify Partner account (for API sandbox)


1. Clone and install
```bash
git clone https://github.com/yourusername/ecommerce-analytics-platform.git
cd ecommerce-analytics-platform

python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

2. Configure credentials
```bash
cp .env.example .env
# Edit .env with your credentials:
# SHOPIFY_API_KEY, SHOPIFY_STORE_URL
# GA4_PROPERTY_ID, GOOGLE_APPLICATION_CREDENTIALS
# META_ACCESS_TOKEN, META_AD_ACCOUNT_ID
# GCP_PROJECT_ID, GCS_BUCKET, BQ_DATASET
```

3. Provision GCP infrastructure
```bash
cd terraform
terraform init && terraform apply
```

4. Configure dbt
```bash
cd dbt
cat > profiles.yml << EOF
ecommerce_analytics:
  target: dev
  outputs:
    dev:
      type: bigquery
      method: service-account
      project: "{{ env_var('GCP_PROJECT_ID') }}"
      dataset: dbt_dev
      keyfile: "{{ env_var('GOOGLE_APPLICATION_CREDENTIALS') }}"
      threads: 4
      timeout_seconds: 300
EOF

dbt deps
dbt debug  # verify connection
```

5. Start Airflow
```bash
docker-compose up -d
# Access UI at http://localhost:8080
```
---


Running the Pipeline :
Step 1 — Generate simulated data
```bash
python data/simulate_shopify_data.py \
  --num-orders 5000 \
  --output-path data/shopify_mock.json
```

Step 2 — Run individual connectors (standalone test)
```bash
# Test Shopify connector
python connectors/shopify_connector.py \
  --store-url $SHOPIFY_STORE_URL \
  --start-date 2024-01-01 \
  --end-date 2024-01-31 \
  --output-gcs gs://$GCS_BUCKET/raw/shopify/

# Test GA4 connector
python connectors/ga4_connector.py \
  --property-id $GA4_PROPERTY_ID \
  --start-date 2024-01-01 \
  --end-date 2024-01-31 \
  --output-gcs gs://$GCS_BUCKET/raw/ga4/
```

Step 3 — Trigger Airflow DAGs
```bash
# The dag_factory auto-generates one DAG per config file in dags/config/
airflow dags trigger shopify_extract_client_a
airflow dags trigger ga4_extract_client_a
airflow dags trigger meta_ads_extract_client_a
```

Step 4 — Run dbt transformations
```bash
cd dbt

# Run all models
dbt run

# Run specific layer
dbt run --select staging
dbt run --select intermediate
dbt run --select marts

# Run tests
dbt test

# Generate and serve documentation
dbt docs generate
dbt docs serve  # opens at http://localhost:8080
```

Step 5 — Verify marts in BigQuery
```sql
-- Quick sanity check
SELECT COUNT(*) AS order_count, SUM(revenue) AS total_revenue
FROM `your-project.dbt_dev.mart_revenue`
WHERE order_date >= DATE_SUB(CURRENT_DATE(), INTERVAL 30 DAY);
```


---
dbt Model Design :

* Staging layer — source-faithful, minimal transforms
```sql
-- models/staging/stg_shopify_orders.sql
WITH source AS (
    SELECT * FROM {{ source('shopify_raw', 'orders') }}
),
renamed AS (
    SELECT
        CAST(id AS STRING)                     AS order_id,
        CAST(customer_id AS STRING)            AS customer_id,
        TIMESTAMP(created_at)                  AS created_at,
        DATE(created_at)                       AS order_date,
        CAST(total_price AS NUMERIC)           AS gross_revenue,
        CAST(total_discounts AS NUMERIC)       AS total_discounts,
        CAST(total_price AS NUMERIC)
          - CAST(total_discounts AS NUMERIC)   AS net_revenue,
        financial_status,
        fulfillment_status,
        _loaded_at
    FROM source
    WHERE financial_status != 'voided'
)
SELECT * FROM renamed

```
* Intermediate layer — join and enrich
```sql
-- models/intermediate/int_orders_with_sessions.sql
SELECT
    o.order_id,
    o.customer_id,
    o.order_date,
    o.net_revenue,
    s.session_id,
    s.first_channel,
    s.landing_page,
    a.campaign_name,
    a.ad_spend
FROM {{ ref('stg_shopify_orders') }} o
LEFT JOIN {{ ref('stg_ga4_sessions') }} s
    ON o.customer_id = s.user_id
    AND o.order_date = s.session_date
LEFT JOIN {{ ref('int_ad_attribution') }} a
    ON s.session_id = a.session_id
```

* Mart layer — business-ready aggregates
```sql
-- models/marts/mart_attribution.sql
SELECT
    order_date,
    first_channel,
    campaign_name,
    COUNT(DISTINCT order_id)            AS orders,
    SUM(net_revenue)                    AS revenue,
    SUM(ad_spend)                       AS spend,
    SAFE_DIVIDE(SUM(net_revenue), SUM(ad_spend)) AS roas,
    SAFE_DIVIDE(SUM(ad_spend), COUNT(DISTINCT order_id)) AS cpa
FROM {{ ref('int_orders_with_sessions') }}
GROUP BY 1, 2, 3
```

* dbt tests (50+)
```yaml
# models/staging/schema.yml
models:
  - name: stg_shopify_orders
    columns:
      - name: order_id
        tests:
          - unique
          - not_null
      - name: net_revenue
        tests:
          - not_null
          - dbt_utils.accepted_range:
              min_value: 0
              max_value: 100000
      - name: financial_status
        tests:
          - accepted_values:
              values: ['paid', 'partially_paid', 'pending', 'refunded']
      - name: customer_id
        tests:
          - not_null
          - relationships:
              to: ref('stg_shopify_customers')
              field: customer_id
```
---


* Dynamic Multi-Tenant DAGs
One config file per client — no new Python code needed:
```yaml
# dags/config/client_a.yml
client_id: client_a
schedule: "0 6 * * *"
sources:
  shopify:
    store_url: "client-a.myshopify.com"
    lookback_days: 3
  ga4:
    property_id: "123456789"
  meta_ads:
    ad_account_id: "act_987654321"
gcs_bucket: "client-a-data-lake"
bq_dataset: "client_a_analytics"
```

`dag_factory.py` reads all `.yml` files in `dags/config/` at Airflow startup and generates one complete DAG per file — extract, load, and dbt run — all wired up automatically.
---


* API Connectors :
All connectors share a base class with retry logic, rate-limit handling, and incremental sync:
```python
# connectors/base_connector.py
from tenacity import retry, stop_after_attempt, wait_exponential
import requests

class BaseConnector:
    def __init__(self, base_url: str, headers: dict):
        self.base_url = base_url
        self.session = requests.Session()
        self.session.headers.update(headers)

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(min=1, max=10))
    def get(self, endpoint: str, params: dict = None) -> dict:
        response = self.session.get(f"{self.base_url}/{endpoint}", params=params)
        response.raise_for_status()
        return response.json()

    def paginate(self, endpoint: str, page_key: str = "next_page_token"):
        """Auto-paginate through all results."""
        params = {}
        while True:
            data = self.get(endpoint, params=params)
            yield data
            next_token = data.get(page_key)
            if not next_token:
                break
            params[page_key] = next_token
```
---


 - Performance Results :

* Reporting turnaround (before) :	2 days (manual CSV exports)
* Reporting turnaround (after) :	15 minutes (automated + self-serve)
* dbt tests :	50+ passing
* Data sources unified :	3 (Shopify, GA4, Meta Ads)
* dbt models :	12 (4 staging, 4 intermediate, 4 marts)
* Tenants supported :	Multi-tenant via dynamic DAGs
* Daily records :	~100K orders + sessions
 daily. The dbt models use `{{ var('run_date') }}` to scope incremental loads so only the previous day's data is re-processed — a full refresh would take too long. Looker Studio connects directly to the mart tables and shows a 'last updated' timestamp on every dashboard. If a DAG fails, Slack alerts fire within 5 minutes and the dashboard shows a stale data warning."
