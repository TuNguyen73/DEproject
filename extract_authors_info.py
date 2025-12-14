import json
from pathlib import Path
from typing import List

import requests
from bs4 import BeautifulSoup

AUTHORS_JSON = Path("json/goc-nhin/authors_copy.json")


def read_authors(path: Path = AUTHORS_JSON) -> List[dict]:
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def fetch_html(url: str) -> str:
    response = requests.get(url)
    if response.status_code != 200:
        raise RuntimeError(f"Failed to fetch {url} (status {response.status_code})")
    return response.text


def extract_article_links(html: str) -> List[str]:
    soup = BeautifulSoup(html, "html.parser")
    anchors = soup.select("article > h3 > a[href]")
    return [a["href"] for a in anchors if a.get("href")]


def save_authors(authors: List[dict], path: Path = AUTHORS_JSON) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(authors, f, ensure_ascii=False, indent=2)


def main() -> None:
    authors = read_authors()
    for author in authors:
        url = author.get("author_url") or author.get("profile_url")
        if not url:
            continue
        try:
            html = fetch_html(url)
            author["author_article_urls"] = extract_article_links(html)
            print(f"Extracted {len(author['author_article_urls'])} links for {url}")
        except Exception as exc:
            print(f"Skipping {url} due to error: {exc}")
    save_authors(authors)


if __name__ == "__main__":
    main()

