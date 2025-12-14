import json
import os
from pathlib import Path

import requests

DATA_ROOT = Path(os.getenv("DATA_ROOT", "/opt/airflow/data"))
JSON_ROOT = DATA_ROOT / "json"
HTML_ROOT = DATA_ROOT / "html"


def import_json_page_url(json_file: Path):
    with open(json_file, "r", encoding="utf-8") as f:
        return json.load(f)


def save_html(fileName, html_source):
    fileName.parent.mkdir(parents=True, exist_ok=True)
    with open(f"{fileName}", "w", encoding="utf-8") as f:
        f.write(html_source)


def extract_article_info(url):
    url_response = requests.get(url)
    if url_response.status_code == 200:
        return url_response.text
    return None


def main(target_cat_slug: str, json_root: Path = JSON_ROOT, html_root: Path = HTML_ROOT):
    page_files = sorted(json_root.glob(f"{target_cat_slug}/*/summary/page_urls.json"))
    if not page_files:
        print(f"No page_urls.json found for category '{target_cat_slug}' in {json_root}.")
        return
    for page_file in page_files:
        json_data = import_json_page_url(page_file)
        relative_path = page_file.relative_to(json_root)
        cat, sub = relative_path.parts[0], relative_path.parts[1]
        summary_dir = html_root / cat / sub / "summary"
        print(f"Importing json file of page urls for {cat}/{sub}.")
        summary_dir.mkdir(parents=True, exist_ok=True)
        items = sorted(json_data.items(), key=lambda x: x[0])
        if len(items) > 1:
            items = items[:-1]  # ignore last item
        for page_num, current_url in items:
            if not current_url or not current_url.startswith("http"):
                print(f"Skip page {page_num}: invalid url {current_url}")
                continue
            print(f"Extracting from page {page_num}")
            html_content = extract_article_info(current_url)
            if html_content:
                save_html(summary_dir / f"{page_num}.html", html_content)
            else:
                print(f"Skip saving page {page_num}: no content.")


if __name__ == "__main__":
    import sys
    if len(sys.argv) < 2:
        print("Usage: python download_single_category_pages.py <category_slug>")
    else:
        main(sys.argv[1])
