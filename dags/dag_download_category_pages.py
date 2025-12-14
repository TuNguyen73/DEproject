import os
import time
from datetime import datetime, timedelta

from airflow import DAG
from airflow.operators.bash import BashOperator
from airflow.operators.empty import EmptyOperator
from airflow.operators.python import PythonOperator
from airflow.utils.task_group import TaskGroup

DEFAULT_ARGS = {"start_date": datetime(2025, 12, 13)}
DATA_ROOT = os.getenv("DATA_ROOT", "/opt/airflow/data")


def make_download_task(cat_slug: str, timeout_min: int = 15, retries: int = 0):
    task_id = f"download_pages_{cat_slug}".replace("-", "_")
    return BashOperator(
        task_id=task_id,
        bash_command=(
            "python /opt/airflow/dags/download_single_category_pages.py "
            f"{cat_slug}"
        ),
        env={"DATA_ROOT": DATA_ROOT},
        execution_timeout=timedelta(minutes=timeout_min),
        retries=retries,
        do_xcom_push=False,
    )


def make_gap_task(task_id: str, gap_seconds: int = 10):
    return PythonOperator(
        task_id=task_id,
        python_callable=lambda: time.sleep(gap_seconds),
    )


with DAG(
    dag_id="download_category_pages",
    default_args=DEFAULT_ARGS,
    schedule_interval=None,
    catchup=False,
    tags=["vnexpress", "download"],
) as dag:
    start = EmptyOperator(task_id="start")
    category_slugs = [
        # "thoi-su",
        # "the-gioi",
        "kinh-doanh",
        "khoa-hoc-cong-nghe",
        "bat-dong-san",
        "suc-khoe",
        "the-thao",
        "giai-tri",
        "phap-luat",
        "giao-duc",
        "doi-song",
        "oto-xe-may",
        "du-lich",
        "thu-gian",
    ]

    previous_group = start
    for cat_slug in category_slugs:
        with TaskGroup(group_id=f"{cat_slug}_download_group") as tg:
            make_download_task(cat_slug)

        gap_after_group = make_gap_task(f"wait_after_{cat_slug}_download", gap_seconds=15)
        previous_group >> tg >> gap_after_group
        previous_group = gap_after_group
