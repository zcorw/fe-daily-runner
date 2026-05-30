from __future__ import annotations

import argparse
import random
import sqlite3
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from fetch_fe_siken_question_detail import DB_PATH, ensure_table, upsert_detail


ROOT = Path(__file__).resolve().parents[1]
LOG_PATH = ROOT / "logs" / "scrape" / "fe_siken_question_detail_failures.log"
EXAM_PART_A = "\u79d1\u76eeA"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Fetch missing FE question details from fe-siken.com with a conservative delay."
    )
    parser.add_argument("--delay", type=float, default=3.0, help="Base delay between requests in seconds.")
    parser.add_argument("--jitter", type=float, default=0.8, help="Random extra delay in seconds.")
    parser.add_argument("--limit", type=int, default=0, help="Maximum questions to fetch. 0 means no limit.")
    parser.add_argument("--start-after", default="", help="Skip URLs up to and including this URL.")
    return parser.parse_args()


def missing_urls(conn: sqlite3.Connection, start_after: str = "") -> list[str]:
    rows = conn.execute(
        """
        SELECT q.url
        FROM questions q
        LEFT JOIN question_details d ON d.question_url = q.url
        WHERE q.exam_part = ?
          AND d.question_url IS NULL
        ORDER BY q.source_page_label DESC, q.question_no
        """,
        (EXAM_PART_A,),
    ).fetchall()
    urls = [row[0] for row in rows]
    if start_after and start_after in urls:
        return urls[urls.index(start_after) + 1 :]
    return urls


def log_failure(url: str, error: Exception) -> None:
    LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now(timezone.utc).isoformat()
    with LOG_PATH.open("a", encoding="utf-8") as fh:
        fh.write(f"{timestamp}\t{url}\t{type(error).__name__}: {error}\n")


def main() -> int:
    args = parse_args()
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)

    with sqlite3.connect(DB_PATH) as conn:
        ensure_table(conn)
        urls = missing_urls(conn, args.start_after)
        if args.limit > 0:
            urls = urls[: args.limit]

        total = len(urls)
        print(f"Missing 科目A details selected: {total}", flush=True)
        success = 0
        failed = 0
        for index, url in enumerate(urls, start=1):
            try:
                upsert_detail(conn, url)
                conn.commit()
                success += 1
                print(f"[{index}/{total}] OK {url}", flush=True)
            except Exception as exc:  # Keep the batch resumable across unusual page shapes.
                conn.rollback()
                failed += 1
                log_failure(url, exc)
                print(f"[{index}/{total}] FAIL {url} :: {type(exc).__name__}: {exc}", flush=True)

            if index < total:
                time.sleep(args.delay + random.uniform(0, args.jitter))

    print(f"Done. success={success} failed={failed}", flush=True)
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
