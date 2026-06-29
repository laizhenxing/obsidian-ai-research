# Reddit → Obsidian Inbox 自动化抓取实现计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 在 `~/Code/obsidian-ai-research` 项目里新增一套 Reddit → Obsidian Inbox 的自动化抓取工作流，支持复用 Edge 登录态、首页/社区/搜索三种数据源、本地去重缓存、每日定时或手动触发，并同时保存原文列表与 AI 总结。

**Architecture:** 新增 `post_cache.py` 做本地去重缓存，`reddit_edge_fetcher.py` 用 Playwright + Edge 抓取，`inbox_writer.py` 把缓存渲染成 `Inbox/Reddit Inbox.md`，`main_inbox.py` 串联整个流程，并通过 launchd / shell 脚本触发。现有 `main.py` 和 `run_research.sh` 保持不变，避免破坏原有研究流程。

**Tech Stack:** Python 3.10+, Playwright, Pydantic-free dataclasses/dicts, JSON 缓存, Kimi/OpenAI API, macOS launchd, bash.

## Global Constraints

- 项目根目录：`~/Code/obsidian-ai-research`
- Vault 路径：`/Volumes/Data/Files/obs_storehouse`
- Edge 可执行文件：`/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge`
- Edge profile：`~/Library/Application Support/Microsoft Edge/Default`
- 默认输出：`Inbox/Reddit Inbox.md`
- 默认缓存：`./data/reddit_cache.json`
- 默认数据源：`home`
- 默认调度：每天 09:00（可关闭）
- 必须保留原有 `main.py` 和 `run_research.sh` 不变。
- 所有路径优先使用 `pathlib.Path`，支持 `~` 展开。

---

## File Structure

| 文件 | 职责 |
|------|------|
| `src/post_cache.py` | 本地帖子缓存：去重、增量更新、持久化 |
| `tests/test_post_cache.py` | `post_cache.py` 单元测试 |
| `src/inbox_writer.py` | 把缓存渲染成 Obsidian Inbox Markdown |
| `tests/test_inbox_writer.py` | `inbox_writer.py` 单元测试 |
| `src/reddit_edge_fetcher.py` | 用 Playwright + Edge 登录态抓取 Reddit |
| `tests/test_reddit_edge_fetcher.py` | 解析函数单元测试（Locator mock） |
| `src/main_inbox.py` | 完整流程入口：配置 → 抓取 → 缓存 → AI → 写入 |
| `scripts/run_reddit_inbox.sh` | 手动/定时触发的 shell 入口 |
| `scripts/install_launchd.sh` | 安装每日定时任务 |
| `scripts/uninstall_launchd.sh` | 卸载定时任务 |
| `config.yaml` | 新增 Inbox 相关配置 |
| `requirements.txt` | 新增 `playwright`、`pytest` |
| `README.md` | 补充 Inbox 工作流说明 |

---

### Task 1: 依赖与项目配置

**Files:**
- Modify: `requirements.txt`
- Modify: `.gitignore`
- Create: `data/.gitkeep`

**Interfaces:**
- 无输入；为后续任务提供依赖环境。

- [ ] **Step 1: 添加依赖**

在 `requirements.txt` 末尾追加：

```text
playwright>=1.40.0
pytest>=8.0.0
```

- [ ] **Step 2: 安装依赖**

Run:

```bash
cd ~/Code/obsidian-ai-research
source .venv/bin/activate
pip install -r requirements.txt
```

- [ ] **Step 3: 更新 .gitignore**

在 `.gitignore` 末尾追加：

```text
data/*.json
!data/.gitkeep
reddit_state.json
```

- [ ] **Step 4: 创建 data 目录占位文件**

Run:

```bash
touch data/.gitkeep
```

- [ ] **Step 5: Commit**

```bash
git add requirements.txt .gitignore data/.gitkeep
git commit -m "chore: add playwright, pytest and data cache ignore rules"
```

---

### Task 2: 本地帖子缓存 `post_cache.py`

**Files:**
- Create: `src/post_cache.py`
- Create: `tests/test_post_cache.py`

**Interfaces:**
- `PostCache(path: str)`
- `PostCache.merge(posts: List[dict]) -> Tuple[List[dict], List[dict]]`：返回 `(new_posts, updated_posts)`
- `PostCache.get_all() -> List[dict]`：按 `last_updated_at` 倒序
- `PostCache.get_today_new() -> List[dict]`
- `PostCache.save()`

- [ ] **Step 1: 编写失败测试**

Create `tests/test_post_cache.py`:

