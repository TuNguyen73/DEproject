import requests
import json
from pathlib import Path
import multiprocessing
import time
from datetime import datetime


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


def process_page(args):
    cat, sub, page_num, url = args
    if not url or not url.startswith("http"):
        return page_num, False, "invalid url"
    html = extract_article_info(url)
    if html:
        summary_dir = Path("html") / cat / sub / "summary"
        summary_dir.mkdir(parents=True, exist_ok=True)
        save_html(summary_dir / f"{page_num}.html", html)
        return page_num, True, ""
    return page_num, False, "no content"


def main(target_cat_slug: str):
    page_files = sorted(Path("json").glob(f"{target_cat_slug}/*/summary/page_urls.json"))
    if not page_files:
        print(f"No page_urls.json found for category '{target_cat_slug}'.")
        return
    start = time.perf_counter()
    for page_file in page_files:
        json_data = import_json_page_url(page_file)
        cat = page_file.parts[1]
        sub = page_file.parts[2]
        summary_dir = Path("html") / cat / sub / "summary"
        print(f"Importing json file of page urls for {cat}/{sub}.")
        summary_dir.mkdir(parents=True, exist_ok=True)
        items = sorted(json_data.items(), key=lambda x: x[0])
        if len(items) > 1:
            items = items[:-1]  # ignore last item
        tasks = [(cat, sub, page_num, current_url) for page_num, current_url in items]
        with multiprocessing.Pool() as pool:
            for page_num, ok, msg in pool.map(process_page, tasks):
                if ok:
                    print(f"Saved page {page_num}")
                else:
                    print(f"Skip page {page_num}: {msg}")
    elapsed = time.perf_counter() - start
    ts = datetime.now().isoformat()
    log_dir = Path("test")
    log_dir.mkdir(parents=True, exist_ok=True)
    with open(log_dir / "download_mp_log.txt", "a", encoding="utf-8") as f:
        f.write(f"[{ts}] category={target_cat_slug} elapsed={elapsed:.2f}s\n")
    print(f"Done in {elapsed:.2f}s")


if __name__ == "__main__":
    import sys
    if len(sys.argv) < 2:
        print("Usage: python download_single_category_pages.py <category_slug>")
    else:
        main(sys.argv[1])
