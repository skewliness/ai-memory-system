#!/usr/bin/env python3
"""
记忆树 MCP Server - 轻量级跨会话记忆管理
"""
import json
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from mcp.server import Server
from mcp.types import Tool, TextContent

# ==================== 配置 ====================
MEMORY_FILE = Path.home() / ".memory-tree.json"
DECAY_RATE = 0.02
ARCHIVE_THRESHOLD = 0.5
DELETE_THRESHOLD = 0.1

app = Server("memory-tree")


# ==================== 核心类 ====================
class MemoryTree:
    """记忆树管理器"""

    def __init__(self, filepath: Path):
        self.filepath = filepath
        self.data = self._load()

    def _load(self) -> dict:
        """加载记忆树数据"""
        if self.filepath.exists():
            try:
                return json.loads(self.filepath.read_text(encoding="utf-8"))
            except Exception as e:
                print(f"加载记忆树失败: {e}")
                return self._empty_data()
        return self._empty_data()

    def _empty_data(self) -> dict:
        """创建空数据结构"""
        return {
            "memories": {},
            "config": {
                "decay_rate": DECAY_RATE,
                "archive_threshold": ARCHIVE_THRESHOLD,
                "delete_threshold": DELETE_THRESHOLD,
                "permanent_exemption": True
            },
            "archived": {}
        }

    def _save(self) -> bool:
        """保存记忆树数据"""
        try:
            self.filepath.write_text(
                json.dumps(self.data, ensure_ascii=False, indent=2),
                encoding="utf-8"
            )
            return True
        except Exception as e:
            return {"error": f"保存失败: {e}"}

    def add(self, title: str, content: str, confidence: float = 0.8,
            priority: str = "P1", tags: list = None, permanent: bool = False) -> dict:
        """添加新记忆"""
        mem_id = f"mem_{uuid.uuid4().hex[:8]}"
        now = datetime.now(timezone.utc).isoformat()

        # 去重检查
        for existing_id, existing in self.data["memories"].items():
            if existing["title"] == title:
                return {"error": f"记忆已存在: {existing_id}", "existing": existing_id}

        self.data["memories"][mem_id] = {
            "id": mem_id,
            "title": title,
            "content": content,
            "confidence": confidence,
            "priority": priority,
            "permanent": permanent,
            "created_at": now,
            "last_accessed": now,
            "access_count": 0,
            "tags": tags or []
        }

        self._save()
        return {"success": True, "id": mem_id, "title": title}

    def get(self, mem_id: str) -> Optional[dict]:
        """获取单条记忆"""
        mem = self.data["memories"].get(mem_id)
        if mem:
            # 更新访问信息
            mem["last_accessed"] = datetime.now(timezone.utc).isoformat()
            mem["access_count"] = mem.get("access_count", 0) + 1
            # 轻微提升置信度
            mem["confidence"] = min(1.0, mem["confidence"] + 0.05)
            self._save()
        return mem

    def search(self, query: str = "", tags: list = None,
               min_confidence: float = 0.0, limit: int = 10) -> list:
        """搜索记忆"""
        results = []
        query_lower = query.lower()
        tags_set = set(tags or [])

        for mem_id, mem in self.data["memories"].items():
            # 置信度过滤
            if mem["confidence"] < min_confidence:
                continue

            # 标签过滤（如果有指定标签）
            if tags_set and not tags_set.intersection(set(mem.get("tags", []))):
                continue

            # 关键词匹配
            if query:
                match = (
                    query_lower in mem["title"].lower() or
                    query_lower in mem["content"].lower()
                )
                if not match:
                    continue

            results.append({
                "id": mem_id,
                "title": mem["title"],
                "content": mem["content"][:200] + "..." if len(mem["content"]) > 200 else mem["content"],
                "confidence": mem["confidence"],
                "priority": mem["priority"],
                "tags": mem.get("tags", [])
            })

        # 按置信度和优先级排序
        priority_order = {"P0": 0, "P1": 1, "P2": 2, "P3": 3}
        results.sort(key=lambda x: (
            priority_order.get(x["priority"], 4),
            -x["confidence"]
        ))

        return results[:limit]

    def load_relevant(self, context: str = "", working_dir: str = "",
                      limit: int = 5) -> dict:
        """加载相关记忆（会话启动时调用）"""
        # 从工作目录提取关键词
        dir_keywords = []
        if working_dir:
            parts = Path(working_dir).parts
            dir_keywords = [p.lower() for p in parts if len(p) > 2]

        # 收集所有可能的标签
        all_tags = set()
        for mem in self.data["memories"].values():
            all_tags.update(mem.get("tags", []))

        # 匹配相关标签
        matched_tags = set()
        for tag in all_tags:
            tag_lower = tag.lower()
            if any(keyword in tag_lower for keyword in dir_keywords):
                matched_tags.add(tag)

        # 搜索高置信度记忆
        results = self.search(
            query=context,
            tags=list(matched_tags) if matched_tags else None,
            min_confidence=0.7,
            limit=limit
        )

        return {
            "loaded": len(results),
            "working_dir": str(working_dir),
            "matched_tags": list(matched_tags),
            "memories": results
        }

    def update(self, mem_id: str, **kwargs) -> dict:
        """更新记忆"""
        if mem_id not in self.data["memories"]:
            return {"error": "记忆不存在"}

        # 白名单过滤：只允许更新这些字段
        allowed_keys = {"title", "content", "confidence", "priority", "tags", "permanent"}
        filtered_kwargs = {k: v for k, v in kwargs.items() if k in allowed_keys}

        if not filtered_kwargs:
            return {"error": "没有有效的字段可更新"}

        mem = self.data["memories"][mem_id]

        for key, value in filtered_kwargs.items():
            mem[key] = value

        mem["last_accessed"] = datetime.now(timezone.utc).isoformat()
        self._save()
        return {"success": True, "id": mem_id, "updated": list(filtered_kwargs.keys())}

    def delete(self, mem_id: str, permanent: bool = False) -> dict:
        """删除记忆"""
        if mem_id in self.data["memories"]:
            mem = self.data["memories"][mem_id]
            if mem.get("permanent") and not permanent:
                return {"error": "这是永久记忆，需要 permanent=True 才能删除"}

            del self.data["memories"][mem_id]
            self._save()
            return {"success": True, "deleted": mem_id}

        return {"error": "记忆不存在"}

    def maintain(self) -> dict:
        """维护记忆树：衰减、归档、清理"""
        now = datetime.now(timezone.utc)
        stats = {"decayed": 0, "archived": 0, "deleted": 0, "errors": []}

        to_archive = []
        to_delete = []

        for mem_id, mem in list(self.data["memories"].items()):
            # 跳过永久记忆
            if mem.get("permanent"):
                continue

            try:
                # 计算衰减（安全地解析 datetime）
                created_str = mem.get("created_at", "")
                if not created_str:
                    stats["errors"].append(f"{mem_id}: missing created_at")
                    continue

                created = datetime.fromisoformat(created_str.replace("Z", "+00:00"))
                days_since = (now - created).days

                if days_since > 0:
                    decay = days_since * DECAY_RATE
                    mem["confidence"] = max(0, mem["confidence"] - decay)
                    stats["decayed"] += 1

                # 归档低置信度
                if mem["confidence"] < ARCHIVE_THRESHOLD:
                    to_archive.append(mem_id)

                # 删除极低置信度
                if mem["confidence"] < DELETE_THRESHOLD:
                    to_delete.append(mem_id)

            except (ValueError, TypeError) as e:
                stats["errors"].append(f"{mem_id}: {e}")
                continue

        # 执行归档
        for mem_id in to_archive:
            if mem_id in self.data["memories"]:
                self.data["archived"][mem_id] = self.data["memories"].pop(mem_id)
                stats["archived"] += 1

        # 执行删除
        for mem_id in to_delete:
            if mem_id in self.data["archived"]:
                del self.data["archived"][mem_id]
            elif mem_id in self.data["memories"]:
                del self.data["memories"][mem_id]
            stats["deleted"] += 1

        self._save()
        return stats

    def get_stats(self) -> dict:
        """获取统计信息"""
        memories = list(self.data["memories"].values())

        # 标签统计
        tag_counts = {}
        for mem in memories:
            for tag in mem.get("tags", []):
                tag_counts[tag] = tag_counts.get(tag, 0) + 1

        # 优先级分布
        priority_counts = {"P0": 0, "P1": 0, "P2": 0, "P3": 0}
        for mem in memories:
            p = mem.get("priority", "P1")
            priority_counts[p] = priority_counts.get(p, 0) + 1

        return {
            "total": len(memories),
            "archived": len(self.data.get("archived", {})),
            "permanent": sum(1 for m in memories if m.get("permanent")),
            "avg_confidence": sum(m["confidence"] for m in memories) / len(memories) if memories else 0,
            "priority_distribution": priority_counts,
            "top_tags": sorted(tag_counts.items(), key=lambda x: -x[1])[:10]
        }


