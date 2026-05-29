from __future__ import annotations

import json
import re
import sqlite3
import sys
from datetime import datetime, timezone
from html import unescape
from pathlib import Path
from urllib.request import Request, urlopen


ROOT = Path(__file__).resolve().parents[1]
DB_PATH = ROOT / "data" / "fe_siken_questions.sqlite"
USER_AGENT = "Codex FE Study Detail Scraper/1.0"


def normalize_text(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def strip_tags(html: str) -> str:
    html = re.sub(r"<br\s*/?>", "\n", html, flags=re.IGNORECASE)
    html = re.sub(r"</li\s*>", "\n", html, flags=re.IGNORECASE)
    html = re.sub(r"<[^>]+>", "", html)
    return normalize_text(unescape(html))


def fetch_html(url: str) -> str:
    req = Request(url, headers={"User-Agent": USER_AGENT})
    with urlopen(req, timeout=30) as resp:
        raw = resp.read()
        charset = resp.headers.get_content_charset() or "utf-8"
    try:
        return raw.decode(charset)
    except UnicodeDecodeError:
        return raw.decode("cp932", errors="replace")


def extract_one(pattern: str, html: str, field_name: str) -> str:
    match = re.search(pattern, html, flags=re.IGNORECASE | re.DOTALL)
    if not match:
        raise RuntimeError(f"Could not extract {field_name}")
    return strip_tags(match.group(1))


def parse_detail(html: str) -> tuple[str, dict[str, str], str, str]:
    question_text = extract_one(r'<div\s+id="mondai">(.*?)</div>', html, "question_text")
    answer = extract_one(r'<span\s+id="answerChar">(.*?)</span>', html, "answer")
    explanation = extract_one(r'<div[^>]+id="kaisetsu"[^>]*>(.*?)</div>', html, "explanation")

    choices: dict[str, str] = {}
    for key, label in [("a", "ア"), ("i", "イ"), ("u", "ウ"), ("e", "エ"), ("o", "オ")]:
        match = re.search(
            rf'<span\s+id="select_{key}">(.*?)</span>',
            html,
            flags=re.IGNORECASE | re.DOTALL,
        )
        if match:
            choices[label] = strip_tags(match.group(1))

    if not choices:
        raise RuntimeError("Could not extract choices")
    return question_text, choices, answer, explanation


def ensure_table(conn: sqlite3.Connection) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS question_details (
            question_url TEXT PRIMARY KEY,
            question_text TEXT NOT NULL,
            choices_json TEXT NOT NULL,
            answer TEXT NOT NULL,
            explanation TEXT NOT NULL,
            fetched_at TEXT NOT NULL
        )
        """
    )


def upsert_detail(conn: sqlite3.Connection, url: str) -> None:
    html = fetch_html(url)
    question_text, choices, answer, explanation = parse_detail(html)
    conn.execute(
        """
        INSERT INTO question_details(
            question_url, question_text, choices_json, answer, explanation, fetched_at
        ) VALUES (?, ?, ?, ?, ?, ?)
        ON CONFLICT(question_url) DO UPDATE SET
            question_text = excluded.question_text,
            choices_json = excluded.choices_json,
            answer = excluded.answer,
            explanation = excluded.explanation,
            fetched_at = excluded.fetched_at
        """,
        (
            url,
            question_text,
            json.dumps(choices, ensure_ascii=False, sort_keys=True),
            answer,
            explanation,
            datetime.now(timezone.utc).isoformat(),
        ),
    )


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print("Usage: python scripts/fetch_fe_siken_question_detail.py QUESTION_URL", file=sys.stderr)
        return 2

    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(DB_PATH) as conn:
        ensure_table(conn)
        upsert_detail(conn, argv[1])
    print(f"Recorded detail for {argv[1]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
