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
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                backup = self.path.with_suffix(f".json.bak.{timestamp}")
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
                if changed:
                    existing["last_updated_at"] = now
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
