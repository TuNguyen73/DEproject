import time
from pathlib import Path
from selenium.common.exceptions import TimeoutException
from selenium import webdriver

TARGET_URL = "https://vnexpress.net/goc-nhin/tac-gia"
OUTPUT_FILE = Path("html") / "goc-nhin" / "tac-gia" / "authors.html"


def config_driver(detach: bool = False) -> webdriver.ChromeOptions:
    options = webdriver.ChromeOptions()
    options.add_argument("--headless=new")
    options.add_argument("--disable-gpu")
    options.add_argument("--no-sandbox")
    options.add_argument("--log-level=3")
    prefs = {
        "profile.managed_default_content_settings.images": 2,
        "profile.managed_default_content_settings.stylesheets": 2,
        "profile.default_content_setting_values.notifications": 2,
    }
    options.add_experimental_option("prefs", prefs)
    if detach:
        options.add_experimental_option("detach", True)
    return options


def scroll_to_page_end(
    driver: webdriver.Chrome,
    pause: float = 0.8,
    stable_iterations: int = 3,
    max_scrolls: int = 200,
) -> None:
    """
    Scroll until the page height stops growing or until max_scrolls is reached.
    A small pause lets async content load before measuring the new height.
    """
    last_height = driver.execute_script("return document.body.scrollHeight")
    stable_count = 0

    for _ in range(max_scrolls):
        driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
        time.sleep(pause)
        new_height = driver.execute_script("return document.body.scrollHeight")

        if new_height == last_height:
            stable_count += 1
            if stable_count >= stable_iterations:
                break
        else:
            stable_count = 0
            last_height = new_height

def save_html(content: str, output_file: Path) -> None:
    output_file.parent.mkdir(parents=True, exist_ok=True)
    with open(output_file, "w", encoding="utf-8") as f:
        f.write(content)
    print(f"Saved page source to {output_file}")


def main(
    url: str = TARGET_URL,
    output_file: Path = OUTPUT_FILE,
    keep_browser_open: bool = False,
    post_scroll_wait: float = 15,
):
    driver = webdriver.Chrome(options=config_driver(detach=keep_browser_open))
    try:
        driver.get(url)
        scroll_to_page_end(driver, pause=0.8, stable_iterations=3, max_scrolls=200)
        driver.implicitly_wait(post_scroll_wait)
        print("Finished scrolling.")
        source = driver.page_source
        save_html(source, output_file)

    except TimeoutException as exc:
        print(f"Page did not load in time: {exc}")
    finally:
        if not keep_browser_open:
            driver.quit()
    

if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(
        description="Isolated test runner for scroll_to_page_end."
    )
    parser.add_argument(
        "--url", default=TARGET_URL, help=f"Page to scroll (default: {TARGET_URL})"
    )
    args = parser.parse_args()
    main(args.url)