```python
import pytest
from src.post_cache import PostCache


def test_merge_new_post(tmp_path):
    cache = PostCache(str(tmp_path / "cache.json"))
    posts = [
        {
            "permalink": "/r/test/comments/1",
            "title": "Hello",
            "subreddit": "test",
            "score": 10,
            "num_comments": 2,
            "url": "",
            "selftext": "body",
            "author": "u1",
            "created_utc": 1710000000.0,
        }
    ]
    new, updated = cache.merge(posts)
    assert len(new) == 1
    assert len(updated) == 0
    assert "/r/test/comments/1" in cache._data


def test_merge_updates_existing_post(tmp_path):
    cache = PostCache(str(tmp_path / "cache.json"))
    cache.merge(
        [
            {
                "permalink": "/r/test/comments/1",
                "title": "Hello",
                "subreddit": "test",
                "score": 10,
                "num_comments": 2,
                "url": "",
                "selftext": "body",
                "author": "u1",
                "created_utc": 1710000000.0,
            }
        ]
    )
    new, updated = cache.merge(
        [
            {
                "permalink": "/r/test/comments/1",
                "title": "Hello updated",
                "subreddit": "test",
                "score": 15,
                "num_comments": 5,
                "url": "",
                "selftext": "body updated",
                "author": "u1",
                "created_utc": 1710000000.0,
            }
        ]
    )
    assert len(new) == 0
    assert len(updated) == 1
    assert cache._data["/r/test/comments/1"]["score"] == 15
    assert cache._data["/r/test/comments/1"]["num_comments"] == 5


def test_get_today_new(tmp_path):
    cache = PostCache(str(tmp_path / "cache.json"))
    cache.merge(
        [
            {
                "permalink": "/r/test/comments/1",
                "title": "Today",
                "subreddit": "test",
                "score": 1,
                "num_comments": 0,
                "url": "",
                "selftext": "",
                "author": "u1",
                "created_utc": 1710000000.0,
            }
        ]
    )
    assert len(cache.get_today_new()) == 1
```

- [ ] **Step 2: 运行测试确认失败**

Run:

```bash
cd ~/Code/obsidian-ai-research
source .venv/bin/activate
pytest tests/test_post_cache.py -v
```

Expected: `ModuleNotFoundError: No module named 'src.post_cache'`

- [ ] **Step 3: 实现 `post_cache.py`**

Create `src/post_cache.py`:

```python
"""本地 Reddit 帖子缓存：去重与增量更新。"""

import json
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Tuple


class PostCache:
    def __init__(self, path: str):
        self.path = Path(path).expanduser().resolve()
        self._data: Dict[str, dict] = {}
        self.load()

    def load(self) -> None:
        if self.path.exists():
            try:
                with open(self.path, "r", encoding="utf-8") as f:
                    self._data = json.load(f)
            except json.JSONDecodeError:
                backup = self.path.with_suffix(".json.bak")
                self.path.rename(backup)
                self._data = {}
        else:
            self._data = {}

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.path, "w", encoding="utf-8") as f:
            json.dump(self._data, f, ensure_ascii=False, indent=2)

    def merge(self, posts: List[dict]) -> Tuple[List[dict], List[dict]]:
        now = datetime.now().isoformat(timespec="seconds")
        new_posts: List[dict] = []
        updated_posts: List[dict] = []

        for post in posts:
            key = post.get("permalink") or post.get("url")
            if not key:
                continue

            existing = self._data.get(key)
            if existing:
                changed = False
                for field in (
                    "title",
                    "subreddit",
                    "author",
                    "score",
                    "num_comments",
                    "url",
                    "selftext",
                ):
                    if existing.get(field) != post.get(field):
                        existing[field] = post.get(field)
                        changed = True
                existing["last_updated_at"] = now
                if changed:
                    updated_posts.append(existing)
            else:
                cached = dict(post)
                cached.setdefault("first_seen_at", now)
                cached["last_updated_at"] = now
                cached.setdefault("source", "")
                self._data[key] = cached
                new_posts.append(cached)

        return new_posts, updated_posts

    def get_all(self) -> List[dict]:
        return sorted(
            self._data.values(),
            key=lambda p: p.get("last_updated_at", ""),
            reverse=True,
        )

    def get_today_new(self) -> List[dict]:
        today = datetime.now().strftime("%Y-%m-%d")
        return [
            p
            for p in self._data.values()
            if p.get("first_seen_at", "").startswith(today)
        ]
```

- [ ] **Step 4: 运行测试确认通过**

Run:

```bash
pytest tests/test_post_cache.py -v
```

Expected: 3 tests PASS.

- [ ] **Step 5: Commit**

```bash
git add src/post_cache.py tests/test_post_cache.py
git commit -m "feat: add post cache with dedup and incremental updates"
```

---

### Task 3: Inbox 笔记写入 `inbox_writer.py`

**Files:**
- Create: `src/inbox_writer.py`
- Create: `tests/test_inbox_writer.py`

**Interfaces:**
- `InboxWriter(vault_path: str, inbox_path: str)`
- `InboxWriter.render(posts: List[dict], analysis: dict, run_at: str) -> Path`

- [ ] **Step 1: 编写失败测试**

Create `tests/test_inbox_writer.py`:

