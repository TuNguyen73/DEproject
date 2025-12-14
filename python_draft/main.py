import subprocess
import sys
from pathlib import Path


SCRIPTS = [
    "extract_categories.py",
    "extract_subcategory_pages.py",
    "download_subcategory_pages.py",
    "parse_subcategory_summaries.py",
    "expand_article_comments.py",
    "parse_article_details.py",
]


def run_script(script_name: str):
    script_path = Path(script_name)
    if not script_path.exists():
        print(f"Script not found: {script_path}")
        return
    print(f"Running {script_path} ...")
    subprocess.run([sys.executable, str(script_path)], check=True)


def main():
    for script in SCRIPTS:
        run_script(script)
    print("Pipeline complete.")


if __name__ == "__main__":
    main()
