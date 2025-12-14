import json
from pathlib import Path
from typing import List, Dict

from bs4 import BeautifulSoup

DEFAULT_INPUT = Path("html") / "goc-nhin" / "tac-gia" / "authors.html"
DEFAULT_OUTPUT = Path("json") / "goc-nhin" / "authors.json"


def parse_authors(html_text: str) -> List[Dict[str, str]]:
    """
    Extract author data from the authors page HTML.
    Returns a list of dicts with keys:
    author_name, author_role, author_description, author_url.
    """
    soup = BeautifulSoup(html_text, "html.parser")
    container = soup.select_one(".list-author-container")
    if not container:
        return []

    authors: List[Dict[str, str]] = []
    for item in container.select(".item-news"):
        link = item.select_one("h3.title-news a")
        name = link.get_text(strip=True) if link else ""
        url = link["href"] if link and link.has_attr("href") else ""

        desc_tag = item.select_one("p.description")
        desc = desc_tag.get_text(strip=True) if desc_tag else ""

        authors.append(
            {
                "author_name": name,
                "author_role": desc,
                "author_url": url,
            }
        )
    return authors


def save_json(data, output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    print(f"Saved {len(data)} authors to {output_path}")


def main(input_file: Path = DEFAULT_INPUT, output_file: Path = DEFAULT_OUTPUT) -> None:
    html_text = input_file.read_text(encoding="utf-8", errors="ignore")
    authors = parse_authors(html_text)
    save_json(authors, output_file)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(
        description="Extract author data from authors.html and output JSON."
    )
    parser.add_argument(
        "--input",
        default=str(DEFAULT_INPUT),
        help=f"Path to authors.html (default: {DEFAULT_INPUT})",
    )
    parser.add_argument(
        "--output",
        default=str(DEFAULT_OUTPUT),
        help=f"Where to save the JSON (default: {DEFAULT_OUTPUT})",
    )
    args = parser.parse_args()

    main(Path(args.input), Path(args.output))