```python
from src.inbox_writer import InboxWriter


def test_render_creates_inbox_note(tmp_path):
    writer = InboxWriter(str(tmp_path), "Inbox/Reddit Inbox.md")
    posts = [
        {
            "title": "Test Post",
            "subreddit": "test",
            "score": 42,
            "num_comments": 7,
            "permalink": "https://reddit.com/r/test/comments/1",
            "url": "",
            "selftext": "Some body text",
            "author": "u1",
            "first_seen_at": "2026-06-29T09:00:00",
            "last_updated_at": "2026-06-29T09:00:00",
        }
    ]
    path = writer.render(posts, {}, "2026-06-29T09:00:00")
    assert path.exists()
    content = path.read_text(encoding="utf-8")
    assert "Test Post" in content
    assert "r/test" in content
    assert "Reddit Inbox" in content
```

- [ ] **Step 2: 运行测试确认失败**

Run:

```bash
pytest tests/test_inbox_writer.py -v
```

Expected: `ModuleNotFoundError: No module named 'src.inbox_writer'`

- [ ] **Step 3: 实现 `inbox_writer.py`**

Create `src/inbox_writer.py`:

```python
"""把 Reddit 缓存渲染成 Obsidian Inbox 笔记。"""

from pathlib import Path
from typing import Dict, List


class InboxWriter:
    def __init__(self, vault_path: str, inbox_path: str):
        self.inbox_path = Path(vault_path).expanduser().resolve() / inbox_path

    def render(self, posts: List[dict], analysis: Dict[str, str], run_at: str) -> Path:
        self.inbox_path.parent.mkdir(parents=True, exist_ok=True)

        today_new = [p for p in posts if p.get("first_seen_at", "").startswith(run_at[:10])]

        lines = [
            "---",
            'title: "Reddit Inbox"',
            f'date: "{run_at[:10]}"',
            "source: \"Reddit\"",
            "tags:",
            "  - reddit",
            "  - inbox",
            "---",
            "",
            "# Reddit Inbox",
            "",
            f"- 最后更新：{run_at}",
            f"- 本次新增：{len(today_new)} 条",
            f"- 已收集总数：{len(posts)} 条",
            "",
            "## 今日新增",
            "",
        ]

        if today_new:
            for p in today_new:
                lines.append(self._format_post_line(p))
        else:
            lines.append("_暂无新增_")

        lines.extend([
            "",
            "## 全部已收集",
            "",
        ])

        for p in posts:
            lines.append(self._format_post_line(p))
            selftext = p.get("selftext", "").strip()
            if selftext:
                summary = selftext[:300].replace("\n", " ")
                lines.append(f"> {summary}{'...' if len(selftext) > 300 else ''}")
                lines.append("")

        lines.extend([
            "",
            "## AI 总结",
            "",
        ])

        if analysis:
            lines.extend([
                "### 核心痛点",
                analysis.get("pain_points", "_未生成_"),
                "",
                "### 用户需求",
                analysis.get("user_needs", "_未生成_"),
                "",
                "### 产品机会",
                analysis.get("opportunities", "_未生成_"),
                "",
                "### 趋势与洞察",
                analysis.get("trends", "_未生成_"),
                "",
                "### 可行动作",
                analysis.get("actions", "_未生成_"),
            ])
        else:
            lines.append("_未启用 AI 总结或本次无新增/变动_")

        self.inbox_path.write_text("\n".join(lines), encoding="utf-8")
        return self.inbox_path

    @staticmethod
    def _format_post_line(post: dict) -> str:
        title = post.get("title", "Untitled").replace("[", "(").replace("]", ")")
        permalink = post.get("permalink", "")
        subreddit = post.get("subreddit", "unknown")
        score = post.get("score", 0)
        comments = post.get("num_comments", 0)
        return f"- [{title}]({permalink}) · r/{subreddit} · ↑{score} · 💬{comments}"
```

- [ ] **Step 4: 运行测试确认通过**

Run:

```bash
pytest tests/test_inbox_writer.py -v
```

Expected: 1 test PASS.

- [ ] **Step 5: Commit**

```bash
git add src/inbox_writer.py tests/test_inbox_writer.py
git commit -m "feat: add inbox writer for reddit daily digest"
```

---

### Task 4: Edge + Playwright 抓取 `reddit_edge_fetcher.py`

**Files:**
- Create: `src/reddit_edge_fetcher.py`
- Create: `tests/test_reddit_edge_fetcher.py`

**Interfaces:**
- `RedditEdgeFetcher(edge_exe: str, profile_path: str, user_agent: str)`
- `RedditEdgeFetcher.fetch_home(limit=20, sort="best", time_filter="day", headless=True) -> List[dict]`
- `RedditEdgeFetcher.fetch_subreddits(subs: List[str], limit=20, sort="hot", time_filter="day", headless=True) -> List[dict]`
- `RedditEdgeFetcher.search_reddit(query: str, limit=20, sort="relevance", time_filter="week", headless=True) -> List[dict]`
- `RedditEdgeFetcher.close()`

- [ ] **Step 1: 编写失败测试**

