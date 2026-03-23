#!/usr/bin/env python3
"""
向量记忆 MCP Server - 基于语义搜索的记忆管理
使用 LanceDB + SentenceTransformer 实现语义相似度搜索
"""
import json
import os
import logging
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional, List

from mcp.server import Server
from mcp.types import Tool, TextContent

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# ==================== 配置 ====================
MEMORY_FILE = Path.home() / ".memory-tree.json"
VECTOR_DB_DIR = Path.home() / ".agent-memory" / "vector_db"
DB_NAME = "memory_vectors"
TABLE_NAME = "memories"
EMBEDDING_MODEL = "all-MiniLM-L6-v2"
EMBEDDING_DIM = 384
SIMILARITY_THRESHOLD = 0.1

app = Server("vector-memory")

# ==================== 依赖检查 ====================
try:
    import lancedb
    from sentence_transformers import SentenceTransformer
    import pyarrow as pa
    DEPENDENCIES_OK = True
except ImportError as e:
    logger.error(f"缺少依赖: {e}")
    logger.error("请运行: pip install lancedb sentence-transformers pyarrow")
    DEPENDENCIES_OK = False


# ==================== 数据类 ====================
class MemoryRecord:
    def __init__(self, id: str, title: str, content: str, tags: List[str],
                 priority: str, confidence: float, permanent: bool = False):
        self.id = id
        self.title = title
        self.content = content
        self.tags = tags
        self.priority = priority
        self.confidence = confidence
        self.permanent = permanent

    @classmethod
    def from_dict(cls, data: dict) -> "MemoryRecord":
        return cls(
            id=data.get("id", ""),
            title=data.get("title", ""),
            content=data.get("content", ""),
            tags=data.get("tags", []),
            priority=data.get("priority", "P2"),
            confidence=data.get("confidence", 0.5),
            permanent=data.get("permanent", False)
        )

    def get_search_text(self) -> str:
        tags_str = " ".join(self.tags) if self.tags else ""
        return f"{self.title}\n{self.content}\n{tags_str}".strip()


# ==================== 核心类 ====================
class EmbeddingModel:
    def __init__(self):
        self._model = None

    @property
    def model(self):
        if self._model is None:
            logger.info(f"加载嵌入模型: {EMBEDDING_MODEL}")
            self._model = SentenceTransformer(EMBEDDING_MODEL)
            logger.info(f"模型加载完成，维度: {self._model.get_sentence_embedding_dimension()}")
        return self._model

    def encode(self, texts: List[str]) -> List[List[float]]:
        embeddings = self.model.encode(
            texts,
            convert_to_numpy=True,
            show_progress_bar=len(texts) > 10
        )
        return embeddings.tolist()

    def encode_single(self, text: str) -> List[float]:
        return self.encode([text])[0]


