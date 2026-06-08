from __future__ import annotations

import json
import re
import sqlite3
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from html import unescape
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlparse
from urllib.request import Request, urlopen


ROOT = Path(__file__).resolve().parents[1]
DB_PATH = ROOT / "data" / "fe_siken_questions.sqlite"
USER_AGENT = "Codex FE Study Detail Scraper/1.1"
ASSET_ROOT = ROOT / "docs" / "assets" / "fe-siken"


@dataclass(frozen=True)
class Asset:
    section: str
    choice_label: str | None
    asset_type: str
    url: str
    local_path: str
    public_path: str
    alt: str
    width: str
    height: str
    order_index: int

    def as_json(self) -> dict[str, object]:
        return {
            "section": self.section,
            "choice_label": self.choice_label,
            "type": self.asset_type,
            "url": self.url,
            "remote_url": self.url,
            "local_path": self.local_path,
            "public_path": self.public_path,
            "alt": self.alt,
            "width": self.width,
            "height": self.height,
            "order_index": self.order_index,
        }


class FragmentParser(HTMLParser):
    def __init__(self, base_url: str, section: str, choice_label: str | None = None) -> None:
        super().__init__(convert_charrefs=True)
        self.base_url = base_url
        self.section = section
        self.choice_label = choice_label
        self.parts: list[str] = []
        self.assets: list[Asset] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag = tag.lower()
        attr = {key.lower(): value or "" for key, value in attrs}
        if tag == "br":
            self.parts.append("\n")
        elif tag == "sup":
            self.parts.append("^")
        elif tag == "sub":
            self.parts.append("_")
        elif tag in {"div", "p", "li", "tr"} and self.parts:
            self.parts.append("\n")
        elif tag == "img":
            src = attr.get("src", "").strip()
            if not src:
                return
            image_url = urljoin(self.base_url, src)
            local_path, public_path = cache_image(image_url, self.base_url)
            alt = attr.get("alt", "").strip()
            width = attr.get("width", "").strip()
            height = attr.get("height", "").strip()
            asset = Asset(
                section=self.section,
                choice_label=self.choice_label,
                asset_type="image",
                url=image_url,
                local_path=local_path,
                public_path=public_path,
                alt=alt,
                width=width,
                height=height,
                order_index=len(self.assets) + 1,
            )
            self.assets.append(asset)
            label = alt or image_url.rsplit("/", 1)[-1]
            self.parts.append(f"\n![{label}]({public_path})\n")

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() in {"div", "p", "li", "tr", "table"}:
            self.parts.append("\n")

    def handle_data(self, data: str) -> None:
        self.parts.append(data)


