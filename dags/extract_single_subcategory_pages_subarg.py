import json
import os
import time
from datetime import datetime
from multiprocessing import Pool
from pathlib import Path
from urllib.parse import urlparse
from typing import List, Optional, Tuple

import requests
from selenium import webdriver
from selenium.common.exceptions import (
    ElementClickInterceptedException,
    TimeoutException,
    WebDriverException,
)
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

SELENIUM_ENDPOINT = os.getenv("SELENIUM_ENDPOINT", "http://selenium-hub:4444/wd/hub")
SELENIUM_WAIT_SECONDS = int(os.getenv("SELENIUM_WAIT_SECONDS", "120"))

# Paths inside the Airflow container (mapped from host ./data -> /opt/airflow/data)
DATA_ROOT = Path("/opt/airflow/data")
CATEGORY_FILE = DATA_ROOT / "json" / "category_subcategory_urls.json"
OUTPUT_ROOT = DATA_ROOT / "json"
LOG_DIR = Path("/opt/airflow/logs")


def slug_from_url(url: str) -> str:
    parts = [p for p in urlparse(url).path.split("/") if p]
    return parts[-1] if parts else "home"


def cleanup_stale_sessions():
    """Best-effort cleanup of any leftover Selenium sessions to free grid slots."""
    try:
        base = SELENIUM_ENDPOINT.rsplit("/wd/hub", 1)[0]
        resp = requests.get(f"{base}/wd/hub/sessions", timeout=5)
        resp.raise_for_status()
        sessions = resp.json().get("value", []) or []
        for s in sessions:
            sid = s.get("id") or s.get("sessionId")
            if not sid:
                continue
            try:
                requests.delete(f"{base}/wd/hub/session/{sid}", timeout=5)
                print(f"Closed stale session {sid}")
            except Exception as exc:  # noqa: BLE001
                print(f"Could not close session {sid}: {exc}")
    except Exception as exc:  # noqa: BLE001
        print(f"Session cleanup skipped: {exc}")


def wait_for_selenium(max_attempts: int = SELENIUM_WAIT_SECONDS, delay: float = 1.0) -> None:
    """Wait for Selenium endpoint to be reachable before creating driver."""
    base = SELENIUM_ENDPOINT
    for attempt in range(1, max_attempts + 1):
        try:
            resp = requests.get(base, timeout=5)
            if resp.status_code < 500:
                print(f"Selenium reachable on attempt {attempt}")
                return
        except Exception:
            pass
        print(f"Selenium not ready (attempt {attempt}); sleeping {delay}s")
        time.sleep(delay)
    raise RuntimeError(f"Selenium endpoint not reachable after {max_attempts} attempts: {base}")


def config_driver() -> webdriver.Remote:
    """Configure a remote Chrome driver running in the Selenium container."""
    options = webdriver.ChromeOptions()
    options.add_argument("--headless=new")
    options.add_argument("--disable-gpu")
    options.add_argument("--no-sandbox")
    options.add_argument("--enable-unsafe-swiftshader")
    options.add_argument("--use-angle=swiftshader")
    options.add_argument("--use-gl=swiftshader")
    options.add_argument("--disable-webgl")
    options.add_argument("--disable-3d-apis")
    options.add_argument("--disable-accelerated-2d-canvas")
    options.add_argument("--log-level=3")
    prefs = {
        "profile.managed_default_content_settings.images": 2,
        "profile.managed_default_content_settings.stylesheets": 2,
        "profile.default_content_setting_values.notifications": 2,
        "profile.managed_default_content_settings.javascript": 1,
    }
    options.add_experimental_option("prefs", prefs)
    wait_for_selenium(max_attempts=SELENIUM_WAIT_SECONDS, delay=1.0)
    return webdriver.Remote(command_executor=SELENIUM_ENDPOINT, options=options)


def save_page_urls(page_urls: dict, out_path: Path):
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(page_urls, f, ensure_ascii=False, indent=2)