class VectorDatabase:
    def __init__(self):
        self.db = None
        self.table = None
        os.makedirs(VECTOR_DB_DIR, exist_ok=True)

    def connect(self):
        db_uri = os.path.join(VECTOR_DB_DIR, DB_NAME)
        self.db = lancedb.connect(db_uri)

        schema = pa.schema([
            pa.field("id", pa.string()),
            pa.field("vector", pa.list_(pa.float32(), EMBEDDING_DIM)),
            pa.field("title", pa.string()),
            pa.field("content", pa.string()),
            pa.field("tags", pa.string()),
            pa.field("priority", pa.string()),
            pa.field("confidence", pa.float64()),
            pa.field("permanent", pa.bool_()),
        ])

        existing_tables = self.db.list_tables().tables
        if TABLE_NAME in existing_tables:
            self.table = self.db.open_table(TABLE_NAME)
            logger.debug(f"打开已有表: {TABLE_NAME}")
        else:
            self.table = self.db.create_table(TABLE_NAME, schema=schema)
            logger.info(f"创建新表: {TABLE_NAME}")

    def add_memories(self, memories: List[MemoryRecord], vectors: List[List[float]]):
        if self.table is None:
            raise RuntimeError("Database not connected")

        if len(memories) != len(vectors):
            raise ValueError(f"memories 与 vectors 数量不一致")

        data = []
        for memory, vector in zip(memories, vectors):
            data.append({
                "id": memory.id,
                "vector": vector,
                "title": memory.title,
                "content": memory.content[:500],
                "tags": ",".join(memory.tags),
                "priority": memory.priority,
                "confidence": memory.confidence,
                "permanent": memory.permanent,
            })
        if data:
            self.table.add(data)
            logger.info(f"已添加 {len(data)} 条记忆到向量数据库")

    def search(self, query_vector: List[float], limit: int = 5) -> List[dict]:
        if self.table is None:
            raise RuntimeError("Database not connected")

        results = self.table.search(query_vector).limit(limit).to_pandas()
        return [
            {
                "id": r["id"],
                "score": float(1 / (1 + r["_distance"])),
                "title": r["title"],
                "content": r["content"],
                "tags": r["tags"].split(",") if r["tags"] else [],
                "priority": r["priority"],
                "confidence": r["confidence"],
            }
            for _, r in results.iterrows()
        ]

    def count(self) -> int:
        if self.table is None:
            return 0
        try:
            return self.table.count_rows()
        except AttributeError:
            return len(self.table.to_pandas())

    def drop_table(self):
        if self.db is None:
            self.connect()
        existing_tables = self.db.list_tables().tables
        if TABLE_NAME in existing_tables:
            self.db.drop_table(TABLE_NAME)
            self.table = None
            logger.info(f"已删除表: {TABLE_NAME}")

    def close(self):
        self.table = None
        self.db = None