Create `tests/test_reddit_edge_fetcher.py`:

```python
from unittest.mock import MagicMock
from src.reddit_edge_fetcher import RedditEdgeFetcher


def test_parse_post_extracts_fields():
    fetcher = RedditEdgeFetcher.__new__(RedditEdgeFetcher)

    elements = {
        "a[slot='title']": MagicMock(
            inner_text=MagicMock(return_value="My Post Title")
        ),
        "h3": MagicMock(inner_text=MagicMock(return_value="")),
        "a[href^='/r/']": MagicMock(
            inner_text=MagicMock(return_value="r/test")
        ),
        "faceplate-number": MagicMock(
            inner_text=MagicMock(return_value="42")
        ),
        "a[href*='comments']": MagicMock(
            inner_text=MagicMock(return_value="7 comments"),
            get_attribute=MagicMock(return_value="/r/test/comments/1/my_post/"),
        ),
        "a[href^='/user/']": MagicMock(
            inner_text=MagicMock(return_value="u/author")
        ),
        "[slot='text-body']": MagicMock(
            inner_text=MagicMock(return_value="Body text")
        ),
    }

    def make_locator(selector):
        loc = MagicMock()
        loc.first = elements.get(selector, MagicMock())
        return loc

    article = MagicMock()
    article.locator.side_effect = make_locator

    post = fetcher._parse_post(article)
    assert post["title"] == "My Post Title"
    assert post["subreddit"] == "test"
    assert post["score"] == 42
```

- [ ] **Step 2: 运行测试确认失败**

Run:

```bash
pytest tests/test_reddit_edge_fetcher.py -v
```

Expected: `ModuleNotFoundError: No module named 'src.reddit_edge_fetcher'`

- [ ] **Step 3: 实现 `reddit_edge_fetcher.py`**

Create `src/reddit_edge_fetcher.py`:

