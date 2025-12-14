import json
from pathlib import Path

DEFAULT_INPUT = Path("json") / "goc-nhin" / "authors.json"


def count_authors(path: Path = DEFAULT_INPUT) -> int:
    data = json.loads(path.read_text(encoding="utf-8"))
    return len(data) if isinstance(data, list) else 0


def main():
    import argparse

    parser = argparse.ArgumentParser(description="Count authors in authors.json.")
    parser.add_argument(
        "--input",
        default=str(DEFAULT_INPUT),
        help=f"Path to authors.json (default: {DEFAULT_INPUT})",
    )
    args = parser.parse_args()

    total = count_authors(Path(args.input))
    print(f"Total authors: {total}")


if __name__ == "__main__":
    main()
