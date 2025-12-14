from datetime import datetime, timedelta
import time

import requests
from airflow import DAG
from airflow.operators.bash import BashOperator
from airflow.operators.empty import EmptyOperator
from airflow.operators.python import PythonOperator
from airflow.utils.task_group import TaskGroup

SELENIUM_ENDPOINT = "http://selenium-hub:4444/wd/hub"
DEFAULT_ARGS = {"start_date": datetime(2025, 12, 13)}


def make_subcategory_task(cat_slug: str, sub_slug: str, timeout_min: int = 20, retries: int = 0):
    task_id = f"extract_{cat_slug}_{sub_slug}".replace("-", "_")
    return BashOperator(
        task_id=task_id,
        bash_command=(
            "python /opt/airflow/dags/extract_single_subcategory_pages_subarg.py "
            f"{cat_slug} {sub_slug}"
        ),
        env={"SELENIUM_ENDPOINT": SELENIUM_ENDPOINT},
        execution_timeout=timedelta(minutes=timeout_min),
        retries=retries,
        do_xcom_push=False,
    )


def wait_for_sessions_clear(endpoint: str = SELENIUM_ENDPOINT, timeout: int = 180, interval: int = 5):
    base = endpoint.rsplit("/wd/hub", 1)[0]
    deadline = time.time() + timeout
    while True:
        try:
            resp = requests.get(f"{base}/wd/hub/sessions", timeout=5)
            resp.raise_for_status()
            sessions = resp.json().get("value", []) or []
            active = len(sessions)
            print(f"Active Selenium sessions: {active}")
            if active == 0:
                return True
        except Exception as exc:
            print(f"Could not query Selenium sessions: {exc}")
        if time.time() >= deadline:
            raise RuntimeError("Timeout waiting for Selenium sessions to clear")
        time.sleep(interval)


def make_gap_task(task_id: str, gap_seconds: int = 10):
    return PythonOperator(
        task_id=task_id,
        python_callable=lambda: time.sleep(gap_seconds),
    )


with DAG(
    dag_id="extract_categories",
    default_args=DEFAULT_ARGS,
    schedule_interval=None,
    catchup=False,
    tags=["vnexpress", "scrape"],
) as dag:

    start = EmptyOperator(task_id="start")

    thoi_su_subs = [
        # "chinh-tri",
        # "nhan-su",
        "huong-toi-ky-nguyen-moi",
        # "dan-sinh",
        # "lao-dong-viec-lam",
        # "giao-thong",
        # "quy-hy-vong",
    ]

    with TaskGroup(group_id="thoi_su_subtasks") as tg:
        previous = None
        for sub in thoi_su_subs:
            task = make_subcategory_task("thoi-su", sub)
            if previous:
                gap = make_gap_task(f"wait_after_{previous.task_id}", gap_seconds=10)
                previous >> gap >> task
            previous = task

    final_gap = make_gap_task("wait_after_thoi_su_group", gap_seconds=15)
    start >> tg >> final_gap
