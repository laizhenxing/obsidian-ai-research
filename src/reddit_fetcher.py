"""抓取 Reddit 帖子。

优先使用 PRAW（需要 Reddit API 凭证）。
未配置凭证时，回退到公开 JSON/RSS 接口获取有限数据。
"""

import os
import re
import time
from dataclasses import dataclass
from typing import List
from urllib.parse import quote_plus

import requests


@dataclass
class RedditPost:
    title: str
    subreddit: str
    score: int
    url: str
    permalink: str
    selftext: str
    num_comments: int
    created_utc: float


class RedditFetcher:
    def __init__(self, client_id: str = "", client_secret: str = "", user_agent: str = ""):
        self.client_id = client_id or os.getenv("REDDIT_CLIENT_ID", "")
        self.client_secret = client_secret or os.getenv("REDDIT_CLIENT_SECRET", "")
        self.user_agent = user_agent or os.getenv("REDDIT_USER_AGENT", "obsidian-ai-research/0.1.0")
        self._praw = None

    def _get_praw(self):
        if self._praw is not None:
            return self._praw
        if not self.client_id or not self.client_secret:
            return None
        try:
            import praw
        except ImportError:
            return None

        self._praw = praw.Reddit(
            client_id=self.client_id,
            client_secret=self.client_secret,
            user_agent=self.user_agent,
        )
        return self._praw

    def fetch_subreddit(
        self,
        subreddit: str,
        limit: int = 15,
        sort: str = "hot",
        time_filter: str = "week",
    ) -> List[RedditPost]:
        praw = self._get_praw()
        if praw:
            return self._fetch_with_praw(praw, subreddit, limit, sort, time_filter)
        return self._fetch_public(subreddit, limit, sort, time_filter)

    def _fetch_with_praw(self, praw, subreddit, limit, sort, time_filter):
        sub = praw.subreddit(subreddit)
        getter = getattr(sub, sort, sub.hot)
        posts = []
        try:
            if sort == "top" or sort == "search":
                iterator = getter(limit=limit, time_filter=time_filter)
            else:
                iterator = getter(limit=limit)
        except Exception as exc:
            print(f"[PRAW] {subreddit} 抓取失败: {exc}")
            return []

        for submission in iterator:
            posts.append(
                RedditPost(
                    title=submission.title or "",
                    subreddit=str(submission.subreddit),
                    score=submission.score or 0,
                    url=submission.url or "",
                    permalink=f"https://www.reddit.com{submission.permalink}",
                    selftext=submission.selftext or "",
                    num_comments=submission.num_comments or 0,
                    created_utc=submission.created_utc or 0,
                )
            )
        return posts

    def _fetch_public(self, subreddit, limit, sort, time_filter):
        """使用 Reddit 公开 JSON 接口（无需认证，限制较严）。"""
        url = f"https://www.reddit.com/r/{subreddit}/{sort}.json"
        params = {"limit": min(limit, 25)}
        if sort in ("top", "controversial"):
            params["t"] = time_filter
        headers = {"User-Agent": self.user_agent}
        posts = []
        try:
            resp = requests.get(url, params=params, headers=headers, timeout=20)
            resp.raise_for_status()
            data = resp.json()
        except Exception as exc:
            print(f"[Public] r/{subreddit} 抓取失败: {exc}")
            return posts

        for child in data.get("data", {}).get("children", []):
            item = child.get("data", {})
            posts.append(
                RedditPost(
                    title=item.get("title", ""),
                    subreddit=item.get("subreddit", ""),
                    score=item.get("score", 0),
                    url=item.get("url", ""),
                    permalink=f"https://www.reddit.com{item.get('permalink', '')}",
                    selftext=item.get("selftext", ""),
                    num_comments=item.get("num_comments", 0),
                    created_utc=item.get("created_utc", 0),
                )
            )
            if len(posts) >= limit:
                break
        time.sleep(0.5)
        return posts

    def search_reddit(
        self,
        query: str,
        limit: int = 15,
        sort: str = "relevance",
        time_filter: str = "week",
    ) -> List[RedditPost]:
        """跨 Reddit 搜索关键词。"""
        praw = self._get_praw()
        if praw:
            try:
                results = praw.subreddit("all").search(
                    query, limit=limit, sort=sort, time_filter=time_filter
                )
                posts = []
                for submission in results:
                    posts.append(
                        RedditPost(
                            title=submission.title or "",
                            subreddit=str(submission.subreddit),
                            score=submission.score or 0,
                            url=submission.url or "",
                            permalink=f"https://www.reddit.com{submission.permalink}",
                            selftext=submission.selftext or "",
                            num_comments=submission.num_comments or 0,
                            created_utc=submission.created_utc or 0,
                        )
                    )
                return posts
            except Exception as exc:
                print(f"[PRAW] 搜索失败: {exc}")

        # 公开搜索兜底
        url = "https://www.reddit.com/search.json"
        params = {"q": quote_plus(query), "limit": min(limit, 25), "sort": sort, "t": time_filter}
        headers = {"User-Agent": self.user_agent}
        posts = []
        try:
            resp = requests.get(url, params=params, headers=headers, timeout=20)
            resp.raise_for_status()
            data = resp.json()
            for child in data.get("data", {}).get("children", []):
                item = child.get("data", {})
                posts.append(
                    RedditPost(
                        title=item.get("title", ""),
                        subreddit=item.get("subreddit", ""),
                        score=item.get("score", 0),
                        url=item.get("url", ""),
                        permalink=f"https://www.reddit.com{item.get('permalink', '')}",
                        selftext=item.get("selftext", ""),
                        num_comments=item.get("num_comments", 0),
                        created_utc=item.get("created_utc", 0),
                    )
                )
        except Exception as exc:
            print(f"[Public] 搜索失败: {exc}")
        return posts

    @staticmethod
    def deduplicate(posts: List[RedditPost]) -> List[RedditPost]:
        seen = set()
        out = []
        for p in posts:
            key = p.permalink or p.url
            if key in seen:
                continue
            seen.add(key)
            out.append(p)
        return out
