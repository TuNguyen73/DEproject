import argparse
import json
import re
from pathlib import Path
from bs4 import BeautifulSoup

INPUT_DIRS = [p.parent for p in Path("html").glob("*/*/detail/*.html")]


def get_text_or_empty(node):
    return node.get_text(" ", strip=True) if node else ""


def clean_comment_text(raw_text: str, speaker: str = "") -> str:
    """Remove speaker name prefix and cleanup whitespace/backslashes."""
    text = raw_text or ""
    text = re.sub(r"(\\n|\\r|\\t|\n|\r|\t|\\)", " ", text).strip()
    if speaker:
        lowered = text.lower()
        name_lower = speaker.strip().lower()
        if lowered.startswith(name_lower):
            text = text[len(speaker) :].strip(" :.,-–—\t")
    return " ".join(text.split())


def extract_title(soup):
    return get_text_or_empty(soup.select_one("h1.title-detail"))


def extract_article_date(soup):
    meta = soup.select_one('meta[itemprop="datePublished"]')
    if meta and meta.has_attr("content"):
        return meta["content"]
    meta = soup.select_one('meta[name="article_updatetime"]')
    if meta and meta.has_attr("content"):
        return meta["content"]
    return ""


def extract_body(soup):
    body = soup.select_one(".fck_detail")
    if not body:
        return ""
    paragraphs = [get_text_or_empty(p) for p in body.select("p")]
    return "\n".join([p for p in paragraphs if p])


def extract_comment_item(item):
    commentator_tag = item.select_one(".txt-name a.nickname")
    commentator = get_text_or_empty(commentator_tag)
    commentator_profile_url = commentator_tag["href"] if commentator_tag and commentator_tag.has_attr("href") else ""

    # Prefer expanded text if present.
    content = item.select_one("p.content_more") or item.select_one("p.content_less") or item.select_one("p")
    comment_text = clean_comment_text(get_text_or_empty(content), commentator)

    comment_date = get_text_or_empty(item.select_one(".time-com"))

    # Interaction count (like/agree). Not always present; fallback to empty string.
    interaction = ""
    count_span = item.select_one(".number, .font_icon, .txt_comlike")
    if count_span:
        interaction = get_text_or_empty(count_span)

    # Replies nested under sub_comment within this item.
    replies = []
    for reply in item.select(".sub_comment .comment_item"):
        replies.append(extract_reply_item(reply))

    return {
        "commentator": commentator,
        "comment_date": comment_date,
        "comment_interaction_count": interaction,
        "commentator_profile_url": commentator_profile_url,
        "comment": comment_text,
        "replies": replies,
    }


def extract_reply_item(reply):
    participant_tag = reply.select_one(".txt-name a.nickname")
    participant = get_text_or_empty(participant_tag)
    participant_profile_url = participant_tag["href"] if participant_tag and participant_tag.has_attr("href") else ""

    content = reply.select_one("p.content_more") or reply.select_one("p.content_less") or reply.select_one("p")
    reply_text = clean_comment_text(get_text_or_empty(content), participant)

    reply_date = get_text_or_empty(reply.select_one(".time-com"))

    interaction = ""
    count_span = reply.select_one(".number, .font_icon, .txt_comlike")
    if count_span:
        interaction = get_text_or_empty(count_span)

    return {
        "participant": participant,
        "reply": reply_text,
        "reply_date": reply_date,
        "reply_interaction_count": interaction,
        "participant_profile_url": participant_profile_url,
    }


def extract_comments(soup):
    comments = []
    for item in soup.select("div.comment_item"):
        # Only take top-level comments (not inside .sub_comment)
        parent = item.find_parent(class_="sub_comment")
        if parent:
            continue
        comments.append(extract_comment_item(item))
    return comments


def extract_file(input_path: Path, output_path: Path):
    with open(input_path, "r", encoding="utf-8") as f:
        soup = BeautifulSoup(f.read(), "html.parser")

    data = {
        "article_title": extract_title(soup),
        "article_body": extract_body(soup),
        "article_date": extract_article_date(soup),
        "article_url": "",
        "article_comments": extract_comments(soup),
    }

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

    print(f"Wrote parsed article to {output_path}")


def main():
    parser = argparse.ArgumentParser(description="Parse article detail HTML files.")
    parser.add_argument("--max-files", type=int, default=None, help="Optional limit on number of HTML files to process.")
    args = parser.parse_args()

    detail_dirs = set(INPUT_DIRS)
    total = 0
    for detail_dir in detail_dirs:
        files = sorted(detail_dir.glob("*.html"))
        print(f"Found {len(files)} html files to process in {detail_dir}.")
        for html_file in files:
            cat = html_file.parts[1]
            sub = html_file.parts[2]
            output_dir = Path("json") / cat / sub / "detail"
            output_dir.mkdir(parents=True, exist_ok=True)
            output_file = output_dir / f"{html_file.stem}.json"
            extract_file(html_file, output_file)
            total += 1
            if args.max_files is not None and total >= args.max_files:
                print(f"Reached max-files limit ({args.max_files}); stopping.")
                print(f"Processed {total} detail files.")
                return
    print(f"Processed {total} detail files.")


if __name__ == "__main__":
    main()
