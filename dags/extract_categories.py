from selenium import webdriver
from selenium.webdriver.common.by import By
import json
from pathlib import Path
import os

SELENIUM_ENDPOINT = os.getenv("SELENIUM_ENDPOINT", "http://selenium-hub:4444/wd/hub")

DEFAULT_URL = 'https://vnexpress.net/'
OUTPUT_DIR = Path("/opt/airflow/data/json")
OUTPUT = OUTPUT_DIR / "category_subcategory_urls.json"

def config_driver() -> webdriver.Remote:
    """Configure a remote Chrome driver running in the Selenium container."""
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

    # Disable heavy content for SPEED
    prefs = {
        "profile.managed_default_content_settings.images": 2,
        "profile.managed_default_content_settings.stylesheets": 2,
        "profile.default_content_setting_values.notifications": 2,
        "profile.managed_default_content_settings.javascript": 1,
    }
    options.add_experimental_option("prefs", prefs)

    # Use the remote Selenium endpoint (e.g., selenium-chrome service in Docker).
    return webdriver.Remote(
        command_executor=SELENIUM_ENDPOINT,
        options=options,
    )

def extract_category_url():
    driver = config_driver()
    driver.get(DEFAULT_URL)

    category_selectors = driver.find_elements(By.CSS_SELECTOR, "ul.parent.scroll > li")
    category_urls = []
    subcategory_urls = []

    for category in category_selectors:
        category_name = category.find_element(By.CSS_SELECTOR, "a").get_attribute("title")
        if len(category_name) == 0: continue # Remove all-menu item
        if len(category.find_elements(By.TAG_NAME, "ul")) > 0:
            subcategory_selectors = category.find_elements(By.CSS_SELECTOR, "ul > li")
            for subcategory in subcategory_selectors:
                subcategory = {
                    "name": subcategory.find_element(By.CSS_SELECTOR, "a").get_attribute("title"),
                    "url": subcategory.find_element(By.CSS_SELECTOR, "a").get_attribute("href")
                }
                subcategory_urls.append(subcategory)

        category_data = {
            "category": category_name,
            "url": category.find_element(By.CSS_SELECTOR, "a").get_attribute("href"),
            "subcategory": subcategory_urls
        }
        subcategory_urls = []

        category_urls.append(category_data)


    driver.quit()

    return category_urls


def main():
    print("Extracting urls of category and subcategory...")
    json_data = extract_category_url()
    print("Extracted!")

    # # Save them
    print("Saving urls to json...")
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    with open(OUTPUT, "w", encoding="utf-8") as f:
        json.dump(json_data, f, ensure_ascii=False, indent=2)
        
    print(f"Saved urls to {OUTPUT}.")


if __name__ == '__main__':
    main()