# 全局实例
tree = MemoryTree(MEMORY_FILE)


# ==================== MCP 工具 ====================

@app.list_tools()
async def list_tools() -> list[Tool]:
    """列出可用工具"""
    return [
        Tool(
            name="memory_load",
            description="加载相关记忆（会话启动时调用）。根据工作目录和上下文自动匹配相关记忆。",
            inputSchema={
                "type": "object",
                "properties": {
                    "context": {
                        "type": "string",
                        "description": "当前上下文/任务描述"
                    },
                    "working_dir": {
                        "type": "string",
                        "description": "当前工作目录"
                    },
                    "limit": {
                        "type": "integer",
                        "description": "返回数量限制",
                        "default": 5
                    }
                }
            }
        ),
        Tool(
            name="memory_add",
            description="添加新记忆。自动去重，自动生成 ID。",
            inputSchema={
                "type": "object",
                "properties": {
                    "title": {"type": "string", "description": "记忆标题"},
                    "content": {"type": "string", "description": "记忆内容"},
                    "confidence": {"type": "number", "description": "置信度 0-1", "default": 0.8},
                    "priority": {"type": "string", "description": "优先级 P0-P3", "default": "P1"},
                    "tags": {"type": "array", "items": {"type": "string"}, "description": "标签列表"},
                    "permanent": {"type": "boolean", "description": "是否永久", "default": false}
                },
                "required": ["title", "content"]
            }
        ),
        Tool(
            name="memory_search",
            description="搜索记忆。支持关键词、标签、置信度过滤。",
            inputSchema={
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "搜索关键词"},
                    "tags": {"type": "array", "items": {"type": "string"}, "description": "标签过滤"},
                    "min_confidence": {"type": "number", "description": "最低置信度", "default": 0.0},
                    "limit": {"type": "integer", "description": "返回数量", "default": 10}
                }
            }
        ),
        Tool(
            name="memory_get",
            description="获取单条记忆的完整内容（访问会更新统计）",
            inputSchema={
                "type": "object",
                "properties": {
                    "id": {"type": "string", "description": "记忆 ID"}
                },
                "required": ["id"]
            }
        ),
        Tool(
            name="memory_update",
            description="更新已有记忆",
            inputSchema={
                "type": "object",
                "properties": {
                    "id": {"type": "string", "description": "记忆 ID"},
                    "title": {"type": "string", "description": "新标题"},
                    "content": {"type": "string", "description": "新内容"},
                    "confidence": {"type": "number", "description": "新置信度"},
                    "priority": {"type": "string", "description": "新优先级"},
                    "tags": {"type": "array", "items": {"type": "string"}, "description": "新标签"}
                },
                "required": ["id"]
            }
        ),
        Tool(
            name="memory_delete",
            description="删除记忆",
            inputSchema={
                "type": "object",
                "properties": {
                    "id": {"type": "string", "description": "记忆 ID"},
                    "permanent": {"type": "boolean", "description": "强制删除永久记忆", "default": false}
                },
                "required": ["id"]
            }
        ),
        Tool(
            name="memory_maintain",
            description="维护记忆树：衰减旧记忆、归档低置信度、清理过期记忆",
            inputSchema={
                "type": "object",
                "properties": {}
            }
        ),
        Tool(
            name="memory_stats",
            description="获取记忆树统计信息",
            inputSchema={
                "type": "object",
                "properties": {}
            }
        )
    ]


