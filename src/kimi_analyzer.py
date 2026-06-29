"""调用 Kimi K2 Thinking 分析 Reddit 帖子。"""

import json
import os
from dataclasses import asdict
from typing import Dict, List

from openai import OpenAI


class KimiAnalyzer:
    def __init__(self, api_key: str = "", base_url: str = "https://api.moonshot.cn/v1", model: str = "kimi-k2-thinking"):
        self.api_key = api_key or os.getenv("KIMI_API_KEY", "")
        self.base_url = base_url
        self.model = model
        self.client = OpenAI(api_key=self.api_key, base_url=self.base_url) if self.api_key else None

    def analyze(
        self,
        topic: str,
        keywords: List[str],
        posts: List[dict],
        temperature: float = 0.5,
        max_tokens: int = 8192,
    ) -> Dict[str, str]:
        if not self.client:
            return self._placeholder_analysis(topic)
        prompt = self._build_prompt(topic, keywords, posts)
        response = self.client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": "你是一位资深产品研究员，擅长从社区讨论中提炼用户痛点、需求、产品机会和行动建议。请用中文输出。"},
                {"role": "user", "content": prompt},
            ],
            temperature=temperature,
            max_tokens=max_tokens,
        )
        content = response.choices[0].message.content or ""
        return self._parse_response(content)

    def _placeholder_analysis(self, topic: str) -> Dict[str, str]:
        return {
            "pain_points": f"- 未配置 KIMI_API_KEY，此为占位结果\n- 示例痛点：{topic} 用户苦于信息过载和手动整理",
            "user_needs": "- 自动化信息收集\n- 智能归类与摘要\n- 跨文档问答",
            "opportunities": "- 接入 Kimi K2 Thinking 进行长文本分析\n- 结合 Obsidian 模板沉淀研究笔记",
            "trends": "- AI 与笔记工具深度集成\n- 从信息消费到洞察产出自动化",
            "actions": "- 在 .env 中配置 KIMI_API_KEY\n- 申请 Reddit API 凭证\n- 运行正式研究命令",
        }

    def _build_prompt(self, topic: str, keywords: List[str], posts: List[dict]) -> str:
        lines = [
            f"研究主题：{topic}",
            f"关键词：{', '.join(keywords)}",
            f"共收集 {len(posts)} 条 Reddit 帖子。请基于这些帖子完成分析，输出严格 JSON 格式：",
            "",
            "```json",
            "{",
            '  "pain_points": "核心痛点（Markdown 列表）",',
            '  "user_needs": "用户需求（Markdown 列表）",',
            '  "opportunities": "产品机会（Markdown 列表）",',
            '  "trends": "趋势与洞察（Markdown 列表）",',
            '  "actions": "可行动作（Markdown 列表）"',
            "}",
            "```",
            "",
            "原始帖子：",
        ]
        for idx, post in enumerate(posts[:30], 1):
            lines.append(f"{idx}. [{post.get('subreddit', '')}] {post.get('title', '')}")
            text = post.get("selftext", "")[:600]
            if text:
                lines.append(f"   内容：{text}")
            lines.append(f"   链接：{post.get('permalink', '')}")
            lines.append("")
        return "\n".join(lines)

    def _parse_response(self, content: str) -> Dict[str, str]:
        # 先尝试从代码块中提取 JSON
        import re
        match = re.search(r"```json\s*(.*?)\s*```", content, re.DOTALL)
        if match:
            json_str = match.group(1)
        else:
            json_str = content

        # 清理可能的 markdown 标记
        json_str = json_str.strip()
        try:
            data = json.loads(json_str)
        except json.JSONDecodeError:
            # 兜底：直接按段落拆分
            data = {
                "pain_points": content,
                "user_needs": "",
                "opportunities": "",
                "trends": "",
                "actions": "",
            }

        defaults = {
            "pain_points": "",
            "user_needs": "",
            "opportunities": "",
            "trends": "",
            "actions": "",
        }
        defaults.update(data)
        return defaults
