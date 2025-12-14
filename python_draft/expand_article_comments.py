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
from pathlib import Path
import json

SUMMARY_JSON_FILES = list(Path("json").glob("*/*/summary_data/p*.json"))


def config_driver(detach: bool = True) -> webdriver.ChromeOptions:
    """Configure Chrome with optional detach to keep the window open."""
    options = webdriver.ChromeOptions()

    # Fast headless mode
    options.add_argument("--headless=new")
    options.add_argument("--disable-gpu")
    options.add_argument("--no-sandbox")
    # Force software rendering to avoid GPU command buffer errors.
    options.add_argument("--enable-unsafe-swiftshader")
    options.add_argument("--use-angle=swiftshader")
    # Allow software rasterizer so ANGLE/SwiftShader can create shared contexts.
    options.add_argument("--use-gl=swiftshader")
    # Disable WebGL/3D to avoid GPU stalls (ReadPixels) from ads/widgets.
    options.add_argument("--disable-webgl")
    options.add_argument("--disable-3d-apis")
    options.add_argument("--disable-accelerated-2d-canvas")
    # Reduce noisy GPU logs.
    options.add_argument("--log-level=3")

    if detach:
        # Keep the browser window open after the script finishes.
        options.add_experimental_option("detach", True)

    # Disable heavy content for SPEED
    prefs = {
        "profile.managed_default_content_settings.images": 2,
        "profile.managed_default_content_settings.stylesheets": 2,
        "profile.default_content_setting_values.notifications": 2,
        "profile.managed_default_content_settings.javascript": 1,
    }
    options.add_experimental_option("prefs", prefs)

    return options


def click_all_show_more(driver: webdriver.Chrome, wait: WebDriverWait, css_selector: str = "a#show_more_coment"):
    """Click the 'show more comment' button until it disappears."""
    clicks = 0
    while True:
        try:
            button = wait.until(
                EC.element_to_be_clickable((By.CSS_SELECTOR, css_selector))
            )
            # Bring button into view to avoid interception by sticky headers.
            driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", button)
            time.sleep(0.1)
            try:
                button.click()
            except ElementClickInterceptedException:
                # Fallback to JS click if another element overlays it.
                driver.execute_script("arguments[0].click();", button)
            clicks += 1
            time.sleep(0.4)  # let new comments load
        except TimeoutException:
            print(f"No more 'show more comment' button; exiting loop after {clicks} clicks.")
            break
        except WebDriverException as exc:
            print(f"WebDriver session issue after {clicks} clicks: {exc}")
            break
        except Exception as exc:
            print(f"Stopping clicks after {clicks} due to error: {exc}")
            break


def click_show_full_comment(driver: webdriver.Chrome, wait: WebDriverWait, css_selector: str = "a.icon_show_full_comment"):
    """Click all 'show full comment' expanders on the page."""
    try:
        buttons = wait.until(
            EC.presence_of_all_elements_located((By.CSS_SELECTOR, css_selector))
        )
    except TimeoutException:
        print("No 'show full comment' buttons found.")
        return

    clicked = 0
    for btn in buttons:
        try:
            driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", btn)
            time.sleep(0.05)
            try:
                btn.click()
            except ElementClickInterceptedException:
                driver.execute_script("arguments[0].click();", btn)
            clicked += 1
        except StaleElementReferenceException:
            # Skip if the element disappeared after expansion.
            continue
        except WebDriverException as exc:
            print(f"Stopped clicking full comments after {clicked}: {exc}")
            break

    print(f"Clicked {clicked} 'show full comment' buttons.")


def click_show_all_reply(driver: webdriver.Chrome, wait: WebDriverWait, css_selector: str = "a.view_all_reply"):
    """Click all 'view all reply' links on the page."""
    try:
        buttons = wait.until(
            EC.presence_of_all_elements_located((By.CSS_SELECTOR, css_selector))
        )
    except TimeoutException:
        print("No 'view all reply' buttons found.")
        return

    clicked = 0
    for btn in buttons:
        try:
            driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", btn)
            time.sleep(0.05)
            try:
                btn.click()
            except ElementClickInterceptedException:
                driver.execute_script("arguments[0].click();", btn)
            clicked += 1
        except StaleElementReferenceException:
            continue
        except WebDriverException as exc:
            print(f"Stopped clicking replies after {clicked}: {exc}")
            break

    print(f"Clicked {clicked} 'view all reply' buttons.")


def extract_page_source(driver: webdriver.Chrome) -> str:
    """Return current page HTML."""
    return driver.page_source


def save_page_source(html: str, filename: Path) -> None:
    """Save HTML to a file."""
    filename.parent.mkdir(parents=True, exist_ok=True)
    with open(filename, "w", encoding="utf-8") as f:
        f.write(html)
    print(f"Saved page source to {filename}")


def process_article(url: str, out_file: Path, keep_browser_open: bool = False):
    """Load article, expand comments, and save HTML to out_file."""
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


def main():
    for summary_json in SUMMARY_JSON_FILES:
        cat = summary_json.parts[1]
        sub = summary_json.parts[2]
        detail_dir = Path("html") / cat / sub / "detail"
        detail_dir.mkdir(parents=True, exist_ok=True)
        base = summary_json.stem  # e.g., p1
        with open(summary_json, "r", encoding="utf-8") as f:
            articles = json.load(f)
        for idx, article in enumerate(articles, start=1):
            url = article.get("url")
            if not url:
                print(f"Skipping {summary_json.name} item {idx}: no url")
                continue
            out_name = f"{base}_a{idx}.html"
            out_path = detail_dir / out_name
            print(f"Processing {url} -> {out_name}")
            process_article(url, out_path, keep_browser_open=False)


if __name__ == '__main__':
    main()
    print("Successful!")