```python
"""使用 Playwright + Edge 已登录 profile 抓取 Reddit。"""

import shutil
import tempfile
import time
from pathlib import Path
from typing import List

from playwright.sync_api import sync_playwright


DEFAULT_EDGE_EXE = "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge"
DEFAULT_EDGE_PROFILE = Path.home() / "Library/Application Support/Microsoft Edge/Default"


class RedditEdgeFetcher:
    def __init__(
        self,
        edge_exe: str = "",
        profile_path: str = "",
        user_agent: str = "obsidian-ai-research/0.2.0",
    ):
        self.edge_exe = edge_exe or DEFAULT_EDGE_EXE
        self.profile_path = Path(profile_path).expanduser().resolve() if profile_path else DEFAULT_EDGE_PROFILE
        self.user_agent = user_agent
        self._playwright = None
        self._context = None

    def _copy_profile(self) -> Path:
        tmp_dir = Path(tempfile.mkdtemp(prefix="reddit_edge_"))
        default_dst = tmp_dir / "Default"
        try:
            shutil.copytree(
                self.profile_path,
                default_dst,
                ignore=shutil.ignore_patterns(
                    "LOCK",
                    "Singleton*",
                    "*.log",
                    "chrome_debug.log",
                ),
                dirs_exist_ok=True,
            )
        except Exception as exc:
            raise RuntimeError(
                f"复制 Edge profile 失败: {exc}\n"
                "请确保 Edge 已完全关闭，或临时关闭 Edge 后重试。"
            ) from exc
        return tmp_dir

    def _launch(self, headless: bool = True) -> None:
        self._playwright = sync_playwright().start()
        profile_dir = self._copy_profile()
        self._context = self._playwright.chromium.launch_persistent_context(
            user_data_dir=str(profile_dir),
            executable_path=self.edge_exe,
            headless=headless,
            args=[
                "--no-first-run",
                "--no-default-browser-check",
                "--disable-blink-features=AutomationControlled",
            ],
            user_agent=self.user_agent,
        )

    def _get_page(self):
        return self._context.new_page()

    def fetch_home(
        self,
        limit: int = 20,
        sort: str = "best",
        time_filter: str = "day",
        headless: bool = True,
    ) -> List[dict]:
        self._launch(headless=headless)
        page = self._get_page()

        if sort == "best":
            url = "https://www.reddit.com/"
        elif sort == "hot":
            url = "https://www.reddit.com/hot/"
        elif sort == "new":
            url = "https://www.reddit.com/new/"
        elif sort == "top":
            url = f"https://www.reddit.com/top/?t={time_filter}"
        else:
            url = "https://www.reddit.com/"

        return self._fetch_from_page(page, url, limit)

    def fetch_subreddits(
        self,
        subs: List[str],
        limit: int = 20,
        sort: str = "hot",
        time_filter: str = "day",
        headless: bool = True,
    ) -> List[dict]:
        self._launch(headless=headless)
        results = []
        per_sub = max(1, limit // max(len(subs), 1))
        for sub in subs:
            page = self._get_page()
            url = f"https://www.reddit.com/r/{sub}/{sort}/"
            if sort in ("top", "controversial"):
                url = f"https://www.reddit.com/r/{sub}/{sort}/?t={time_filter}"
            results.extend(self._fetch_from_page(page, url, per_sub))
        return results

    def search_reddit(
        self,
        query: str,
        limit: int = 20,
        sort: str = "relevance",
        time_filter: str = "week",
        headless: bool = True,
    ) -> List[dict]:
        self._launch(headless=headless)
        page = self._get_page()
        url = f"https://www.reddit.com/search/?q={query}&sort={sort}&t={time_filter}"
        return self._fetch_from_page(page, url, limit)

    def _fetch_from_page(self, page, url: str, limit: int) -> List[dict]:
        print(f"🌐 打开 {url}")
        page.goto(url, wait_until="networkidle", timeout=120000)
        time.sleep(3)

        for _ in range(3):
            page.evaluate("window.scrollBy(0, document.body.scrollHeight)")
            time.sleep(1.5)

        articles = page.locator("shreddit-post, article").all()
        print(f"📄 找到 {len(articles)} 个帖子元素")

        posts = []
        for article in articles[:limit]:
            post = self._parse_post(article)
            if post.get("title"):
                posts.append(post)

        self.close()
        return posts

    def _parse_post(self, article) -> dict:
        title = ""
        for selector in ("a[slot='title']", "h3", "[data-testid='post-title']"):
            try:
                el = article.locator(selector).first
                title = el.inner_text(timeout=2000).strip()
                if title:
                    break
            except Exception:
                continue

        subreddit = ""
        try:
            sub_text = article.locator("a[href^='/r/']").first.inner_text(timeout=2000).strip()
            if sub_text.startswith("r/"):
                subreddit = sub_text[2:]
            else:
                subreddit = sub_text
        except Exception:
            pass

        score = 0
        try:
            score_text = article.locator("faceplate-number").first.inner_text(timeout=2000).strip()
            score = int(score_text.replace(",", "").replace("k", "000")) if score_text else 0
        except Exception:
            pass

        num_comments = 0
        try:
            comments_text = article.locator("a[href*='comments']").first.inner_text(timeout=2000).strip()
            num_comments = self._parse_number(comments_text)
        except Exception:
            pass

        author = ""
        try:
            author = article.locator("a[href^='/user/']").first.inner_text(timeout=2000).strip()
        except Exception:
            pass

        permalink = ""
        try:
            href = article.locator("a[href*='comments']").first.get_attribute("href", timeout=2000)
            if href and href.startswith("/"):
                permalink = f"https://www.reddit.com{href}"
            else:
                permalink = href or ""
        except Exception:
            pass

        url = permalink
        try:
            out = article.locator("a[href^='/r/']:has-text('•')").first
            if out:
                out_href = out.get_attribute("href")
                if out_href:
                    url = f"https://www.reddit.com{out_href}" if out_href.startswith("/") else out_href
        except Exception:
            pass

        selftext = ""
        try:
            selftext = article.locator("[slot='text-body']").first.inner_text(timeout=2000).strip()
        except Exception:
            pass

        created_utc = 0.0
        try:
            ts = article.locator("time").first.get_attribute("datetime")
            if ts:
                from datetime import datetime as dt
                created_utc = dt.fromisoformat(ts.replace("Z", "+00:00")).timestamp()
        except Exception:
            pass

        return {
            "title": title,
            "subreddit": subreddit,
            "author": author,
            "score": score,
            "num_comments": num_comments,
            "permalink": permalink,
            "url": url,
            "selftext": selftext,
            "created_utc": created_utc,
        }

    @staticmethod
    def _parse_number(text: str) -> int:
        text = text.lower().strip()
        if "comment" in text:
            text = text.replace("comments", "").replace("comment", "").strip()
        text = text.replace(",", "")
        if "k" in text:
            return int(float(text.replace("k", "")) * 1000)
        if text.isdigit():
            return int(text)
        return 0

    def close(self) -> None:
        if self._context:
            self._context.close()
            self._context = None
        if self._playwright:
            self._playwright.stop()
            self._playwright = None
```

- [ ] **Step 4: 运行测试确认通过**

Run:

```bash
pytest tests/test_reddit_edge_fetcher.py -v
```

Expected: 1 test PASS.

- [ ] **Step 5: Commit**

```bash
git add src/reddit_edge_fetcher.py tests/test_reddit_edge_fetcher.py
git commit -m "feat: add Edge+Playwright reddit fetcher with home/subreddit/search"
```

---

### Task 5: 流程入口 `main_inbox.py` 与运行脚本

**Files:**
- Create: `src/main_inbox.py`
- Create: `scripts/run_reddit_inbox.sh`

**Interfaces:**
- `src/main_inbox.py` CLI: `--config`, `--source`, `--now`, `--headless`
- `scripts/run_reddit_inbox.sh`

- [ ] **Step 1: 实现 `main_inbox.py`**

