import requests
import json
from pathlib import Path
from glob import glob

PAGE_URL_FILES = sorted(Path(p) for p in glob("json/*/*/summary/page_urls.json"))


def import_json_page_url(json_file: Path):
    with open(json_file, "r", encoding="utf-8") as f:
        return json.load(f)


def save_html(fileName, html_source):
    print("Saving html file...")
    fileName.parent.mkdir(parents=True, exist_ok=True)
    with open(f"{fileName}","w", encoding="utf-8") as f:
        f.write(html_source)
    print("Saved html file successfully!")


def extract_article_info(url):
    print("Accessing url...")
    url_response = requests.get(url)
    if url_response.status_code == 200:
        content = url_response.text
        print("Extracted html source successfully.")
        return content
    else:
        print(url_response.status_code)
        print("Accessed url unsuccessfully.")
    return

def main():
    for page_file in PAGE_URL_FILES:
        json_data = import_json_page_url(page_file)
        cat = page_file.parts[1]
        sub = page_file.parts[2]
        summary_dir = Path("html") / cat / sub / "summary"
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

        

if __name__=="__main__":
    main()
