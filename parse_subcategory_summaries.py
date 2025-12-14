from bs4 import BeautifulSoup
import json
from pathlib import Path
from glob import glob

SUMMARY_DIRS = [Path(p).parent for p in glob("html/*/*/summary/*.html")]


def list_html_files(directory: Path):
    """Return a sorted list of filenames inside the given directory."""
    if not directory.exists():
        print(f"Directory not found: {directory}")
        return []
    files = sorted([p.name for p in directory.glob("*.html")])
    print(f"Found {len(files)} html files in {directory}")
    return files


def read_html(html_file):
    print(f"Reading {html_file}....")
    with open(html_file, 'r', encoding='utf-8') as f:
        soup = BeautifulSoup(f.read(), "html.parser") 
    return soup


def extract_article_info(soup):
    section_locator = "div#automation_TV0"
    article_locator = section_locator + " " + "article.item-news"

    article_item = soup.select(article_locator)
    
    data = list()
    for item in article_item:
        title_el = item.select_one("h2 a")
        desc_el = item.select_one("p a")
        if not title_el or not desc_el:
            continue
        try:
            image_url = item.select_one("div.thumb-art picture img").attrs["data-src"]
        except KeyError:
            image_url = item.select_one("div.thumb-art picture img").attrs["src"]
        except AttributeError:
            image_url = "N/A"

        article_info = {
            "title": title_el.get_text(strip=True),
            "description": desc_el.get_text(strip=True),
            "url": title_el.attrs.get("href", ""),
            "image_url": image_url
        }
        data.append(article_info)
    return data

def save_json_data(data, fileName):
    json_data = json.dumps(data, indent=4, ensure_ascii=False)
    with open(fileName, 'w', encoding='utf-8') as f:
        f.write(json_data)
    print("Saved to json successfully!")

def main():
    for summary_dir in set(SUMMARY_DIRS):
        html_list = list_html_files(summary_dir)
        if not html_list:
            continue
        cat = summary_dir.parts[1]
        sub = summary_dir.parts[2]
        output_dir = Path("json") / cat / sub / "summary_data"
        output_dir.mkdir(parents=True, exist_ok=True)
        for file in html_list:
            html_file_path = summary_dir / file
            current_page = file.split(".")[0]
            soup = read_html(html_file_path)
            print(f"Processing {file}...")
            data = extract_article_info(soup)
            print(f"Saving json {file}")
            save_json_data(data, output_dir / f"{current_page}.json")

    print("Done")

if __name__=="__main__":
    main()
