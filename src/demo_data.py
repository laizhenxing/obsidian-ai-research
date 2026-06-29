"""Demo 数据，用于在没有 Reddit API 时验证端到端流程。"""

from reddit_fetcher import RedditPost


def load_demo_posts(topic: str) -> list[RedditPost]:
    return [
        RedditPost(
            title=f"为什么 {topic} 还不能满足我的需求？",
            subreddit="productivity",
            score=342,
            url="https://www.reddit.com/r/productivity/comments/demo1",
            permalink="https://www.reddit.com/r/productivity/comments/demo1",
            selftext=(
                "我尝试了很多笔记工具，但发现每次都要手动整理，"
                "AI 也不能真正理解我的思路。希望有一个工具能自动帮我归类和提取行动项。"
            ),
            num_comments=56,
            created_utc=1710000000,
        ),
        RedditPost(
            title=f"大家怎么看待 {topic} 的 AI 搜索功能？",
            subreddit="ObsidianMD",
            score=218,
            url="https://www.reddit.com/r/ObsidianMD/comments/demo2",
            permalink="https://www.reddit.com/r/ObsidianMD/comments/demo2",
            selftext=(
                "现在 Obsidian 插件越来越多了，但搜索体验还是不够智能。"
                "如果能接入像 Kimi 这样的长文本模型，自动总结笔记并回答跨文档问题就太好了。"
            ),
            num_comments=34,
            created_utc=1710100000,
        ),
        RedditPost(
            title=f"{topic} 的痛点：信息太多，时间太少",
            subreddit="startups",
            score=189,
            url="https://www.reddit.com/r/startups/comments/demo3",
            permalink="https://www.reddit.com/r/startups/comments/demo3",
            selftext=(
                "创业者每天要处理大量信息，从 Reddit、Twitter、Newsletter 到邮件。"
                "我们需要一个自动化工作流，把信息源转成可执行的洞察。"
            ),
            num_comments=42,
            created_utc=1710200000,
        ),
    ]
