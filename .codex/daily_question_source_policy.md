# Daily Question Source Policy

每日 FE 学习内容生成时，优先使用本仓库 SQLite 题库索引：

- 索引数据库: `data/fe_siken_questions.sqlite`
- 题目索引表: `questions`
- 题目详情缓存表: `question_details`
- 索引来源链接: `sources/fe_siken_07_haru_top_nav.yml`
- 书籍目录页码: `sources/book_toc.yml`

## 选题规则

1. 先从 `questions` 表按 `exam_part = '科目A'`、弱点领域、`topic`、`category` 检索候选题。
2. 科目B只少量保持手感，除非用户明确要求，不作为每日主篇幅。
3. 如果候选题在 `question_details` 中已有详情，直接使用缓存的题干、选项、正解、解析。
4. 如果详情未缓存，访问 `questions.url` 对应页面抓取题干、选项、正解、解析，并写入 `question_details`。
5. 每日页面引用这类题目时，来源类型应标为 `【IPA公式参照】` 或明确说明来自 FE 試験ドットコム整理页面，不能伪装成仓库内 IPA 原文。
6. 如果练习题来自 `questions` / `question_details`，每题必须展示 `来源URL: questions.url`，不要只写来源类型。
7. 来自数据库的练习题不得根据 `topic` / `category` 自行改写题干或选项；题干、选项、正解、解析必须读取自 `question_details`，如果没有缓存则先抓取实际 `questions.url` 页面并补录。
8. 每日学习提纲的书籍页码范围必须优先从 `sources/book_toc.yml` 读取，并按今日主题列出 chapter、section、页码范围。

## 可用脚本

- 重建索引: `python scripts/scrape_fe_siken_questions.py`
- 补录单题详情: `python scripts/fetch_fe_siken_question_detail.py QUESTION_URL`
