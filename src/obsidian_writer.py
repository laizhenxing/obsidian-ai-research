"""将分析结果写入 Obsidian Vault。"""

import os
import re
from datetime import datetime
from pathlib import Path
from typing import Dict, List


class ObsidianWriter:
    def __init__(self, vault_path: str, output_dir: str = "Research", template_path: str = "Templates/AI Research Template.md"):
        self.vault_path = Path(vault_path).expanduser().resolve()
        self.output_dir = self.vault_path / output_dir
        self.template_path = self.vault_path / template_path
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def render(
        self,
        topic: str,
        keywords: List[str],
        posts: List[dict],
        analysis: Dict[str, str],
    ) -> Path:
        template = self._load_template()
        today = datetime.now().strftime("%Y-%m-%d")
        safe_topic = re.sub(r"[^\w\s-]", "", topic).strip().replace(" ", "-")
        filename = f"{today}-{safe_topic}.md"
        output_path = self.output_dir / filename

        title = f"{topic} 研究报告"
        topic_tag = safe_topic.lower()

        sources = "\n".join(
            f"- [{p.get('title', '')}]({p.get('permalink', '')}) (r/{p.get('subreddit', '')}, {p.get('score', 0)} upvotes)"
            for p in posts[:20]
        )

        raw_materials = "\n\n".join(
            f"### [{p.get('title', '')}]({p.get('permalink', '')})\n{p.get('selftext', '')[:800]}"
            for p in posts[:10]
        )

        placeholders = {
            "title": title,
            "date": today,
            "topic": topic,
            "topic_tag": topic_tag,
            "keywords": ", ".join(keywords),
            "sources": sources,
            "pain_points": analysis.get("pain_points", ""),
            "user_needs": analysis.get("user_needs", ""),
            "opportunities": analysis.get("opportunities", ""),
            "trends": analysis.get("trends", ""),
            "actions": analysis.get("actions", ""),
            "raw_materials": raw_materials,
        }

        note = template
        for key, value in placeholders.items():
            note = note.replace(f"{{{{{key}}}}}", str(value))

        output_path.write_text(note, encoding="utf-8")
        return output_path

    def _load_template(self) -> str:
        if self.template_path.exists():
            return self.template_path.read_text(encoding="utf-8")
        return self._default_template()

    @staticmethod
    def _default_template() -> str:
        return """---
title: "{{title}}"
date: "{{date}}"
source: "Reddit"
model: "Kimi K2 Thinking"
tags:
  - ai-research
  - reddit
  - "{{topic_tag}}"
---

# {{title}}

## 研究主题
{{topic}}

## 关键词
{{keywords}}

## 数据来源
{{sources}}

## 核心痛点
{{pain_points}}

## 用户需求
{{user_needs}}

## 产品机会
{{opportunities}}

## 趋势与洞察
{{trends}}

## 可行动作
{{actions}}

## 原始素材
{{raw_materials}}
"""