@app.call_tool()
async def call_tool(name: str, arguments: Any) -> list[TextContent]:
    """调用工具"""

    def _format_result(result: Any) -> str:
        """格式化结果"""
        if isinstance(result, dict):
            return json.dumps(result, ensure_ascii=False, indent=2)
        return str(result)

    if name == "memory_load":
        result = tree.load_relevant(
            context=arguments.get("context", ""),
            working_dir=arguments.get("working_dir", ""),
            limit=arguments.get("limit", 5)
        )
        return [TextContent(type="text", text=_format_result(result))]

    elif name == "memory_add":
        result = tree.add(
            title=arguments["title"],
            content=arguments["content"],
            confidence=arguments.get("confidence", 0.8),
            priority=arguments.get("priority", "P1"),
            tags=arguments.get("tags"),
            permanent=arguments.get("permanent", False)
        )
        return [TextContent(type="text", text=_format_result(result))]

    elif name == "memory_search":
        results = tree.search(
            query=arguments.get("query", ""),
            tags=arguments.get("tags"),
            min_confidence=arguments.get("min_confidence", 0.0),
            limit=arguments.get("limit", 10)
        )
        return [TextContent(type="text", text=_format_result(results))]

    elif name == "memory_get":
        result = tree.get(arguments["id"])
        if result:
            return [TextContent(type="text", text=_format_result(result))]
        return [TextContent(type="text", text=json.dumps({"error": "记忆不存在"}))]

    elif name == "memory_update":
        # 白名单过滤：只传递安全参数
        allowed_keys = {"id", "title", "content", "confidence", "priority", "tags", "permanent"}
        filtered_args = {k: v for k, v in arguments.items() if k in allowed_keys}
        result = tree.update(filtered_args.pop("id"), **filtered_args)
        return [TextContent(type="text", text=_format_result(result))]

    elif name == "memory_delete":
        result = tree.delete(
            arguments["id"],
            permanent=arguments.get("permanent", False)
        )
        return [TextContent(type="text", text=_format_result(result))]

    elif name == "memory_maintain":
        result = tree.maintain()
        return [TextContent(type="text", text=_format_result(result))]

    elif name == "memory_stats":
        result = tree.get_stats()
        return [TextContent(type="text", text=_format_result(result))]

    return [TextContent(type="text", text=json.dumps({"error": "未知工具"}))]


# ==================== 启动 ====================
if __name__ == "__main__":
    import asyncio

    async def main():
        from mcp.server.stdio import stdio_server

        async with stdio_server() as (read_stream, write_stream):
            await app.run(
                read_stream,
                write_stream,
                app.create_initialization_options()
            )

    asyncio.run(main())
