import json
import time
from pathlib import Path
from urllib.parse import urlparse

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import (
    TimeoutException,
    ElementClickInterceptedException,
    WebDriverException,
)

CATEGORY_FILE = Path("/data/json") / "category_subcategory_urls.json"
OUTPUT_ROOT = Path("/data/json")


def slug_from_url(url: str) -> str:
    parts = [p for p in urlparse(url).path.split("/") if p]
    return parts[-1] if parts else "home"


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
    prefs = {
        "profile.managed_default_content_settings.images": 2,
        "profile.managed_default_content_settings.stylesheets": 2,
        "profile.default_content_setting_values.notifications": 2,
        "profile.managed_default_content_settings.javascript": 1,
    }
    options.add_experimental_option("prefs", prefs)
    if detach:
        options.add_experimental_option("detach", True)
    return options


def save_page_urls(page_urls: dict, out_path: Path):
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(page_urls, f, ensure_ascii=False, indent=2)


def collect_pages(
    driver: webdriver.Chrome,
    start_url: str,
    css_selector: str = "div.button-page > a.next-page",
) -> dict:
    wait = WebDriverWait(driver, 3)
    driver.get(start_url)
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
            driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", button)
            time.sleep(0.05)
            try:
                button.click()
            except ElementClickInterceptedException:
                driver.execute_script("arguments[0].click();", button)
            clicks += 1
            pages[f"p{clicks}"] = next_url
            print(f"  Captured page p{clicks}: {next_url}")
            time.sleep(0.2)
        except TimeoutException:
            print("  Timeout waiting for next-page button; stopping.")
            break
        except WebDriverException as exc:
            print(f"  Driver issue after {clicks} pages: {exc}")
            break
        except Exception as exc:
            print(f"  Error after {clicks} pages: {exc}")
            break
    return pages


def main(target_cat_slug: str, target_sub_slug: str):
    if not CATEGORY_FILE.exists():
        print(f"Missing category file: {CATEGORY_FILE}")
        return
    with open(CATEGORY_FILE, "r", encoding="utf-8") as f:
        categories = json.load(f)

    driver = webdriver.Chrome(options=config_driver(detach=False))
    try:
        for entry in categories:
            cat_slug = slug_from_url(entry.get("url", "")) or slug_from_url(entry.get("category", ""))
            if cat_slug != target_cat_slug:
                continue
            subcats = entry.get("subcategory") or []
            for sub in subcats:
                sub_url = sub.get("url")
                if not sub_url:
                    continue
                sub_slug = slug_from_url(sub_url)
                if sub_slug != target_sub_slug:
                    continue
                out_path = OUTPUT_ROOT / cat_slug / sub_slug / "summary" / "page_urls.json"
                print(f"Collecting pages for {cat_slug}/{sub_slug}")
                pages = collect_pages(driver, sub_url)
                save_page_urls(pages, out_path)
                print(f"Saved {len(pages)} pages to {out_path}")
    finally:
        driver.quit()


if __name__ == "__main__":
    import sys
    if len(sys.argv) < 3:
        print("Usage: python extract_single_subcategory_pages_subarg.py <category_slug> <subcategory_slug>")
    else:
        main(sys.argv[1], sys.argv[2])
