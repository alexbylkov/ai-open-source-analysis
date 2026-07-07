from __future__ import annotations

import argparse
import csv
import json
import os
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

REQUIRED_COLUMNS = [
    "name", "organization", "category", "description", "primary_language",
    "stars", "forks", "open_issues", "created_at", "updated_at", "topics",
    "license", "source_url",
]


def github_get(url: str, token: str | None = None) -> dict[str, Any]:
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "ai-open-source-analysis-dataset-builder",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=30) as response:
        return json.loads(response.read().decode("utf-8"))


def fetch_repo(org: str, name: str, category: str, token: str | None = None) -> dict[str, Any]:
    api_url = f"https://api.github.com/repos/{org}/{name}"
    data = github_get(api_url, token=token)
    return {
        "name": data.get("name") or name,
        "organization": data.get("owner", {}).get("login") or org,
        "category": category.strip().lower(),
        "description": data.get("description") or "",
        "primary_language": data.get("language") or "Unknown",
        "stars": int(data.get("stargazers_count") or 0),
        "forks": int(data.get("forks_count") or 0),
        "open_issues": int(data.get("open_issues_count") or 0),
        "created_at": (data.get("created_at") or "")[:10],
        "updated_at": (data.get("updated_at") or "")[:10],
        "topics": ";".join(data.get("topics") or []),
        "license": (data.get("license") or {}).get("spdx_id") or "Unknown",
        "source_url": data.get("html_url") or f"https://github.com/{org}/{name}",
    }


def build_dataset(seed_path: Path, output_path: Path, token: str | None = None, sleep: float = 0.25) -> None:
    rows: list[dict[str, Any]] = []
    failed: list[dict[str, str]] = []
    with seed_path.open(newline="", encoding="utf-8") as f:
        for item in csv.DictReader(f):
            org, name, category = item["organization"], item["name"], item["category"]
            try:
                rows.append(fetch_repo(org, name, category, token=token))
                print(f"OK {org}/{name}")
            except urllib.error.HTTPError as e:
                failed.append({"organization": org, "name": name, "category": category, "error": str(e)})
                print(f"FAIL {org}/{name}: {e}")
            except Exception as e:
                failed.append({"organization": org, "name": name, "category": category, "error": repr(e)})
                print(f"FAIL {org}/{name}: {e!r}")
            time.sleep(sleep)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=REQUIRED_COLUMNS)
        writer.writeheader()
        writer.writerows(rows)

    if failed:
        failed_path = output_path.with_name(output_path.stem + "_failed.csv")
        with failed_path.open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=["organization", "name", "category", "error"])
            writer.writeheader()
            writer.writerows(failed)
        print(f"Saved failed repos to {failed_path}")

    print(f"Saved {len(rows)} rows to {output_path}")
    if len(rows) < 100:
        raise SystemExit("Dataset has fewer than 100 rows. Add more repositories to the seed file or fix failed repos.")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", default="data/repositories_seed.csv")
    parser.add_argument("--output", default="data/raw/projects_raw.csv")
    parser.add_argument("--sleep", type=float, default=0.25)
    args = parser.parse_args()
    token = os.getenv("GITHUB_TOKEN")
    print(token)
    build_dataset(Path(args.seed), Path(args.output), token=token, sleep=args.sleep)


if __name__ == "__main__":
    main()
