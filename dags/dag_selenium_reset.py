from datetime import datetime, timedelta
import time
from typing import List, Tuple

from airflow import DAG
from airflow.operators.bash import BashOperator
from airflow.operators.empty import EmptyOperator
from airflow.operators.python import PythonOperator
from airflow.utils.task_group import TaskGroup


SELENIUM_ENDPOINT = "http://selenium-hub:4444/wd/hub"
SELENIUM_STATUS_URL = "http://selenium-hub:4444/wd/hub/status"
DEFAULT_ARGS = {"start_date": datetime(2025, 12, 13)}


def make_restart_task(cat_slug: str, sub_slug: str, wait_seconds: int = 120):
    task_id = f"restart_selenium_{cat_slug}_{sub_slug}".replace("-", "_")
    bash_command = f"""
set -euo pipefail

WAIT_SECONDS="${{WAIT_SECONDS:-{wait_seconds}}}"
STATUS_URL="${{STATUS_URL:-{SELENIUM_STATUS_URL}}}"

# Stop any previous Selenium hub/node containers and bring them back up cleanly.
docker restart selenium-hub chrome >/dev/null 2>&1 || true
docker start selenium-hub chrome >/dev/null 2>&1 || true

READY=false
for _ in $(seq 1 "$WAIT_SECONDS"); do
  if curl -m 5 -s "$STATUS_URL" | grep -q '"ready":[[:space:]]*true'; then
    READY=true
    break
  fi
  echo "Waiting for Selenium..."
  sleep 1
done

if [ "$READY" != "true" ]; then
  echo "Warning: Selenium readiness not confirmed after $WAIT_SECONDS seconds"
fi
"""
    return BashOperator(
        task_id=task_id,
        bash_command=bash_command,
        execution_timeout=timedelta(minutes=5),
        do_xcom_push=False,
    )


def make_extract_task(cat_slug: str, sub_slug: str, timeout_min: int = 20, retries: int = 0):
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


def make_gap_task(task_id: str, gap_seconds: int = 10):
    return PythonOperator(
        task_id=task_id,
        python_callable=lambda: time.sleep(gap_seconds),
    )


with DAG(
    dag_id="extract_categories_with_selenium_reset",
    default_args=DEFAULT_ARGS,
    schedule_interval=None,
    catchup=False,
    tags=["vnexpress", "scrape", "selenium-clean"],
) as dag:

    start = EmptyOperator(task_id="start")
    category_subcate: List[Tuple[str, List[str]]] = [
        # (
        #     "thoi-su",
        #     [
        #         "chinh-tri",
        #         "nhan-su",
        #         "huong-toi-ky-nguyen-moi",
        #         "dan-sinh",
        #         "lao-dong-viec-lam",
        #         "giao-thong",
        #         "quy-hy-vong",
        #     ],
        # ),
        # (
        #     "the-gioi",
        #     [
        #         "phan-tich",
        #         "tu-lieu",
        #         "quan-su",
        #         "cuoc-song-do-day",
        #         "nguoi-viet-5-chau",
        #         "bac-my",
        #     ],
        # ),
        # (
        #     "kinh-doanh",
        #     [
        #         "net-zero",
        #         "quoc-te",
        #         "doanh-nghiep",
        #         "chung-khoan",
        #         "ebank",
        #         "vi-mo",
        #         "tien-cua-toi",
        #         "hang-hoa",
        #         "doanh-nghiep-vuon-minh",
        #     ],
        # ),
        # (
        #     "khoa-hoc-cong-nghe",
        #     [
        #         "bo-khoa-hoc-va-cong-nghe",
        #         "chuyen-doi-so",
        #         "doi-moi-sang-tao",
        #         "ai",
        #         "vu-tru",
        #         "the-gioi-tu-nhien",
        #         "thiet-bi",
        #         "cua-so-tri-thuc",
        #     ],
        # ),
        # (
        #     "goc-nhin",
        #     [
        #         "chinh-tri-chinh-sach",
        #         "y-te-suc-khoe",
        #         "kinh-doanh-quan-tri",
        #         "giao-duc-tri-thuc",
        #         "moi-truong",
        #         "van-hoa-loi-song",
        #         "tac-gia",
        #     ],
        # ),
        # (
        #     "bat-dong-san",
        #     ["chinh-sach", "thi-truong", "du-an", "khong-gian-song", "tu-van"],
        # ),
        # (
        #     "suc-khoe",
        #     ["tin-tuc", "cac-benh", "song-khoe", "vaccine"],
        # ),
        # (
        #     "the-thao",
        #     [
        #         "bong-da",
        #         "tennis",
        #         "cac-mon-khac",
        #         "hau-truong",
        #         "photo",
        #         "video",
        #     ],
        # ),
        # (
        #     "giai-tri",
        #     [
        #      "gioi-sao", "phim", "nhac", "thoi-trang", "lam-dep", "san-khau-my-thuat"
        #     ],
        # ),
        # (
        #     "phap-luat",
        #     ["ho-so-pha-an", "tu-van", "video"],
        # ),
        # (
        #     "giao-duc",
        #     [
        #         "tin-tuc",
        #         "tuyen-sinh",
        #         "chan-dung",
        #         "du-hoc",
        #         "thao-luan",
        #         "hoc-tieng-anh",
        #         "giao-duc-40",
        #     ],
        # ),
        # (
        #     "doi-song",
        #     ["nhip-song", "to-am", "bai-hoc-song", "tieu-dung"],
        # ),
        # (
        #     "oto-xe-may",
        #     ["xe-dien",
        #     ],
        # ),
        # (
        #     "du-lich",
        #     ["diem-den", "am-thuc", "dau-chan",],
        # ),
        (
            "thu-gian",
            ["cuoi", "do-vui", "chuyen-la", "crossword", "thu-cung"],
        ),
    ]

    previous_group = start
    for cat_slug, sub_slugs in category_subcate:
        with TaskGroup(group_id=f"{cat_slug}_subtasks_reset") as tg:
            prev = None
            for sub_slug in sub_slugs:
                restart = make_restart_task(cat_slug, sub_slug)
                extract = make_extract_task(cat_slug, sub_slug)
                restart >> extract
                if prev:
                    gap = make_gap_task(f"wait_after_{prev.task_id}", gap_seconds=10)
                    prev >> gap >> restart
                prev = extract

        gap_after_group = make_gap_task(f"wait_after_{cat_slug}_group_reset", gap_seconds=15)
        previous_group >> tg >> gap_after_group
        previous_group = gap_after_group