def collect_pages(
    driver: webdriver.Remote,
    start_url: str,
    css_selector: str = "div.button-page > a.next-page",
) -> dict:
    wait = WebDriverWait(driver, 3)
    current_url = start_url
    driver.get(current_url)
    clicks = 1
    pages = {"p1": start_url}
    print(f"  Start at {start_url}")
    while True:
        try:
            button = wait.until(EC.element_to_be_clickable((By.CSS_SELECTOR, css_selector)))
            next_url = button.get_attribute("href")
            if not next_url or next_url in pages.values():
                print("  No further next-page link; stopping.")
                break
            clicks += 1
            pages[f"p{clicks}"] = next_url
            print(f"  Captured page p{clicks}: {next_url}")
            current_url = next_url
            driver.get(current_url)
            time.sleep(0.2)
        except TimeoutException:
            print("  Timeout waiting for next-page button; stopping.")
            break
        except WebDriverException as exc:
            if "tab crashed" in str(exc).lower():
                print(f"  Tab crashed at {current_url}; retrying load once.")
                try:
                    driver.get(current_url)
                    continue
                except WebDriverException as retry_exc:  # noqa: PERF203
                    print(f"  Retry failed: {retry_exc}")
            print(f"  Driver issue after {clicks} pages: {exc}")
            break
        except Exception as exc:  # noqa: BLE001
            print(f"  Error after {clicks} pages: {exc}")
            break
    return pages


def process_subcategory(task: Tuple[str, str, str]) -> str:
    """Worker to collect pages for one subcategory."""
    cat_slug, sub_slug, sub_url = task
    driver = config_driver()
    try:
        print(f"Collecting pages for {cat_slug}/{sub_slug}")
        pages = collect_pages(driver, sub_url)
        out_path = OUTPUT_ROOT / cat_slug / sub_slug / "summary" / "page_urls.json"
        save_page_urls(pages, out_path)
        print(f"Saved {len(pages)} pages to {out_path}")
        return sub_slug
    finally:
        try:
            driver.quit()
        except Exception:
            pass


def build_tasks(target_cat_slug: Optional[str], target_sub_slug: Optional[str]) -> List[Tuple[str, str, str]]:
    if not CATEGORY_FILE.exists():
        print(f"Missing category file: {CATEGORY_FILE}")
        return []
    with open(CATEGORY_FILE, "r", encoding="utf-8") as f:
        categories = json.load(f)

    tasks: List[Tuple[str, str, str]] = []
    for entry in categories:
        cat_slug = slug_from_url(entry.get("url", "")) or slug_from_url(entry.get("category", ""))
        if target_cat_slug and cat_slug != target_cat_slug:
            continue
        for sub in entry.get("subcategory") or []:
            sub_url = sub.get("url")
            if not sub_url:
                continue
            sub_slug = slug_from_url(sub_url)
            if target_sub_slug and sub_slug != target_sub_slug:
                continue
            tasks.append((cat_slug, sub_slug, sub_url))
    return tasks


def main(target_cat_slug: Optional[str], target_sub_slug: Optional[str]) -> int:
    cleanup_stale_sessions()
    tasks = build_tasks(target_cat_slug, target_sub_slug)
    if not tasks:
        print("No tasks to process.")
        return 1

    start = time.perf_counter()
    with Pool() as pool:
        pool.map(process_subcategory, tasks)
    elapsed = time.perf_counter() - start

    LOG_DIR.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().isoformat()
    with open(LOG_DIR / "collect_pages_mp_log.txt", "a", encoding="utf-8") as f:
        f.write(
            f"[{ts}] processed {len(tasks)} subcategories in {elapsed:.2f}s "
            f"(category={target_cat_slug}, subcategory={target_sub_slug})\n"
        )
    print(f"Done in {elapsed:.2f}s")
    return 0


if __name__ == "__main__":
    import sys
    import argparse

    parser = argparse.ArgumentParser(description="Collect page URLs for subcategories (multiprocess).")
    parser.add_argument("category", nargs="?", help="Category slug to filter (e.g., thoi-su). If omitted, all categories.")
    parser.add_argument("subcategory", nargs="?", help="Optional subcategory slug to filter.")
    args = parser.parse_args()

    sys.exit(main(args.category, args.subcategory))
