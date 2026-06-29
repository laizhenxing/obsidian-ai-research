"""Obsidian + Kimi AI Research 主入口。"""

import argparse
import os
from dataclasses import asdict
from pathlib import Path

import yaml
from dotenv import load_dotenv

from kimi_analyzer import KimiAnalyzer
from obsidian_writer import ObsidianWriter
from reddit_fetcher import RedditFetcher


try:
    from demo_data import load_demo_posts
except ImportError:
    from src.demo_data import load_demo_posts


def load_config(path: str = "config.yaml") -> dict:
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def main():
    load_dotenv()
    parser = argparse.ArgumentParser(description="Obsidian + Kimi AI Research")
    parser.add_argument("--topic", "-t", help="研究主题")
    parser.add_argument("--keywords", "-k", help="关键词，逗号分隔")
    parser.add_argument("--config", "-c", default="config.yaml", help="配置文件路径")
    parser.add_argument("--search-all", action="store_true", help="是否使用全站搜索")
    parser.add_argument("--demo", action="store_true", help="使用示例数据跑通流程（无需 Reddit API）")
    args = parser.parse_args()

    config = load_config(args.config)

    topic = args.topic or config.get("default_topic", "AI note-taking")
    keywords = [k.strip() for k in (args.keywords or "").split(",") if k.strip()]
    if not keywords:
        keywords = [topic]

    print(f"🎯 研究主题：{topic}")
    print(f"🔑 关键词：{', '.join(keywords)}")

    # 1. 抓取 Reddit
    fetcher = RedditFetcher()
    all_posts = []
    query = " ".join(keywords)

    if args.demo:
        print("🧪 Demo 模式：使用示例帖子")
        all_posts = load_demo_posts(topic)
    elif args.search_all:
        print("🔍 全站搜索中...")
        all_posts.extend(
            fetcher.search_reddit(
                query,
                limit=config.get("post_limit", 15),
                time_filter=config.get("time_filter", "week"),
            )
        )
    else:
        subreddits = config.get("subreddits", ["ObsidianMD"])
        for sub in subreddits:
            print(f"🔍 抓取 r/{sub} ...")
            posts = fetcher.fetch_subreddit(
                sub,
                limit=config.get("post_limit", 15),
                sort=config.get("sort", "hot"),
                time_filter=config.get("time_filter", "week"),
            )
            all_posts.extend(posts)

    all_posts = fetcher.deduplicate(all_posts)
    print(f"📥 共收集 {len(all_posts)} 条帖子")

    if not all_posts:
        print("⚠️ 未抓取到任何帖子。可能原因：")
        print("   - Reddit 公开接口已限制未认证访问")
        print("   - 请在 .env 中配置 REDDIT_CLIENT_ID / REDDIT_CLIENT_SECRET")
        print("   - 或使用 --demo 模式验证流程")
        return

    # 2. 调用 Kimi 分析
    kimi_cfg = config.get("kimi", {})
    analyzer = KimiAnalyzer(
        api_key=os.getenv("KIMI_API_KEY", ""),
        base_url=kimi_cfg.get("base_url", "https://api.moonshot.cn/v1"),
        model=kimi_cfg.get("model", "kimi-k2-thinking"),
    )
    print("🧠 调用 Kimi K2 Thinking 分析中...")
    if args.demo:
        print("   （Demo 模式下若未配置 KIMI_API_KEY，将生成占位分析）")
    analysis = analyzer.analyze(
        topic=topic,
        keywords=keywords,
        posts=[asdict(p) for p in all_posts],
        temperature=kimi_cfg.get("temperature", 0.5),
        max_tokens=kimi_cfg.get("max_tokens", 8192),
    )

    # 3. 写入 Obsidian
    vault_path = config.get("vault_path", "./vault")
    if not Path(vault_path).is_absolute():
        vault_path = Path(__file__).parent.parent / vault_path
    writer = ObsidianWriter(
        vault_path=str(vault_path),
        output_dir=config.get("output_dir", "Research"),
        template_path=config.get("template_path", "Templates/AI Research Template.md"),
    )
    output_path = writer.render(
        topic=topic,
        keywords=keywords,
        posts=[asdict(p) for p in all_posts],
        analysis=analysis,
    )
    print(f"✅ 笔记已生成：{output_path}")


if __name__ == "__main__":
    main()
