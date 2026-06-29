"""Reddit → Obsidian Inbox 流程入口。"""

import argparse
import os
import sys
import time
from datetime import datetime
from pathlib import Path

import yaml
from dotenv import load_dotenv
from playwright.sync_api import TimeoutError as PlaywrightTimeoutError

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
    parser.add_argument(
        "--headless",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="是否无头模式（默认启用，--no-headless 可禁用）",
    )
    args = parser.parse_args()

    config_path = Path(args.config)
    if not config_path.is_absolute():
        config_path = Path(__file__).parent.parent / config_path
    try:
        config = load_config(str(config_path))
    except FileNotFoundError:
        print(f"❌ 配置文件不存在：{config_path}", file=sys.stderr)
        sys.exit(1)
    except yaml.YAMLError as e:
        print(f"❌ 配置文件格式错误：{config_path}\n{e}", file=sys.stderr)
        sys.exit(1)
    except Exception as e:
        print(f"❌ 读取配置文件失败：{config_path}\n{e}", file=sys.stderr)
        sys.exit(1)

    source = args.source or config.get("source", "home")
    print(f"🎯 数据源：{source}")

    fetcher = RedditEdgeFetcher(
        edge_exe=config.get("edge_executable_path", ""),
        profile_path=config.get("edge_profile_path", ""),
    )

    limit = config.get("inbox_post_limit") or config.get("post_limit", 20)
    time_filter = config.get("inbox_time_filter") or config.get("time_filter", "day")

    if source == "home":
        sort = "best"
    elif source == "subreddits":
        sort = config.get("inbox_sort") or config.get("sort", "hot")
    elif source == "search":
        sort = config.get("inbox_search_sort", "relevance")
    else:
        sort = "best"

    posts = []
    last_error = None
    try:
        for attempt in range(2):
            try:
                if source == "home":
                    posts = fetcher.fetch_home(
                        limit=limit, sort=sort, time_filter=time_filter, headless=args.headless
                    )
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
                last_error = None
                break
            except (PlaywrightTimeoutError, ConnectionError) as e:
                last_error = e
                print(f"⚠️ 抓取失败（第 {attempt + 1} 次）：{e}", file=sys.stderr)
                if attempt == 0:
                    time.sleep(1)
    finally:
        fetcher.close()

    if last_error is not None:
        print(f"❌ 抓取最终失败：{last_error}", file=sys.stderr)
        sys.exit(1)

    print(f"📥 本次抓取 {len(posts)} 条帖子")

    if len(posts) == 0:
        print("ℹ️ 本次未抓取到帖子，跳过缓存更新与笔记渲染。")
        return

    for post in posts:
        post["source"] = source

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
        try:
            analysis = analyzer.analyze(
                topic="Reddit Daily Inbox",
                keywords=[],
                posts=posts_to_analyze,
                temperature=kimi_cfg.get("temperature", 0.5),
                max_tokens=kimi_cfg.get("max_tokens", 8192),
            )
        except Exception as e:
            print(f"⚠️ Kimi 调用失败：{e}", file=sys.stderr)
            analysis = {}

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
