"""
dag_factory.py
Reads YAML config files and auto-generates one complete Airflow DAG per client.
Adding a new client = add a YAML file. Zero Python code changes.

Place in: dags/dag_factory.py
Config files in: dags/config/*.yml
"""

import os
import yaml
import logging
from datetime import datetime, timedelta
from airflow import DAG
from airflow.operators.python import PythonOperator
from airflow.operators.bash import BashOperator

CONFIG_DIR = os.path.join(os.path.dirname(__file__), "config")

default_args = {
    "owner": "data-engineering",
    "retries": 2,
    "retry_delay": timedelta(minutes=5),
    "execution_timeout": timedelta(hours=2),
}


def make_extract_shopify(client_id: str, config: dict):
    def extract_shopify(**context):
        run_date = context["ds"]
        shopify_cfg = config["sources"]["shopify"]
        logging.info(f"[{client_id}] Extracting Shopify orders for {run_date}")
        logging.info(f"  store_url    : {shopify_cfg['store_url']}")
        logging.info(f"  lookback_days: {shopify_cfg.get('lookback_days', 1)}")
        # In production: call ShopifyConnector and upload to GCS
    return extract_shopify


def make_extract_ga4(client_id: str, config: dict):
    def extract_ga4(**context):
        run_date = context["ds"]
        ga4_cfg = config["sources"]["ga4"]
        logging.info(f"[{client_id}] Extracting GA4 sessions for {run_date}")
        logging.info(f"  property_id: {ga4_cfg['property_id']}")
        # In production: call GA4Connector and upload to GCS
    return extract_ga4


def make_extract_meta(client_id: str, config: dict):
    def extract_meta(**context):
        run_date = context["ds"]
        meta_cfg = config["sources"]["meta_ads"]
        logging.info(f"[{client_id}] Extracting Meta Ads spend for {run_date}")
        logging.info(f"  ad_account: {meta_cfg['ad_account_id']}")
        # In production: call MetaAdsConnector and upload to GCS
    return extract_meta


def make_dbt_run(client_id: str, config: dict):
    def run_dbt(**context):
        dataset = config["bq_dataset"]
        run_date = context["ds"]
        logging.info(f"[{client_id}] Running dbt models for dataset={dataset}, date={run_date}")
        # In production: call dbt Cloud API or use BashOperator with dbt CLI
    return run_dbt


def create_dag(client_id: str, config: dict) -> DAG:
    """Build a complete extract + dbt DAG for one client."""

    dag_id = f"ecommerce_pipeline_{client_id}"
    schedule = config.get("schedule", "0 6 * * *")

    dag = DAG(
        dag_id=dag_id,
        default_args=default_args,
        description=f"E-commerce ELT pipeline for client: {client_id}",
        schedule_interval=schedule,
        start_date=datetime(2025, 1, 1),
        catchup=False,
        max_active_runs=1,
        tags=["ecommerce", "dbt", client_id],
    )

    with dag:
        sources = config.get("sources", {})

        tasks = []

        if "shopify" in sources:
            t = PythonOperator(
                task_id="extract_shopify",
                python_callable=make_extract_shopify(client_id, config),
            )
            tasks.append(t)

        if "ga4" in sources:
            t = PythonOperator(
                task_id="extract_ga4",
                python_callable=make_extract_ga4(client_id, config),
            )
            tasks.append(t)

        if "meta_ads" in sources:
            t = PythonOperator(
                task_id="extract_meta_ads",
                python_callable=make_extract_meta(client_id, config),
            )
            tasks.append(t)

        run_dbt_task = PythonOperator(
            task_id="run_dbt_models",
            python_callable=make_dbt_run(client_id, config),
        )

        notify = BashOperator(
            task_id="notify_complete",
            bash_command=f'echo "Pipeline done for {client_id} on {{{{ ds }}}}"',
        )

        # All extracts run in parallel, then dbt, then notify
        for t in tasks:
            t >> run_dbt_task
        run_dbt_task >> notify

    return dag


# ── Auto-generate DAGs from all YAML configs ─────────────────────────────────
# Airflow discovers DAGs by scanning the module's global namespace.
# We inject each generated DAG as a module-level variable.

if os.path.isdir(CONFIG_DIR):
    for filename in os.listdir(CONFIG_DIR):
        if filename.endswith(".yml") or filename.endswith(".yaml"):
            filepath = os.path.join(CONFIG_DIR, filename)
            with open(filepath, "r") as f:
                cfg = yaml.safe_load(f)

            client = cfg.get("client_id", filename.replace(".yml", ""))
            generated_dag = create_dag(client, cfg)

            # Inject into global namespace so Airflow finds it
            globals()[generated_dag.dag_id] = generated_dag
            logging.info(f"DAG registered: {generated_dag.dag_id}")
