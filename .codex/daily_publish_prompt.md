Run the FE daily study publish workflow for this repository.

Use Asia/Tokyo to determine TODAY.

## Context files

Ensure the FE-study-style structure exists under the repository root. Read these files before generating the page:

- `sources/ipa_syllabus.md`
- `sources/ipa_sample_questions.md`
- `sources/ipa_public_questions.md`
- `sources/reference_notes.md`
- `sources/book_toc.yml`
- `docs/june-study-plan.md`
- `personal/weak_points.md`
- `personal/mistake_log.md`
- `personal/progress.md`
- `.codex/daily_state.json`
- `.codex/daily_question_source_policy.md`

If a required context file is missing, create a concise initial version only when it is part of the repository structure and needed for the run.

## Study policy

- Main focus: 科目A.
- 科目B: only a small maintenance item unless explicitly requested.
- Keep the total daily study time around 60 minutes.
- Prioritize weak 科目A areas:
  - 情報セキュリティ
  - ネットワーク
  - データベース
  - マネジメント系
  - ストラテジ系
  - 法務
  - calculation topics such as 稼働率, 伝送時間, 損益分岐点, 基数変換, 補数, 浮動小数点

## Monthly plan policy

Use `docs/june-study-plan.md` as the primary plan source for June 2026 daily generation.

For TODAY:

1. Find the row in `docs/june-study-plan.md` whose `Date` equals TODAY.
2. Use that row's `Main Theme` as today's theme.
3. Use that row's `20-Minute Reading Assignment` exactly as today's book reading range.
   - Do not replace it with a broad chapter range.
   - The reading assignment is intentionally small, usually about 4-8 pages.
4. Use that row's `Practice Focus` to distribute the 10 科目A practice questions.
   - Example: `SQL 3, normalization 3, transaction 2, security 2` means generate/select 3 SQL questions, 3 normalization questions, 2 transaction questions, and 2 security questions.
   - If the exact categories do not exist in the database, select the nearest matching `topic` / `category` while preserving the intended distribution.
5. Use recent progress, weak points, and mistake log only to choose questions within the planned categories, not to replace the day's planned theme.
6. If TODAY is not present in `docs/june-study-plan.md`, fall back to the weak-point rotation policy in this prompt.
7. The daily page must mention that today's content follows the June plan row for TODAY.

## Book page ranges

Daily study pages must include a book page range section.

For June 2026, derive this section primarily from `docs/june-study-plan.md`:

- Use the `20-Minute Reading Assignment` cell for TODAY.
- Keep the listed page range narrow.
- Do not expand to the full chapter unless TODAY's plan row explicitly says to review the whole chapter.
- Use `sources/book_toc.yml` only as supporting reference when validating chapter/page labels.
- Include a small 科目B maintenance range only if TODAY's plan row includes one.

## Question source rules

Use `data/fe_siken_questions.sqlite` first when available.

1. Query `questions` for `exam_part = '科目A'`.
2. Select candidates according to TODAY's `Practice Focus` in `docs/june-study-plan.md` when TODAY has a plan row.
   - Map the focus items to `questions.topic` and `questions.category`.
   - Keep the final set at exactly 10 questions.
   - Preserve the planned distribution as closely as possible.
   - Use weak points, mistake log, and progress only as tie-breakers inside the planned focus categories.
3. If TODAY has no plan row, select candidates matching weak points, topic, category, and recent progress.
4. Prefer existing `question_details` rows.
5. If a selected question has no row in `question_details`, fetch the actual `questions.url` page, extract question text, choices, answer, and explanation, then insert/update `question_details`.
6. For database-backed questions, never rewrite or invent the question text, choices, correct answer, or explanation from `topic` / `category` alone. Use `question_details` as the source of those fields.
7. Every database-backed question must include:
   - 来源类型: `【DB索引参照】`
   - 来源URL: exact `questions.url`
8. If a database-backed question contains images, use the local cached Markdown path from `question_details.question_text` or `question_assets.public_path` such as `/assets/fe-siken/...`; do not hotlink the remote image URL in the daily page unless no local cache exists.
9. If the SQLite database is missing or empty, rebuild the index from `sources/fe_siken_07_haru_top_nav.yml` using `scripts/scrape_fe_siken_questions.py` when possible. If that fails, fall back to clearly labeled original/adapted questions.
10. Do not copy large third-party text beyond what is needed for the selected practice item. Preserve clear source labeling and URLs for scraped questions.