def normalize_text(text: str) -> str:
    text = re.sub(r"[ \t\r\f\v]+", " ", text)
    text = re.sub(r" *\n *", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def cache_image(image_url: str, page_url: str) -> tuple[str, str]:
    page_path = urlparse(page_url).path.strip("/").split("/")
    image_path = urlparse(image_url).path.strip("/").split("/")
    if len(page_path) >= 3 and page_path[0] == "kakomon":
        exam_slug = page_path[1]
        question_slug = Path(page_path[-1]).stem
    else:
        exam_slug = "unknown"
        question_slug = Path(urlparse(page_url).path).stem or "unknown"

    filename = image_path[-1] if image_path else Path(urlparse(image_url).path).name
    if not filename:
        filename = "image.png"

    asset_dir = ASSET_ROOT / exam_slug / question_slug
    asset_dir.mkdir(parents=True, exist_ok=True)
    local_file = asset_dir / filename
    if not local_file.exists():
        req = Request(image_url, headers={"User-Agent": USER_AGENT, "Referer": page_url})
        with urlopen(req, timeout=30) as resp:
            local_file.write_bytes(resp.read())

    local_path = local_file.relative_to(ROOT).as_posix()
    public_path = f"/assets/fe-siken/{exam_slug}/{question_slug}/{filename}"
    return local_path, public_path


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


def extract_html(pattern: str, html: str, field_name: str) -> str:
    match = re.search(pattern, html, flags=re.IGNORECASE | re.DOTALL)
    if not match:
        raise RuntimeError(f"Could not extract {field_name}")
    return match.group(1)


def parse_fragment(fragment_html: str, base_url: str, section: str, choice_label: str | None = None) -> tuple[str, list[Asset]]:
    parser = FragmentParser(base_url, section, choice_label)
    parser.feed(fragment_html)
    parser.close()
    return normalize_text(unescape("".join(parser.parts))), parser.assets


def extract_question_html(html: str) -> str:
    start = re.search(r'<div\s+id="mondai">', html, flags=re.IGNORECASE)
    if not start:
        raise RuntimeError("Could not extract question_text")
    end = re.search(r'<div\s+class="ansbg"', html[start.end() :], flags=re.IGNORECASE)
    if not end:
        raise RuntimeError("Could not find choices block after question_text")
    return html[start.end() : start.end() + end.start()].strip()


def parse_detail(
    html: str, url: str
) -> tuple[str, str, dict[str, str], dict[str, str], str, str, str, list[Asset]]:
    question_html = extract_question_html(html)
    question_text, assets = parse_fragment(question_html, url, "question")
    answer = extract_one(r'<span\s+id="answerChar">(.*?)</span>', html, "answer")
    explanation_html = extract_html(r'<div[^>]+id="kaisetsu"[^>]*>(.*?)</div>', html, "explanation")
    explanation, explanation_assets = parse_fragment(explanation_html, url, "explanation")
    assets.extend(explanation_assets)

    choices: dict[str, str] = {}
    choices_html: dict[str, str] = {}
    for key, label in [("a", "ア"), ("i", "イ"), ("u", "ウ"), ("e", "エ"), ("o", "オ")]:
        match = re.search(
            rf'<span\s+id="select_{key}">(.*?)</span>',
            html,
            flags=re.IGNORECASE | re.DOTALL,
        )
        if match:
            choice_html = match.group(1)
            choice_text, choice_assets = parse_fragment(choice_html, url, "choice", label)
            choices[label] = choice_text
            choices_html[label] = choice_html
            assets.extend(choice_assets)

    if not choices:
        choice_block_html = extract_html(
            r'<div\s+class="ansbg"[^>]*>\s*<ul\s+class="selectList[^"]*"[^>]*>(.*?)</ul>\s*</div>',
            html,
            "choices",
        )
        choice_block_text, choice_assets = parse_fragment(choice_block_html, url, "choice")
        assets.extend(choice_assets)
        labels = [
            strip_tags(label_html)
            for label_html in re.findall(
                r'<button\s+class="selectBtn"[^>]*>(.*?)</button>',
                choice_block_html,
                flags=re.IGNORECASE | re.DOTALL,
            )
        ]
        image_markdown = "\n".join(
            f"![{asset.alt or asset.public_path.rsplit('/', 1)[-1]}]({asset.public_path})"
            for asset in choice_assets
        )
        for index, label in enumerate(labels):
            if not label:
                continue
            text = f"選択肢画像を参照（{label}）"
            if index == 0 and image_markdown:
                text = f"{text}\n{image_markdown}"
            elif index == 0 and choice_block_text:
                text = f"{text}\n{choice_block_text}"
            choices[label] = text
            choices_html[label] = choice_block_html

    if not choices:
        raise RuntimeError("Could not extract choices")
    return question_text, question_html, choices, choices_html, answer, explanation, explanation_html, assets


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

    conn.execute(
        """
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
        )
        """
    )
    asset_columns = {row[1] for row in conn.execute("PRAGMA table_info(question_assets)")}
    asset_migrations = {
        "local_path": "ALTER TABLE question_assets ADD COLUMN local_path TEXT NOT NULL DEFAULT ''",
        "public_path": "ALTER TABLE question_assets ADD COLUMN public_path TEXT NOT NULL DEFAULT ''",
    }
    for column, statement in asset_migrations.items():
        if column not in asset_columns:
            conn.execute(statement)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_question_assets_question_url ON question_assets(question_url)")


def upsert_detail(conn: sqlite3.Connection, url: str) -> None:
    html = fetch_html(url)
    question_text, question_html, choices, choices_html, answer, explanation, explanation_html, assets = parse_detail(html, url)
    fetched_at = datetime.now(timezone.utc).isoformat()
    images_json = json.dumps([asset.as_json() for asset in assets], ensure_ascii=False)
    conn.execute(
        """
        INSERT INTO question_details(
            question_url, question_text, question_html, choices_json, choices_html_json,
            answer, explanation, explanation_html, images_json, has_images, fetched_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(question_url) DO UPDATE SET
            question_text = excluded.question_text,
            question_html = excluded.question_html,
            choices_json = excluded.choices_json,
            choices_html_json = excluded.choices_html_json,
            answer = excluded.answer,
            explanation = excluded.explanation,
            explanation_html = excluded.explanation_html,
            images_json = excluded.images_json,
            has_images = excluded.has_images,
            fetched_at = excluded.fetched_at
        """,
        (
            url,
            question_text,
            question_html,
            json.dumps(choices, ensure_ascii=False, sort_keys=True),
            json.dumps(choices_html, ensure_ascii=False, sort_keys=True),
            answer,
            explanation,
            explanation_html,
            images_json,
            1 if assets else 0,
            fetched_at,
        ),
    )
    conn.execute("DELETE FROM question_assets WHERE question_url = ?", (url,))
    conn.executemany(
        """
        INSERT INTO question_assets(
            question_url, section, choice_label, asset_type, url,
            alt, width, height, order_index, fetched_at, local_path, public_path
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        [
            (
                url,
                asset.section,
                asset.choice_label,
                asset.asset_type,
                asset.url,
                asset.alt,
                asset.width,
                asset.height,
                asset.order_index,
                fetched_at,
                asset.local_path,
                asset.public_path,
            )
            for asset in assets
        ],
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