Create `src/main_inbox.py`:

```python
"""Reddit → Obsidian Inbox 流程入口。"""

import argparse
import os
from datetime import datetime
from pathlib import Path

import yaml
from dotenv import load_dotenv

from inbox_writer import InboxWriter
from kimi_analyzer import KimiAnalyzer
from post_cache import PostCache
from reddit_edge_fetcher import RedditEdgeFetcher


def load_config(path: str) -> dict:
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def main():
    load_dotenv()
    parser = argparse.ArgumentParser(description="Reddit → Obsidian Inbox")
    parser.add_argument("--config", "-c", default="config.yaml", help="配置文件路径")
    parser.add_argument("--source", choices=["home", "subreddits", "search"], help="数据源")
    parser.add_argument("--now", action="store_true", help="立即运行一次")
    parser.add_argument("--headless", action="store_true", default=True, help="是否无头模式")
    args = parser.parse_args()

    config_path = Path(args.config)
    if not config_path.is_absolute():
        config_path = Path(__file__).parent.parent / config_path
    config = load_config(str(config_path))

    source = args.source or config.get("source", "home")
    print(f"🎯 数据源：{source}")

    fetcher = RedditEdgeFetcher(
        edge_exe=config.get("edge_executable_path", ""),
        profile_path=config.get("edge_profile_path", ""),
    )

    limit = config.get("post_limit", 20)
    sort = config.get("sort", "best")
    time_filter = config.get("time_filter", "day")

    try:
        if source == "home":
            posts = fetcher.fetch_home(limit=limit, sort=sort, time_filter=time_filter, headless=args.headless)
        elif source == "subreddits":
            posts = fetcher.fetch_subreddits(
                subs=config.get("subreddits", []),
                limit=limit,
                sort=sort,
                time_filter=time_filter,
                headless=args.headless,
            )
        elif source == "search":
            posts = fetcher.search_reddit(
                query=config.get("search_query", ""),
                limit=limit,
                sort=sort,
                time_filter=time_filter,
                headless=args.headless,
            )
        else:
            posts = []
    finally:
        fetcher.close()

    print(f"📥 本次抓取 {len(posts)} 条帖子")

    cache_path = config.get("cache_path", "./data/reddit_cache.json")
    if not Path(cache_path).is_absolute():
        cache_path = Path(__file__).parent.parent / cache_path
    cache = PostCache(str(cache_path))
    new_posts, updated_posts = cache.merge(posts)
    cache.save()
    print(f"🆕 新增 {len(new_posts)} 条，更新 {len(updated_posts)} 条")

    analysis = {}
    if config.get("enable_ai_summary", True) and (new_posts or updated_posts):
        kimi_cfg = config.get("kimi", {})
        analyzer = KimiAnalyzer(
            api_key=os.getenv("KIMI_API_KEY", ""),
            base_url=kimi_cfg.get("base_url", "https://api.moonshot.cn/v1"),
            model=kimi_cfg.get("model", "kimi-k2-thinking"),
        )
        print("🧠 调用 Kimi 生成总结...")
        posts_to_analyze = (new_posts + updated_posts)[:30]
        analysis = analyzer.analyze(
            topic="Reddit Daily Inbox",
            keywords=[],
            posts=posts_to_analyze,
            temperature=kimi_cfg.get("temperature", 0.5),
            max_tokens=kimi_cfg.get("max_tokens", 8192),
        )

    vault_path = config.get("inbox_vault_path") or config.get("vault_path", "./vault")
    if not Path(vault_path).is_absolute():
        vault_path = Path(__file__).parent.parent / vault_path
    writer = InboxWriter(
        vault_path=str(vault_path),
        inbox_path=config.get("inbox_path", "Inbox/Reddit Inbox.md"),
    )
    run_at = datetime.now().isoformat(timespec="minutes")
    output_path = writer.render(cache.get_all(), analysis, run_at)
    print(f"✅ 笔记已更新：{output_path}")


if __name__ == "__main__":
    main()
```

- [ ] **Step 2: 实现 `scripts/run_reddit_inbox.sh`**

Create `scripts/run_reddit_inbox.sh`:

```bash
#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"
cd "$PROJECT_DIR"

if [ -d ".venv" ]; then
    source .venv/bin/activate
fi

SOURCE_FLAG=""
if [ -n "${1:-}" ]; then
    SOURCE_FLAG="--source $1"
fi

python src/main_inbox.py --now $SOURCE_FLAG
```

Run:

```bash
chmod +x scripts/run_reddit_inbox.sh
```

- [ ] **Step 3: 快速手动验证（可选）**

可以先不运行完整抓取，仅验证入口参数解析：

```bash
cd ~/Code/obsidian-ai-research
source .venv/bin/activate
python src/main_inbox.py --help
```

Expected: 显示 `--config`、`--source`、`--now`、`--headless` 等参数。

- [ ] **Step 4: Commit**

```bash
git add src/main_inbox.py scripts/run_reddit_inbox.sh
git commit -m "feat: add main_inbox entry and run script"
```

