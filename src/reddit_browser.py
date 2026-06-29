"""使用 Playwright + 系统 Chrome 抓取 Reddit 已登录首页。

流程：
1. 如果存在 reddit_state.json，直接加载 storage state 访问 reddit。
2. 否则启动 Chrome 让用户登录 Reddit，登录后关闭浏览器，自动保存 state。
3. 抓取首页 feed，解析帖子。
"""

import json
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import List

from playwright.sync_api import sync_playwright


@dataclass
class RedditPost:
    title: str
    subreddit: str
    score: str
    url: str
    permalink: str
    selftext: str
    num_comments: str
    author: str


STATE_FILE = Path(__file__).parent.parent / "reddit_state.json"
CHROME_PATH = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"


def ensure_login_state() -> Path:
    """确保有 Reddit 登录状态。如果没有，打开 Chrome 让用户登录。"""
    if STATE_FILE.exists():
        return STATE_FILE

    print("🔐 未找到 Reddit 登录状态，正在打开 Chrome 请登录...")
    print("   登录 Reddit 后，关闭浏览器窗口即可继续。")
    with sync_playwright() as p:
        browser = p.chromium.launch(
            executable_path=CHROME_PATH,
            headless=False,
            args=[
                "--user-data-dir=/tmp/reddit_obsidian_profile",
                "--no-first-run",
                "--no-default-browser-check",
            ],
        )
        context = browser.new_context(viewport={"width": 1280, "height": 800})
        page = context.new_page()
        page.goto("https://www.reddit.com/login/", wait_until="networkidle", timeout=120000)
        # 等待用户关闭浏览器
        try:
            while True:
                if browser.contexts[0].pages:
                    time.sleep(1)
                else:
                    break
        except KeyboardInterrupt:
            pass
        context.storage_state(path=str(STATE_FILE))
        browser.close()
    print(f"💾 登录状态已保存：{STATE_FILE}")
    return STATE_FILE


def fetch_reddit_home(
    limit: int = 20,
    sort: str = "best",  # best, hot, new, top
    time_filter: str = "day",
    headless: bool = True,
) -> List[RedditPost]:
    """抓取 Reddit 首页/热门帖子。"""
    state = ensure_login_state()
    posts: List[RedditPost] = []

    with sync_playwright() as p:
        browser = p.chromium.launch(
            executable_path=CHROME_PATH,
            headless=headless,
            args=[
                "--user-data-dir=/tmp/reddit_obsidian_profile_auto",
                "--no-first-run",
                "--no-default-browser-check",
            ],
        )
        context = browser.new_context(
            storage_state=str(state),
            viewport={"width": 1280, "height": 800},
        )
        page = context.new_page()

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

        print(f"🌐 打开 {url} ...")
        page.goto(url, wait_until="networkidle", timeout=120000)
        time.sleep(3)  # 等待 JS 渲染

        # 滚动加载更多内容
        for _ in range(3):
            page.evaluate("window.scrollBy(0, document.body.scrollHeight)")
            time.sleep(1.5)

        # Reddit 新版 feed 选择器
        articles = page.locator("article, shreddit-post").all()
        print(f"📄 找到 {len(articles)} 个帖子元素")

        for article in articles[:limit]:
            try:
                title_el = (
                    article.locator("a[slot='title']").first
                    or article.locator("h3").first
                    or article.locator("[data-testid='post-title']").first
                )
                title = title_el.inner_text(timeout=3000) if title_el else ""
                if not title:
                    continue

                # 子版块
                sub_text = ""
                try:
                    sub_text = article.locator("a[href^='/r/']").first.inner_text(timeout=2000)
                except Exception:
                    pass
                subreddit = sub_text.strip() if sub_text else "unknown"

                # 分数
                score = "0"
                try:
                    score = article.locator("[data-testid='upvote-button'] + div, faceplate-number").first.inner_text(timeout=2000)
                except Exception:
                    pass

                # 评论数
                num_comments = "0"
                try:
                    num_comments = article.locator("a[href*='comments'] span").first.inner_text(timeout=2000)
                except Exception:
                    pass

                # 作者
                author = ""
                try:
                    author = article.locator("a[href^='/user/']").first.inner_text(timeout=2000)
                except Exception:
                    pass

                # 永久链接
                permalink = ""
                try:
                    href = article.locator("a[href*='comments']").first.get_attribute("href", timeout=2000)
                    permalink = f"https://www.reddit.com{href}" if href and href.startswith("/") else href or ""
                except Exception:
                    pass

                # 外部链接
                url = permalink
                try:
                    out = article.locator("a[href^='/r/']:has-text('•')").first
                    if out:
                        url = out.get_attribute("href") or url
                except Exception:
                    pass

                # 正文（selftext）
                selftext = ""
                try:
                    selftext = article.locator("[slot='text-body']").first.inner_text(timeout=2000)
                except Exception:
                    pass

                posts.append(
                    RedditPost(
                        title=title.strip(),
                        subreddit=subreddit,
                        score=str(score).strip(),
                        url=url,
                        permalink=permalink,
                        selftext=selftext.strip(),
                        num_comments=str(num_comments).strip(),
                        author=author.strip(),
                    )
                )
            except Exception as exc:
                print(f"⚠️ 解析帖子失败: {exc}")
                continue

        browser.close()
    return posts


def save_posts(posts: List[RedditPost], path: Path) -> None:
    data = [asdict(p) for p in posts]
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    fetched = fetch_reddit_home(limit=10, headless=False)
    print(f"抓到 {len(fetched)} 条帖子")
    for p in fetched[:3]:
        print(f"- r/{p.subreddit}: {p.title[:60]}...")
