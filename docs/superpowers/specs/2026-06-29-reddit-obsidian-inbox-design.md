# Reddit → Obsidian Inbox 自动化抓取方案设计

## 1. 背景与目标

用户已使用 Edge 浏览器登录 Reddit，希望把 Reddit 上的资讯自动抓取到系统 Obsidian 主库，沉淀到 `Inbox` 下。要求：

- 复用 Edge 的登录态，避免重新登录。
- 数据源可切换：Reddit 首页/Best、指定 subreddit、关键词搜索。
- 默认每天自动抓取一次，同时支持手动触发。
- 保存到系统 Obsidian Vault 的 `Inbox/Reddit Inbox.md`。
- 已抓取过的帖子不再重复创建，只更新评论数、投票等会变动的字段。
- 同时保留原始帖子列表和 AI 总结。

## 2. 运行环境

- macOS（用户当前环境）
- Obsidian Vault：`/Volumes/Data/Files/obs_storehouse`
- Edge 浏览器：`/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge`
- Edge profile：`~/Library/Application Support/Microsoft Edge/Default`
- 项目目录：`~/Code/obsidian-ai-research`

## 3. 总体架构

```
┌─────────────────┐     ┌──────────────────────┐     ┌─────────────────┐
│  Edge profile   │────▶│  reddit_edge_fetcher │────▶│  post_cache     │
│  (copy & launch)│     │  (Playwright + Edge) │     │  (JSON/SQLite)  │
└─────────────────┘     └──────────────────────┘     └────────┬────────┘
                                                              │
                       ┌──────────────────────┐              │
                       │  kimi_analyzer       │◀─────────────┘
                       │  (AI 总结，可选)     │
                       └──────────┬───────────┘
                                  │
                                  ▼
                       ┌──────────────────────┐
                       │  obsidian_writer     │
                       │  (Inbox/Reddit       │
                       │   Inbox.md)          │
                       └──────────────────────┘
```

## 4. 关键组件

### 4.1 `reddit_edge_fetcher.py`

负责启动 Edge、访问 Reddit、解析帖子。

- `ensure_edge_state()`：把 Edge 的 `Default` profile 复制到临时目录（排除 `LOCK`、`Singleton*` 等锁定文件），作为 Playwright 的 user-data-dir。
- `fetch_home(limit, sort, time_filter)`：抓取 `https://www.reddit.com/`（Best）、`/hot/`、`/new/`、`/top/?t=...`。
- `fetch_subreddits(subs, limit, sort, time_filter)`：逐个抓取指定社区。
- `search_reddit(query, limit, sort, time_filter)`：抓取 Reddit 搜索结果页。
- 返回统一的数据结构：
  ```python
  @dataclass
  class RedditPost:
      title: str
      subreddit: str
      author: str
      score: int
      num_comments: int
      permalink: str
      url: str
      selftext: str
      created_utc: float
  ```

### 4.2 `post_cache.py`

本地缓存，避免重复并支持增量更新。

- 存储位置：`data/reddit_cache.json`（相对于项目根目录）。
- 以 `permalink` 作为主键。
- 每个条目包含：
  - 帖子基础字段（title、subreddit、author、permalink、url、selftext、created_utc）
  - 动态字段（score、num_comments）
  - 元数据：`first_seen_at`、`last_updated_at`、`source`（home/subreddit/search）
- `merge(posts)`：
  - 新帖子：插入，设置 `first_seen_at` 和 `last_updated_at`。
  - 已存在帖子：更新 `score`、`num_comments`、`selftext`、URL、作者等，刷新 `last_updated_at`。
- `get_all()`：按 `last_updated_at` 倒序返回。
- `get_today_new()`：返回 `first_seen_at` 为今天的帖子。

### 4.3 `kimi_analyzer.py`（复用现有模块）

- 输入缓存中本次有变动的帖子列表。
- 输出结构化分析：核心痛点、用户需求、产品机会、趋势洞察、可行动作。
- 若未配置 `KIMI_API_KEY` 或调用失败，则降级为只保存原文列表。

### 4.4 `obsidian_writer.py`（扩展）