---

### Task 6: launchd 定时任务脚本

**Files:**
- Create: `scripts/install_launchd.sh`
- Create: `scripts/uninstall_launchd.sh`

**Interfaces:**
- `scripts/install_launchd.sh`：读取 `config.yaml` 中的 `schedule.time`，生成并加载 plist
- `scripts/uninstall_launchd.sh`：卸载并删除 plist

- [ ] **Step 1: 实现 `install_launchd.sh`**

Create `scripts/install_launchd.sh`:

```bash
#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"
PLIST_NAME="com.user.reddit-obsidian-inbox.plist"
PLIST_PATH="$HOME/Library/LaunchAgents/$PLIST_NAME"

# 默认 09:00，可从 config.yaml 读取
SCHEDULE_TIME="${1:-09:00}"
HOUR="${SCHEDULE_TIME%%:*}"
MIN="${SCHEDULE_TIME##*:}"

cat > "$PLIST_PATH" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key>
    <string>com.user.reddit-obsidian-inbox</string>
    <key>ProgramArguments</key>
    <array>
        <string>/bin/bash</string>
        <string>$PROJECT_DIR/scripts/run_reddit_inbox.sh</string>
    </array>
    <key>StartCalendarInterval</key>
    <dict>
        <key>Hour</key>
        <integer>$HOUR</integer>
        <key>Minute</key>
        <integer>$MIN</integer>
    </dict>
    <key>StandardOutPath</key>
    <string>$PROJECT_DIR/logs/reddit_inbox.log</string>
    <key>StandardErrorPath</key>
    <string>$PROJECT_DIR/logs/reddit_inbox_error.log</string>
</dict>
</plist>
EOF

mkdir -p "$PROJECT_DIR/logs"

launchctl unload "$PLIST_PATH" 2>/dev/null || true
launchctl load -w "$PLIST_PATH"

echo "✅ 定时任务已安装：$PLIST_PATH"
echo "   运行时间：每天 $SCHEDULE_TIME"
```

Run:

```bash
chmod +x scripts/install_launchd.sh
```

- [ ] **Step 2: 实现 `uninstall_launchd.sh`**

Create `scripts/uninstall_launchd.sh`:

```bash
#!/usr/bin/env bash
set -euo pipefail

PLIST_NAME="com.user.reddit-obsidian-inbox.plist"
PLIST_PATH="$HOME/Library/LaunchAgents/$PLIST_NAME"

if [ -f "$PLIST_PATH" ]; then
    launchctl unload "$PLIST_PATH" 2>/dev/null || true
    rm "$PLIST_PATH"
    echo "✅ 定时任务已卸载"
else
    echo "ℹ️ 未找到定时任务"
fi
```

Run:

```bash
chmod +x scripts/uninstall_launchd.sh
```

- [ ] **Step 3: Commit**

```bash
git add scripts/install_launchd.sh scripts/uninstall_launchd.sh
git commit -m "feat: add launchd install/uninstall scripts for daily reddit inbox"
```

---

### Task 7: 更新 `config.yaml` 与 `README.md`

**Files:**
- Modify: `config.yaml`
- Modify: `README.md`

**Interfaces:**
- `config.yaml` 新增 Inbox 专属配置，同时保留原有 `main.py` 所需字段。

- [ ] **Step 1: 更新 `config.yaml`**

Replace `config.yaml` content with:

```yaml
# Obsidian + Kimi 自动化研究配置（兼容原有研究流程）

# 默认研究主题（可被命令行覆盖）
default_topic: "AI note-taking tools"

# 目标 subreddits（逗号分隔，命令行可覆盖）
subreddits:
  - ObsidianMD
  - productivity
  - machinelearning
  - startups

# 每个 subreddit 抓取的帖子数量
post_limit: 15

# 搜索时间范围：hour, day, week, month, year, all
time_filter: week

# 是否按热度排序
sort: hot

# Kimi 模型配置
kimi:
  base_url: "https://api.moonshot.cn/v1"
  model: "kimi-k2-thinking"  # 或 moonshot-v1-auto
  temperature: 0.5
  max_tokens: 8192

# Obsidian Vault 路径
vault_path: "./vault"

# 输出目录（相对于 vault_path）
output_dir: "Research"

# 笔记模板路径（相对于 vault_path）
template_path: "Templates/AI Research Template.md"

# ============================================================
# Reddit → Obsidian Inbox 新增配置
# ============================================================

# 数据源：home | subreddits | search
source: "home"

# 搜索关键词（source=search 时生效）
search_query: "AI note taking"

# Edge 浏览器配置
edge_executable_path: "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge"
edge_profile_path: "~/Library/Application Support/Microsoft Edge/Default"

# Inbox 输出目标 Vault（系统主库）
inbox_vault_path: "/Volumes/Data/Files/obs_storehouse"

# Inbox 输出路径（相对于 inbox_vault_path）
inbox_path: "Inbox/Reddit Inbox.md"

# 本地缓存路径
#cache_path: "./data/reddit_cache.json"

# 是否启用 AI 总结
enable_ai_summary: true

# 定时调度
schedule:
  enabled: true
  time: "09:00"
```