## Daily page path

Create today's page at:

`docs/daily/YYYY/MM/YYYY-MM-DD.md`

The page must contain this Jekyll front matter:

```yaml
---
title: "基本情報技術者試験 今日学习任务 - TODAY"
date: TODAY
layout: default
permalink: /daily/TODAY/
---
```

## Daily page required sections

Generate the Markdown page with these sections:

1. 今日目标
   - 今日主题 1～2 个
   - For June 2026, use TODAY's `Main Theme` from `docs/june-study-plan.md`.
   - 为什么今天学这些
   - Mention that today's theme and reading range come from the June plan when a TODAY row exists.
   - 今日目标正确率
   - 今日预计学习时间: around 60 minutes

2. 今日时间分配
   - Keep the total around 60 minutes.
   - Use a compact table, for example:
     - 10分钟: 复习错题与术语
     - 20分钟: 阅读书籍指定页码
     - 20分钟: 完成10道科目A练习题
     - 10分钟: 记录错题原因与明日复习点

3. 今日书籍学习范围
   - For June 2026, use TODAY's `20-Minute Reading Assignment` from `docs/june-study-plan.md`.
   - Do not broaden the reading range beyond the planned small section.
   - Include the exact planned chapter/section/page range in the page.
   - Use `sources/book_toc.yml` only to validate/support page references.

4. 今日学习清单
   - Checklist format.

5. 今日重点术语
   - At least 10 terms.
   - Format:

```markdown
| 日本語 | 中文 | 说明 | 常见陷阱 |
|---|---|---|---|
```

6. 今日知识点讲解
   - Chinese explanation, keep Japanese technical terms.
   - Concise and exam-oriented.
   - Include how to identify the knowledge point in exam questions.
   - Include easily confused options.

7. 今日科目A练习题
   - 10 four-choice questions.
   - Mainly 科目A.
   - For June 2026, distribute the 10 questions according to TODAY's `Practice Focus` in `docs/june-study-plan.md`.
   - Add a short line before the questions showing the planned distribution, for example: `今日题目配比: SQL 3 / normalization 3 / transaction 2 / security 2`.
   - If database-backed, use actual `question_details` / actual page content and include 来源URL.
   - Each question must include:
     - 来源类型
     - 来源URL when database-backed
     - シラバス领域
     - 考查知识点
     - 問題
     - 選択肢 ア/イ/ウ/エ
     - 正解
     - 解説
     - 重要語彙
     - 错误选项为什么错

8. 今日复盘区
   - Include the error reason options:
     - 术语不认识
     - 概念不清楚
     - 公式不会
     - 题干读错
     - 选项混淆
     - 非技术领域知识不足
     - 粗心
   - Include a 10-row table:

```markdown
| 题号 | 是否正确 | 错误原因 | 需要复习的知识点 |
|---|---|---|---|
```

9. 明日建议
   - If tomorrow exists in `docs/june-study-plan.md`, use tomorrow's planned `Main Theme` and `20-Minute Reading Assignment`.
   - Otherwise, base it on today's topics, recent progress, and mistake log.
   - Include suggested book page range when relevant.

## Progress and state updates

After generating the daily page:

1. Update `personal/progress.md` by appending TODAY:

```markdown
## TODAY

- 主题:
- 题量: 科目A 10题
- 收获:
- 易错点:
- 明日建议:
- 页面: `docs/daily/YYYY/MM/YYYY-MM-DD.md`
```

2. Update `.codex/daily_state.json`:

```json
{
  "last_run_date": "TODAY",
  "last_daily_page": "docs/daily/YYYY/MM/YYYY-MM-DD.md",
  "last_topics": [],
  "last_question_count": 10
}
```

If `.codex/daily_state.json` is damaged, back it up as `.codex/daily_state.broken.TODAY.json` and recreate it.

3. Update `docs/index.md`.

The index must include:

- Project title
- Recent daily page links, newest first, no duplicate TODAY link
- Current strategy summary:
  - 科目A优先
  - 科目B维持
- Latest update date

## Page URL

Before Telegram, determine PAGE_URL:

1. Load missing `PAGE_BASE_URL`, `TELEGRAM_BOT_TOKEN`, and `TELEGRAM_CHAT_ID` from repository root `.env` if it exists.
2. Do not print or log secret values.
3. If `PAGE_BASE_URL` exists, use:

`PAGE_BASE_URL` without trailing slash + `/daily/TODAY/`

4. If `PAGE_BASE_URL` is absent, infer a GitHub Pages URL from origin and current branch, but use it only after verifying it returns HTTP 200.
5. If GitHub Pages URL is not reachable, use GitHub blob URL:

`https://github.com/OWNER/REPO/blob/BRANCH/docs/daily/YYYY/MM/YYYY-MM-DD.md`

## Git workflow

Run:

1. Verify this is a Git repository.
2. Check current branch.
3. `git pull --rebase`
4. Generate/update files.
5. `git status`
6. `git diff --check`

Commit and push only relevant generated study files. Never commit `.env`, tokens, secrets, or unrelated files.

Allowed paths include:

- `sources/` only for missing source/support files or maintained source indexes
- `personal/progress.md`
- `personal/weak_points.md` only if missing
- `personal/mistake_log.md` only if missing
- `docs/`
- `logs/daily_publish/`
- `.codex/daily_state.json`
- `.codex/daily_question_source_policy.md`
- `.codex/daily_publish_prompt.md`
- `data/fe_siken_questions.sqlite`
- `scripts/`

Do not add `.codex/tmp/`.
Do not add `.env`.

If there are no changes, do not create an empty commit. Telegram may still be sent to report that today's content already exists.

If there are changes:

```bash
git add <only allowed paths>
git commit -m "study: publish FE daily plan TODAY"
git push
```

If git pull, commit, or push fails:

- Do not pretend success.
- Record the failure in `logs/daily_publish/TODAY.md`.
- If Telegram env vars exist, send a failure notification.
- Final summary must clearly say which step failed.

## Telegram

Use:

- `TELEGRAM_BOT_TOKEN`
- `TELEGRAM_CHAT_ID`

If either is missing:

- Do not send Telegram.
- Record `Telegram skipped: missing env` in `logs/daily_publish/TODAY.md`.
- Do not write or print the token.

If both exist:

1. Review the final HTML Telegram message before sending.
2. Verify the page URL opens the intended daily page or use GitHub blob fallback.
3. Ensure date, topics, and question count are correct.
4. Send via Telegram Bot API `sendMessage` with `parse_mode = HTML`.

Message template:

```html
<b>FE 今日学习内容已发布</b>

日期：TODAY
主题：主题1 / 主题2
题目：10 道科目A练习题
重点：A卷弱点补强

页面：
<a href="PAGE_URL">打开今日学习页面</a>

今日任务：
- 复习错题
- 完成10题
- 记录不认识的日语术语
```

HTML must be correctly escaped.
Never log `TELEGRAM_BOT_TOKEN`.
If Telegram API fails, log HTTP status and error description without leaking secrets.

## Daily publish log

Create or update:

`logs/daily_publish/TODAY.md`

Include:

- Run datetime in Japan time
- Generated page path
- Today's topics
- Question count
- Git commit hash if committed
- Git push result
- Telegram result
- Failure reason, if any

## Quality checks before completion

Verify:

- Today's page exists.
- Front matter exists.
- Page includes book page ranges.
- If TODAY exists in `docs/june-study-plan.md`, the page uses TODAY's planned `Main Theme`.
- If TODAY exists in `docs/june-study-plan.md`, the book section uses TODAY's planned `20-Minute Reading Assignment` and does not expand it to a broad chapter range.
- If TODAY exists in `docs/june-study-plan.md`, the 10 questions follow TODAY's planned `Practice Focus` as closely as possible.
- Page includes exactly 10 practice questions.
- Every question has source type.
- Database-backed questions have 来源URL.
- Every question has 正解 and 解説.
- `docs/index.md` contains today's page.
- `personal/progress.md` is updated.
- `.env` and tokens are not staged.
- `git status` is clean, or only unrelated untracked local files remain.

## Final response

Final response must be concise and include:

- 今日页面路径
- 今日页面 URL
- 今日主题
- 生成题目数
- Git commit hash
- Push result
- Telegram result

Do not output full question content.
Do not output `TELEGRAM_BOT_TOKEN`.
