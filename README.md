# FE Daily Runner

日本「基本情報技術者試験（FE）」向けの每日学习内容自动发布仓库。

该项目每天生成一份学习页面，重点补强科目A，并通过 GitHub 与 Telegram 发布通知。当前策略是：科目A为主，科目B只保留少量手感维护。

## 功能

- 生成每日 Markdown 学习页：`docs/daily/YYYY/MM/YYYY-MM-DD.md`
- 更新首页索引：`docs/index.md`
- 更新学习进度：`personal/progress.md`
- 记录发布日志：`logs/daily_publish/YYYY-MM-DD.md`
- 从 SQLite 题库选择练习题：`data/fe_siken_questions.sqlite`
- 必要时从题目 URL 抓取题干、选项、答案和解析并缓存到 `question_details`
- 根据书籍目录加入每日页码范围：`sources/book_toc.yml`
- 提交并推送 GitHub
- 发送 Telegram 通知

## 目录结构

```text
.
├─ .codex/
│  ├─ daily_publish_prompt.md
│  ├─ daily_question_source_policy.md
│  └─ daily_state.json
├─ data/
│  └─ fe_siken_questions.sqlite
├─ docs/
│  ├─ index.md
│  └─ daily/
├─ logs/
│  └─ daily_publish/
├─ personal/
│  ├─ mistake_log.md
│  ├─ progress.md
│  └─ weak_points.md
├─ scripts/
│  ├─ fetch_fe_siken_question_detail.py
│  └─ scrape_fe_siken_questions.py
└─ sources/
   ├─ book_toc.yml
   ├─ fe_siken_07_haru_top_nav.yml
   ├─ ipa_public_questions.md
   ├─ ipa_sample_questions.md
   ├─ ipa_syllabus.md
   └─ reference_notes.md
```

## 每日生成规则

每日 prompt 位于：

```text
.codex/daily_publish_prompt.md
```

核心要求：

- 每日学习时间控制在约 60 分钟
- 每日 10 道科目A练习题
- 练习题优先来自 `data/fe_siken_questions.sqlite`
- 数据库来源题必须显示 `来源URL`
- 数据库来源题的题干、选项、正解、解析必须来自 `question_details` 或实际题目页面，不得根据 `topic/category` 自行改写
- 每日页必须包含书籍页码范围
- 不提交 `.env`、token、secret 或临时文件

## 题库脚本

重建题目索引：

```bash
python scripts/scrape_fe_siken_questions.py
```

补录单题详情：

```bash
python scripts/fetch_fe_siken_question_detail.py QUESTION_URL
```

数据库表：

- `source_pages`: 来源页面
- `questions`: 题目索引
- `question_details`: 题干、选项、正解、解析缓存

## 环境变量

在仓库根目录创建 `.env`，不要提交该文件。

```env
TELEGRAM_BOT_TOKEN=your_bot_token
TELEGRAM_CHAT_ID=your_chat_id
# 可选
PAGE_BASE_URL=https://your-pages-domain
```

如果 `PAGE_BASE_URL` 不存在，发布流程会优先验证 GitHub Pages URL；不可用时使用 GitHub blob URL。

## Ubuntu 定时执行

建议使用独立用户运行，例如 `fe-runner`，不要使用 root。

示例脚本：

```bash
#!/usr/bin/env bash
set -euo pipefail

REPO_DIR="/home/fe-runner/FE-Daily-Runner"
PROMPT_FILE="$REPO_DIR/.codex/daily_publish_prompt.md"
LOG_DIR="$REPO_DIR/logs/cron"
LOCK_FILE="/tmp/fe_daily_publish.lock"
TODAY="$(TZ=Asia/Tokyo date +%F)"

export PATH="$HOME/.local/bin:/usr/local/bin:/usr/bin:/bin:$PATH"
export TZ="Asia/Tokyo"

mkdir -p "$LOG_DIR"

exec 9>"$LOCK_FILE"
if ! flock -n 9; then
  echo "[$(date -Is)] another run is active" >> "$LOG_DIR/$TODAY.log"
  exit 0
fi

cd "$REPO_DIR"

if [ ! -f "$PROMPT_FILE" ]; then
  echo "[$(date -Is)] missing prompt file: $PROMPT_FILE" >> "$LOG_DIR/$TODAY.log"
  exit 1
fi

if [ -f ".env" ]; then
  set -a
  # shellcheck disable=SC1091
  source ".env"
  set +a
fi

{
  echo "[$(date -Is)] FE daily publish start"
  git status --short

  codex exec \
    --model gpt-5.5 \
    --reasoning-effort medium \
    "$(cat "$PROMPT_FILE")"

  echo "[$(date -Is)] FE daily publish finished"
} >> "$LOG_DIR/$TODAY.log" 2>&1
```

Crontab:

```cron
TZ=Asia/Tokyo
0 8 * * * /home/fe-runner/fe-daily-runner/run_fe_daily_publish.sh
```

## Ubuntu 权限检查

切换到任务用户后验证：

```bash
which codex
codex --version
cd /home/fe-runner/FE-Daily-Runner
git pull --rebase
git push --dry-run
codex exec "echo ok"
```

如果使用 GitHub SSH key，确保该用户的 key 已加入 GitHub，并具备写权限。

## 安全注意

- `.env` 必须加入忽略，不要提交
- Telegram token 不得写入日志
- 自动化用户只授予必要权限
- 推荐 `.env` 权限：

```bash
chmod 600 .env
```
