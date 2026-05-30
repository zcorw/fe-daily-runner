from __future__ import annotations

import re
import sqlite3
import sys
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from html import unescape
from pathlib import Path
from typing import Iterable
from urllib.parse import urljoin
from urllib.request import Request, urlopen


ROOT = Path(__file__).resolve().parents[1]
SOURCE_YML = ROOT / "sources" / "fe_siken_07_haru_top_nav.yml"
DB_PATH = ROOT / "data" / "fe_siken_questions.sqlite"
USER_AGENT = "Codex FE Study Scraper/1.0"


@dataclass(frozen=True)
class SourcePage:
    text: str
    url: str


@dataclass(frozen=True)
class QuestionRow:
    source_text: str
    page_url: str
    exam_part: str
    question_no: str
    topic: str
    category: str
    url: str


def normalize_text(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def strip_tags(html: str) -> str:
    html = re.sub(r"<br\s*/?>", " ", html, flags=re.IGNORECASE)
    html = re.sub(r"<[^>]+>", "", html)
    return normalize_text(unescape(html))


def load_source_pages(path: Path) -> list[SourcePage]:
    text = path.read_text(encoding="utf-8")
    pattern = re.compile(r'- text:\s*"([^"]+)"\s*\n\s*url:\s*"([^"]+)"')
    pages = [SourcePage(label, url) for label, url in pattern.findall(text)]
    if not pages:
        raise RuntimeError(f"No links found in {path}")
    return pages


def fetch_html(url: str) -> str:
    req = Request(url, headers={"User-Agent": USER_AGENT})
    with urlopen(req, timeout=30) as resp:
        raw = resp.read()
        charset = resp.headers.get_content_charset() or "utf-8"
    try:
        return raw.decode(charset)
    except UnicodeDecodeError:
        return raw.decode("cp932", errors="replace")


def parse_questions(page: SourcePage, html: str) -> Iterable[QuestionRow]:
    block_pattern = re.compile(
        r"<!--qtable\d*\s+start-->(.*?)<!--qtable\d*\s+end-->",
        flags=re.IGNORECASE | re.DOTALL,
    )

    for match in block_pattern.finditer(html):
        block = match.group(1)
        exam_part = infer_exam_part(html[: match.start()])
        row_pattern = re.compile(
            r'<tr><td><a\s+href="([^"]+)">([^<]+)</a><td>(.*?)<td>(.*?)<td>',
            flags=re.IGNORECASE | re.DOTALL,
        )
        for href, question_no, topic_html, category_html in row_pattern.findall(block):
            question_no = strip_tags(question_no)
            topic = strip_tags(topic_html)
            category = strip_tags(category_html)
            if not topic or not category:
                continue
            yield QuestionRow(
                source_text=page.text,
                page_url=page.url,
                exam_part=exam_part,
                question_no=question_no,
                topic=topic,
                category=category,
                url=urljoin(page.url, href),
            )


def infer_exam_part(prefix_html: str) -> str:
    h2_pattern = re.compile(r"<h2\b([^>]*)>(.*?)</h2>", flags=re.IGNORECASE | re.DOTALL)
    h2s = list(h2_pattern.finditer(prefix_html))
    if not h2s:
        return "科目A"

    attrs = h2s[-1].group(1)
    heading = strip_tags(h2s[-1].group(2))
    if re.search(r'id=["\']pm["\']', attrs, flags=re.IGNORECASE):
        return "科目B"
    if re.search(r'id=["\']am["\']', attrs, flags=re.IGNORECASE):
        return "科目A"
    if "科目B" in heading or "午後" in heading:
        return "科目B"
    return "科目A"


def init_db(conn: sqlite3.Connection) -> None:
    conn.executescript(
        """
        DROP TABLE IF EXISTS questions;
        DROP TABLE IF EXISTS source_pages;

        CREATE TABLE source_pages (
            id INTEGER PRIMARY KEY,
            label TEXT NOT NULL,
            url TEXT NOT NULL UNIQUE,
            scraped_at TEXT NOT NULL
        );

        CREATE TABLE questions (
            id INTEGER PRIMARY KEY,
            source_page_label TEXT NOT NULL,
            source_page_url TEXT NOT NULL,
            exam_part TEXT NOT NULL,
            question_no TEXT NOT NULL,
            topic TEXT NOT NULL,
            category TEXT NOT NULL,
            url TEXT NOT NULL UNIQUE,
            scraped_at TEXT NOT NULL
        );

        CREATE INDEX idx_questions_exam_part ON questions(exam_part);
        CREATE INDEX idx_questions_category ON questions(category);
        CREATE INDEX idx_questions_source_page ON questions(source_page_label);

        CREATE TABLE IF NOT EXISTS question_details (
            question_url TEXT PRIMARY KEY,
            question_text TEXT NOT NULL,
            question_html TEXT NOT NULL DEFAULT '',
            choices_json TEXT NOT NULL,
            choices_html_json TEXT NOT NULL DEFAULT '{}',
            answer TEXT NOT NULL,
            explanation TEXT NOT NULL,
            explanation_html TEXT NOT NULL DEFAULT '',
            images_json TEXT NOT NULL DEFAULT '[]',
            has_images INTEGER NOT NULL DEFAULT 0,
            fetched_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS question_assets (
            id INTEGER PRIMARY KEY,
            question_url TEXT NOT NULL,
            section TEXT NOT NULL,
            choice_label TEXT,
            asset_type TEXT NOT NULL,
            url TEXT NOT NULL,
            local_path TEXT NOT NULL DEFAULT '',
            public_path TEXT NOT NULL DEFAULT '',
            alt TEXT,
            width TEXT,
            height TEXT,
            order_index INTEGER NOT NULL,
            fetched_at TEXT NOT NULL,
            FOREIGN KEY(question_url) REFERENCES question_details(question_url)
        );

        CREATE INDEX IF NOT EXISTS idx_question_assets_question_url
            ON question_assets(question_url);
        """
    )
    columns = {row[1] for row in conn.execute("PRAGMA table_info(question_details)")}
    migrations = {
        "question_html": "ALTER TABLE question_details ADD COLUMN question_html TEXT NOT NULL DEFAULT ''",
        "choices_html_json": "ALTER TABLE question_details ADD COLUMN choices_html_json TEXT NOT NULL DEFAULT '{}'",
        "explanation_html": "ALTER TABLE question_details ADD COLUMN explanation_html TEXT NOT NULL DEFAULT ''",
        "images_json": "ALTER TABLE question_details ADD COLUMN images_json TEXT NOT NULL DEFAULT '[]'",
        "has_images": "ALTER TABLE question_details ADD COLUMN has_images INTEGER NOT NULL DEFAULT 0",
    }
    for column, statement in migrations.items():
        if column not in columns:
            conn.execute(statement)
    asset_columns = {row[1] for row in conn.execute("PRAGMA table_info(question_assets)")}
    asset_migrations = {
        "local_path": "ALTER TABLE question_assets ADD COLUMN local_path TEXT NOT NULL DEFAULT ''",
        "public_path": "ALTER TABLE question_assets ADD COLUMN public_path TEXT NOT NULL DEFAULT ''",
    }
    for column, statement in asset_migrations.items():
        if column not in asset_columns:
            conn.execute(statement)


def main() -> int:
    pages = load_source_pages(SOURCE_YML)
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    scraped_at = datetime.now(timezone.utc).isoformat()

    with sqlite3.connect(DB_PATH) as conn:
        init_db(conn)
        total = 0
        for index, page in enumerate(pages, start=1):
            print(f"[{index}/{len(pages)}] {page.text} {page.url}", flush=True)
            html = fetch_html(page.url)
            rows = list(parse_questions(page, html))
            conn.execute(
                "INSERT INTO source_pages(label, url, scraped_at) VALUES (?, ?, ?)",
                (page.text, page.url, scraped_at),
            )
            conn.executemany(
                """
                INSERT INTO questions(
                    source_page_label, source_page_url, exam_part, question_no,
                    topic, category, url, scraped_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        row.source_text,
                        row.page_url,
                        row.exam_part,
                        row.question_no,
                        row.topic,
                        row.category,
                        row.url,
                        scraped_at,
                    )
                    for row in rows
                ],
            )
            total += len(rows)
            time.sleep(0.2)

    print(f"Wrote {total} questions from {len(pages)} pages to {DB_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
