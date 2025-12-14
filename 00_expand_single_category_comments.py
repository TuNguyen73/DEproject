from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import (
    TimeoutException,
    ElementClickInterceptedException,
    WebDriverException,
    StaleElementReferenceException,
)
import time
from datetime import datetime
from pathlib import Path
import json
import multiprocessing
import argparse


def config_driver(detach: bool = True) -> webdriver.ChromeOptions:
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
    if detach:
        options.add_experimental_option("detach", True)
    prefs = {
        "profile.managed_default_content_settings.images": 2,
        "profile.managed_default_content_settings.stylesheets": 2,
        "profile.default_content_setting_values.notifications": 2,
        "profile.managed_default_content_settings.javascript": 1,
    }
    options.add_experimental_option("prefs", prefs)
    return options


def click_all_show_more(driver: webdriver.Chrome, wait: WebDriverWait, css_selector: str = "a#show_more_coment"):
    clicks = 0
    while True:
        try:
            button = wait.until(EC.element_to_be_clickable((By.CSS_SELECTOR, css_selector)))
            driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", button)
            time.sleep(0.1)
            try:
                button.click()
            except ElementClickInterceptedException:
                driver.execute_script("arguments[0].click();", button)
            clicks += 1
            time.sleep(0.4)
        except TimeoutException:
            break
        except WebDriverException as exc:
            print(f"WebDriver session issue after {clicks} clicks: {exc}")
            break
        except Exception as exc:
            print(f"Stopping clicks after {clicks} due to error: {exc}")
            break


def click_show_full_comment(driver: webdriver.Chrome, wait: WebDriverWait, css_selector: str = "a.icon_show_full_comment"):
    try:
        buttons = wait.until(EC.presence_of_all_elements_located((By.CSS_SELECTOR, css_selector)))
    except TimeoutException:
        return
    for btn in buttons:
        try:
            driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", btn)
            time.sleep(0.05)
            try:
                btn.click()
            except ElementClickInterceptedException:
                driver.execute_script("arguments[0].click();", btn)
        except StaleElementReferenceException:
            continue
        except WebDriverException as exc:
            print(f"Stopped clicking full comments due to: {exc}")
            break


def click_show_all_reply(driver: webdriver.Chrome, wait: WebDriverWait, css_selector: str = "a.view_all_reply"):
    try:
        buttons = wait.until(EC.presence_of_all_elements_located((By.CSS_SELECTOR, css_selector)))
    except TimeoutException:
        return
    for btn in buttons:
        try:
            driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", btn)
            time.sleep(0.05)
            try:
                btn.click()
            except ElementClickInterceptedException:
                driver.execute_script("arguments[0].click();", btn)
        except StaleElementReferenceException:
            continue
        except WebDriverException as exc:
            print(f"Stopped clicking replies due to: {exc}")
            break


def extract_page_source(driver: webdriver.Chrome) -> str:
    return driver.page_source


def save_page_source(html: str, filename: Path) -> None:
    filename.parent.mkdir(parents=True, exist_ok=True)
    with open(filename, "w", encoding="utf-8") as f:
        f.write(html)


def process_article(url: str, out_file: Path, keep_browser_open: bool = False):
    driver = webdriver.Chrome(options=config_driver(detach=keep_browser_open))
    wait = WebDriverWait(driver, 10)
    try:
        driver.get(url)
        click_all_show_more(driver, wait)
        click_show_all_reply(driver, wait)
        click_show_full_comment(driver, wait)
        save_page_source(extract_page_source(driver), out_file)
    finally:
        if not keep_browser_open:
            driver.quit()


def main(target_cat_slug: str | None = None, target_sub_slug: str | None = None, page_num: str | None = None):
    start = time.perf_counter()
    pattern = "json/*/*/summary_data/p*.json" if target_cat_slug is None else f"json/{target_cat_slug}/*/summary_data/p*.json"
    summary_json_files = sorted(Path(p) for p in Path(".").glob(pattern))
    if target_sub_slug:
        summary_json_files = [p for p in summary_json_files if p.parts[2] == target_sub_slug]
    if page_num:
        summary_json_files = [p for p in summary_json_files if p.stem == page_num]
    if not summary_json_files:
        print("No summary_data files found for given filters.")
        return
    for summary_json in summary_json_files:
        cat = summary_json.parts[1]
        sub = summary_json.parts[2]
        detail_dir = Path("html") / cat / sub / "detail"
        detail_dir.mkdir(parents=True, exist_ok=True)
        base = summary_json.stem
        with open(summary_json, "r", encoding="utf-8") as f:
            articles = json.load(f)
        tasks = []
        for idx, article in enumerate(articles, start=1):
            url = article.get("url")
            if not url:
                print(f"Skipping {summary_json.name} item {idx}: no url")
                continue
            out_name = f"{base}_a{idx}.html"
            out_path = detail_dir / out_name
            tasks.append((url, out_path))
        if tasks:
            pool_size = max(1, min(multiprocessing.cpu_count(), len(tasks)))
            with multiprocessing.Pool(processes=pool_size) as pool:
                pool.starmap(process_article, tasks)
        time.sleep(5)  # brief pause between subcategories
    elapsed = time.perf_counter() - start
    log_dir = Path("logs")
    log_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().isoformat()
    with open(log_dir / "expand_comments_mp_log.txt", "a", encoding="utf-8") as f:
        f.write(f"[{ts}] category={target_cat_slug} elapsed={elapsed:.2f}s\n")
    print(f"Done in {elapsed:.2f}s")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Expand article comments for a category/subcategory.")
    parser.add_argument("category", nargs="?", help="Category slug (e.g., thoi-su). If omitted, process all.")
    parser.add_argument("subcategory", nargs="?", help="Optional subcategory slug to filter.")
    parser.add_argument("pageNum", nargs="?", help="Optional page stem (e.g., p1) to process a single summary JSON.")
    args = parser.parse_args()
    main(args.category, args.subcategory, args.pageNum)
