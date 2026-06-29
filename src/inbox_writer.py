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