- [ ] **Step 2: 在 `README.md` 末尾追加 Inbox 说明**

Append to `README.md`:

```markdown
## Reddit → Obsidian Inbox（新）

把 Reddit 首页/指定社区/搜索结果的帖子自动沉淀到 Obsidian 的 `Inbox/Reddit Inbox.md`，并自动去重、增量更新。

### 运行一次

```bash
# 抓取 Reddit 首页
./scripts/run_reddit_inbox.sh home

# 抓取指定社区
./scripts/run_reddit_inbox.sh subreddits

# 抓取搜索结果
./scripts/run_reddit_inbox.sh search
```

### 安装每日定时任务

```bash
./scripts/install_launchd.sh 09:00
```

卸载：

```bash
./scripts/uninstall_launchd.sh
```

### 配置

在 `config.yaml` 中修改 `source`、`subreddits`、`search_query`、`inbox_path`、`schedule` 等项。

> 注意：首次运行前请确保 Edge 已登录 Reddit；脚本会复制 Edge 的 `Default` profile 来复用登录态。
```

- [ ] **Step 3: Commit**

```bash
git add config.yaml README.md
git commit -m "docs: add inbox workflow config and readme"
```

---

### Task 8: 端到端验证

**Files:**
- 无新文件；验证现有实现。

- [ ] **Step 1: 运行单元测试**

Run:

```bash
cd ~/Code/obsidian-ai-research
source .venv/bin/activate
pytest tests/ -v
```

Expected: `test_post_cache.py` 3 PASS, `test_inbox_writer.py` 1 PASS, `test_reddit_edge_fetcher.py` 1 PASS.

- [ ] **Step 2: 手动运行一次抓取**

> 这一步需要 Edge 已登录 Reddit，且首次建议关闭 Edge 以避免 profile 复制冲突。

Run:

```bash
./scripts/run_reddit_inbox.sh home
```

Expected output contains:
- `数据源：home`
- `本次抓取 N 条帖子`
- `新增 X 条，更新 Y 条`
- `笔记已更新：/Volumes/Data/Files/obs_storehouse/Inbox/Reddit Inbox.md`（由 `inbox_vault_path` 决定）

Open `/Volumes/Data/Files/obs_storehouse/Inbox/Reddit Inbox.md` in Obsidian to verify content.

- [ ] **Step 3: 再次运行验证去重**

Run the same command again. Expected:
- `新增 0 条，更新 0 条`（或只更新评论数/投票数）
- `Inbox/Reddit Inbox.md` 没有重复帖子

- [ ] **Step 4: 验证定时任务（可选）**

If `schedule.enabled: true`:

```bash
./scripts/install_launchd.sh
launchctl list | grep com.user.reddit-obsidian-inbox
```

Expected: plist loaded successfully.

- [ ] **Step 5: Commit any fixes**

If any issues found, fix and commit before finishing.

---

## Self-Review

### 1. Spec Coverage

| Spec 要求 | 覆盖任务 |
|-----------|----------|
| 复用 Edge 登录态 | Task 4 `_copy_profile` + `launch_persistent_context` |
| 首页/社区/搜索三种数据源 | Task 4 `fetch_home`, `fetch_subreddits`, `search_reddit` |
| 保存到 Inbox | Task 3 `InboxWriter` + Task 5 `main_inbox.py` |
| 去重 + 增量更新 | Task 2 `PostCache.merge` |
| 默认每日自动 + 手动触发 | Task 6 launchd + Task 5 `run_reddit_inbox.sh` |
| 同时保留原文列表和 AI 总结 | Task 3 笔记结构 + Task 5 Kimi 调用 |
| 配置化 | Task 7 `config.yaml` |

### 2. Placeholder Scan

- 无 `TBD`、`TODO`、空函数。
- 所有代码步骤包含完整可运行代码。
- 测试步骤包含具体断言和命令。

### 3. Type Consistency

- `PostCache.merge` 返回 `Tuple[List[dict], List[dict]]`；`main_inbox.py` 按 `new_posts`, `updated_posts` 接收。
- `RedditEdgeFetcher` 所有 fetch 方法返回 `List[dict]`，与 `PostCache.merge` 输入一致。
- `InboxWriter.render` 接收 `List[dict]` 和 `Dict[str, str]`，与 `main_inbox.py` 调用一致。

---

## Execution Handoff

Plan complete and saved to `docs/superpowers/plans/2026-06-29-reddit-obsidian-inbox-plan.md`.

Two execution options:

1. **Subagent-Driven (recommended)** - I dispatch a fresh subagent per task, review between tasks, fast iteration
2. **Inline Execution** - Execute tasks in this session using executing-plans, batch execution with checkpoints

Which approach?