class VectorMemorySystem:
    def __init__(self):
        self.embedding_model = EmbeddingModel()
        self.vector_db = VectorDatabase()
        self.memories = {}
        self._load_memory_tree()

    def _load_memory_tree(self):
        if not MEMORY_FILE.exists():
            logger.warning(f"记忆树文件不存在: {MEMORY_FILE}")
            return

        try:
            with open(MEMORY_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
        except (json.JSONDecodeError, OSError) as e:
            logger.error(f"读取记忆树文件失败: {e}")
            return

        memories_data = data.get("memories", {})
        self.memories = {}
        for mem_id, mem_data in memories_data.items():
            try:
                self.memories[mem_id] = MemoryRecord.from_dict(mem_data)
            except Exception as e:
                logger.warning(f"跳过无效记忆 {mem_id}: {e}")

        logger.info(f"已加载 {len(self.memories)} 条记忆")

    def import_to_vector_db(self, force_rebuild: bool = False) -> dict:
        if not DEPENDENCIES_OK:
            return {"error": "依赖未安装，请运行: pip install lancedb sentence-transformers pyarrow"}

        if force_rebuild:
            logger.info("清空向量数据库...")
            self.vector_db.drop_table()

        self.vector_db.connect()

        if not force_rebuild and self.vector_db.count() >= len(self.memories):
            logger.info(f"向量数据库已包含 {self.vector_db.count()} 条记忆，跳过导入")
            return {
                "total": len(self.memories),
                "imported": self.vector_db.count(),
                "skipped": True
            }

        memories_list = list(self.memories.values())
        search_texts = [m.get_search_text() for m in memories_list]

        logger.info(f"正在编码 {len(search_texts)} 条记忆...")
        vectors = self.embedding_model.encode(search_texts)

        logger.info("正在写入向量数据库...")
        self.vector_db.add_memories(memories_list, vectors)

        logger.info(f"完成！向量数据库包含 {self.vector_db.count()} 条记忆")
        return {
            "total": len(self.memories),
            "imported": self.vector_db.count(),
            "skipped": False
        }

    def search(self, query: str, limit: int = 5,
               priority_filter: Optional[str] = None,
               tags_filter: Optional[List[str]] = None) -> List[dict]:
        if not DEPENDENCIES_OK:
            return [{"error": "依赖未安装"}]

        if self.vector_db.table is None:
            self.import_to_vector_db()

        query_vector = self.embedding_model.encode_single(query)
        raw_results = self.vector_db.search(query_vector, limit=limit * 2)

        results = []
        for r in raw_results:
            memory = self.memories.get(r["id"])
            if not memory:
                continue

            if priority_filter and memory.priority != priority_filter:
                continue

            if tags_filter and not any(tag in memory.tags for tag in tags_filter):
                continue

            if r["score"] < SIMILARITY_THRESHOLD:
                continue

            matched_reason = self._get_matched_reason(query, memory, r["score"])
            results.append({
                "id": memory.id,
                "title": memory.title,
                "content": memory.content[:300] + "..." if len(memory.content) > 300 else memory.content,
                "score": r["score"],
                "matched_reason": matched_reason,
                "priority": memory.priority,
                "tags": memory.tags,
                "confidence": memory.confidence
            })

            if len(results) >= limit:
                break

        return results

    def _get_matched_reason(self, query: str, memory: MemoryRecord, score: float) -> str:
        query_lower = query.lower()
        query_words = [w for w in query_lower.split() if len(w) > 1]

        if any(word in memory.title.lower() for word in query_words):
            return f"标题匹配"

        if any(tag.lower() in query_lower for tag in memory.tags):
            matched_tags = [tag for tag in memory.tags if tag.lower() in query_lower]
            return f"标签匹配: {', '.join(matched_tags)}"

        content_words = memory.content.lower().split()
        common_words = set(content_words) & set(query_words)
        if common_words:
            return f"关键词匹配: {', '.join(list(common_words)[:3])}"

        return f"语义相似度: {score:.2%}"

    def get_stats(self) -> dict:
        vector_count = 0
        if self.vector_db.table is not None:
            vector_count = self.vector_db.count()
        elif DEPENDENCIES_OK:
            try:
                self.vector_db.connect()
                vector_count = self.vector_db.count()
            except:
                pass

        return {
            "total_memories": len(self.memories),
            "vector_db_count": vector_count,
            "model": EMBEDDING_MODEL,
            "embedding_dim": EMBEDDING_DIM,
            "dependencies_ok": DEPENDENCIES_OK
        }

    def close(self):
        self.vector_db.close()


# 全局实例
system = VectorMemorySystem()


# ==================== MCP 工具 ====================
@app.list_tools()
async def list_tools() -> list[Tool]:
    """列出可用工具"""
    return [
        Tool(
            name="vector_search",
            description="语义搜索记忆。使用向量嵌入进行语义相似度匹配，比关键词搜索更智能。",
            inputSchema={
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "搜索查询（自然语言）"
                    },
                    "limit": {
                        "type": "integer",
                        "description": "返回数量限制",
                        "default": 5
                    },
                    "priority": {
                        "type": "string",
                        "description": "按优先级过滤 (P0/P1/P2/P3)"
                    },
                    "tags": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "按标签过滤"
                    }
                },
                "required": ["query"]
            }
        ),
        Tool(
            name="vector_import",
            description="导入记忆到向量数据库。首次使用或记忆更新后调用。",
            inputSchema={
                "type": "object",
                "properties": {
                    "force_rebuild": {
                        "type": "boolean",
                        "description": "强制重建数据库",
                        "default": False
                    }
                }
            }
        ),
        Tool(
            name="vector_stats",
            description="获取向量数据库统计信息",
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
        if isinstance(result, dict):
            return json.dumps(result, ensure_ascii=False, indent=2)
        return str(result)

    if name == "vector_search":
        results = system.search(
            query=arguments["query"],
            limit=arguments.get("limit", 5),
            priority_filter=arguments.get("priority"),
            tags_filter=arguments.get("tags")
        )
        return [TextContent(type="text", text=_format_result(results))]

    elif name == "vector_import":
        result = system.import_to_vector_db(
            force_rebuild=arguments.get("force_rebuild", False)
        )
        return [TextContent(type="text", text=_format_result(result))]

    elif name == "vector_stats":
        result = system.get_stats()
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
