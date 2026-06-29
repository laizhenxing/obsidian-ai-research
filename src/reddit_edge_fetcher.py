"""使用 Playwright + Edge 已登录 profile 抓取 Reddit。"""

import shutil
import tempfile
import time
from pathlib import Path
from typing import List
from urllib.parse import quote, quote_plus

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
        self._profile_dir = None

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
            shutil.rmtree(tmp_dir, ignore_errors=True)
            raise RuntimeError(
                f"复制 Edge profile 失败: {exc}\n"
                "请确保 Edge 已完全关闭，或临时关闭 Edge 后重试。"
            ) from exc
        return tmp_dir

    def _launch(self, headless: bool = True) -> None:
        if self._context or self._playwright or self._profile_dir:
            self.close()
        self._playwright = sync_playwright().start()
        self._profile_dir = self._copy_profile()
        self._context = self._playwright.chromium.launch_persistent_context(
            user_data_dir=str(self._profile_dir),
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
        try:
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
        finally:
            self.close()

    def fetch_subreddits(
        self,
        subs: List[str],
        limit: int = 20,
        sort: str = "hot",
        time_filter: str = "day",
        headless: bool = True,
    ) -> List[dict]:
        self._launch(headless=headless)
        try:
            results = []
            per_sub = max(1, limit // max(len(subs), 1))
            for sub in subs:
                page = self._get_page()
                encoded_sub = quote(sub, safe="")
                url = f"https://www.reddit.com/r/{encoded_sub}/{sort}/"
                if sort in ("top", "controversial"):
                    url = f"https://www.reddit.com/r/{encoded_sub}/{sort}/?t={time_filter}"
                results.extend(self._fetch_from_page(page, url, per_sub))
            return results
        finally:
            self.close()

    def search_reddit(
        self,
        query: str,
        limit: int = 20,
        sort: str = "relevance",
        time_filter: str = "week",
        headless: bool = True,
    ) -> List[dict]:
        self._launch(headless=headless)
        try:
            page = self._get_page()
            encoded_query = quote_plus(query)
            url = f"https://www.reddit.com/search/?q={encoded_query}&sort={sort}&t={time_filter}"
            return self._fetch_from_page(page, url, limit)
        finally:
            self.close()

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
            score = self._parse_number(score_text) if score_text else 0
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
        if "m" in text:
            return int(float(text.replace("m", "")) * 1000000)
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
        if self._profile_dir:
            shutil.rmtree(self._profile_dir, ignore_errors=True)
            self._profile_dir = None
