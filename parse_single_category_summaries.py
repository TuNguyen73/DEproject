from bs4 import BeautifulSoup
import json
from pathlib import Path
from glob import glob


def list_html_files(directory: Path):
    if not directory.exists():
        return []
    return sorted([p.name for p in directory.glob("*.html")])


def read_html(html_file):
    with open(html_file, 'r', encoding='utf-8') as f:
        return BeautifulSoup(f.read(), "html.parser")


def extract_article_info(soup):
    section_locator = "div#automation_TV0"
    article_locator = section_locator + " " + "article.item-news"
    article_item = soup.select(article_locator)
    data = []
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


def main(target_cat_slug: str):
    summary_dirs = [Path(p).parent for p in glob(f"html/{target_cat_slug}/*/summary/*.html")]
    if not summary_dirs:
        print(f"No summary HTMLs found for category '{target_cat_slug}'.")
        return
    for summary_dir in sorted(set(summary_dirs)):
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
            print(f"Processing {html_file_path}...")
            soup = read_html(html_file_path)
            data = extract_article_info(soup)
            save_json_data(data, output_dir / f"{current_page}.json")


if __name__ == "__main__":
    import sys
    if len(sys.argv) < 2:
        print("Usage: python parse_single_category_summaries.py <category_slug>")
    else:
        main(sys.argv[1])