- 新增支持写入 `Inbox/Reddit Inbox.md`。
- 每次抓取后重新渲染整篇笔记，内容来自缓存，确保 Obsidian 里的数据与缓存一致。
- 笔记结构：
  ```markdown
  ---
  title: "Reddit Inbox"
  date: "2026-06-29"
  source: "Reddit"
  tags:
    - reddit
    - inbox
  ---

  # Reddit Inbox

  最后更新：2026-06-29 09:00
  本次新增：3 条
  已收集总数：42 条

  ## 今日新增

  - [title](permalink) · r/subreddit · ↑12 · 💬3

  ## 全部已收集

  - [title](permalink) · r/subreddit · ↑45 · 💬12
    > 正文摘要...

  ## AI 总结

  ...
  ```

### 4.5 调度与触发

- `schedule` 配置：
  ```yaml
  schedule:
    enabled: true        # 是否启用每日自动
    time: "09:00"        # 每天运行时间
  ```
- `scripts/run_reddit_inbox.sh`：手动/一次性触发入口，激活 venv 后执行 `python src/main.py --now`。
- `launchd`：当 `schedule.enabled=true` 时，生成并加载 `~/Library/LaunchAgents/com.user.reddit-obsidian-inbox.plist`，每天指定时间调用 `run_reddit_inbox.sh`。
- `main.py` 支持参数：
  - `--now`：立即运行一次，不依赖调度。
  - `--config`：指定配置文件。
  - `--source home|subreddits|search`：临时覆盖数据源。

## 5. 配置示例

```yaml
# config.yaml
source: "home"                          # home | subreddits | search
subreddits:
  - ObsidianMD
  - productivity
search_query: "AI note taking"
post_limit: 20
sort: "best"                            # best | hot | new | top
time_filter: "day"                      # hour | day | week | month | year

edge_profile_path: "~/Library/Application Support/Microsoft Edge/Default"
edge_executable_path: "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge"

vault_path: "/Volumes/Data/Files/obs_storehouse"
inbox_path: "Inbox/Reddit Inbox.md"
cache_path: "./data/reddit_cache.json"
update_existing: true

schedule:
  enabled: true
  time: "09:00"

kimi:
  base_url: "https://api.moonshot.cn/v1"
  model: "kimi-k2-thinking"
  temperature: 0.5
  max_tokens: 8192
```

## 6. 数据流

1. **调度触发**：launchd 到点调用 `run_reddit_inbox.sh`，或用户手动运行 `--now`。
2. **准备登录态**：复制 Edge profile 到临时目录。
3. **抓取**：根据 `source` 选择首页/社区/搜索，解析帖子列表。
4. **缓存合并**：把抓取结果合并到 `reddit_cache.json`，新帖子新增，旧帖子更新动态字段。
5. **AI 分析**（可选）：对本次新增/有变动的帖子调用 Kimi 生成总结。
6. **写入 Obsidian**：从缓存重新渲染 `Inbox/Reddit Inbox.md`。
7. **清理**：删除临时 Edge profile，记录运行日志。

## 7. 错误处理

| 场景 | 处理策略 |
|------|----------|
| Edge profile 复制失败（文件锁定） | 报错并提示用户临时关闭 Edge，或重试一次；仍失败则退出 |
| Reddit 页面加载超时/反爬 | 重试一次；仍失败则保留上次缓存，不更新 Obsidian |
| 解析到的帖子数为 0 | 记录日志，不覆盖 Obsidian 笔记 |
| Kimi API 失败/未配置 | 跳过 AI 总结，仅保存/更新原文列表 |
| Vault/Inbox 目录不存在 | 自动创建 |
| 缓存文件损坏 | 备份旧文件，重建空缓存 |

## 8. 安全与隐私

- Edge profile 只在本地复制和使用，不会上传。
- Reddit 登录态仅用于本地抓取，不泄露给第三方。
- `KIMI_API_KEY` 通过 `.env` 管理，不写入代码或配置。

## 9. 验证方式

1. 手动运行 `python src/main.py --now`，检查：
   - 命令正常结束，无报错。
   - `data/reddit_cache.json` 有数据。
   - `/Volumes/Data/Files/obs_storehouse/Inbox/Reddit Inbox.md` 生成或更新。
2. 再次运行 `--now`，验证：
   - 已存在的帖子没有重复出现。
   - 评论数/投票数被更新。
3. 检查 launchd 是否加载：
   - `launchctl list | grep com.user.reddit-obsidian-inbox`
4. 模拟关闭 Kimi API，验证降级为只保存原文。

## 10. 后续可扩展

- 按 subreddit 或时间归档旧帖子到 `Reddit/Archive/`。
- 支持抓取帖子详情页，获取完整评论。
- 增加过滤规则（最小分数、排除特定社区）。
- 支持多 vault 输出。
