# Obsidian + Kimi AI Research 自动化笔记方案

复刻 B 站视频《Obsidian + Kimi，实现信息搜索+笔记整理自动化》中的工作流：**输入关键词 → AI 自动抓 Reddit 热帖 → 生成结构化痛点分析笔记**。

## 视频核心实现方式

1. **Obsidian 作为笔记容器**：所有素材、分析结果、最终笔记都沉淀在 Obsidian Vault 中。
2. **Kimi K2 Thinking 作为分析引擎**：负责从原始帖子中提炼痛点、需求、机会、趋势。
3. **Reddit 作为信息源**：抓取目标 subreddit 或搜索结果中的热帖。
4. **自动化脚本串联流程**：一条命令触发搜索、分析、落库全过程。

## 本方案目录结构

```
obsidian-ai-research/
├── src/
│   ├── main.py              # 入口：接收主题，触发完整流程
│   ├── reddit_fetcher.py    # Reddit 热帖抓取
│   ├── kimi_analyzer.py     # 调用 Kimi K2 Thinking 分析
│   └── obsidian_writer.py   # 生成 Markdown 写入 Obsidian
├── vault/                   # 可直接作为 Obsidian Vault 打开
│   ├── Templates/
│   ├── Inbox/
│   └── Research/
├── scripts/
│   └── run_research.sh      # 一键运行脚本
├── config.yaml              # 业务配置（主题、subreddit 等）
├── .env                     # 密钥（Kimi / Reddit）
└── requirements.txt
```

## 快速开始

### 1. 安装依赖

```bash
cd ~/Code/obsidian-ai-research
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 2. 配置密钥

复制 `.env.example` 为 `.env` 并填写：

```bash
cp .env.example .env
```

- `KIMI_API_KEY`：从 [Moonshot 开放平台](https://platform.moonshot.cn/) 获取。
- Reddit 部分：如需抓取更多内容，可申请 [Reddit App](https://www.reddit.com/prefs/apps) 填写 `REDDIT_CLIENT_ID` 等；不填时脚本会使用公开 RSS/搜索兜底。

### 3. 验证流程（Demo 模式，无需 API）

```bash
./scripts/run_research.sh "AI note-taking" "obsidian,automation,kimi" --demo
```

### 4. 正式运行

```bash
./scripts/run_research.sh "AI note-taking"
```

或带关键词：

```bash
python src/main.py --topic "AI note-taking" --keywords "obsidian,automation,kimi"
```

### 4. 在 Obsidian 中查看

用 Obsidian 打开 `vault/` 文件夹，生成的笔记位于 `Research/`。

## 进阶：Obsidian 内一键触发

1. 安装 **Templater** 插件。
2. 在模板中调用系统命令：

```markdown
<%* await tp.system.suggester(["研究"], ["research"]) %>
<%* const topic = await tp.system.prompt("研究主题") %>
<%* await tp.user.runResearch(topic) %>
```

3. 配置 Templater 的 User Script Function，指向 `scripts/run_research.sh`。

## 自定义配置

编辑 `config.yaml`：

- `subreddits`：关注哪些社区。
- `post_limit`：每个社区抓多少帖子。
- `analysis_model`：Kimi 模型名。
- `vault_path`：Obsidian Vault 路径。

## 关于 Reddit 抓取

Reddit 公开接口目前对未认证请求限制较严，建议申请 [Reddit App](https://www.reddit.com/prefs/apps) 并填写 `.env`：

```env
REDDIT_CLIENT_ID=your-app-id
REDDIT_CLIENT_SECRET=your-app-secret
```

不配置时脚本会尝试公开接口，很可能返回 403；配置后通过 PRAW 抓取更稳定。

## 依赖

- Python 3.10+
- `openai`, `praw`, `pyyaml`, `python-dotenv`, `requests`
- Obsidian（桌面端）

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
