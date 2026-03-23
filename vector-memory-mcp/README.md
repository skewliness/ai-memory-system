# 向量记忆 MCP Server

基于语义搜索的记忆管理，使用 LanceDB + SentenceTransformer 实现智能相似度匹配。

## 功能

- **语义搜索**：理解查询意图，不仅仅是关键词匹配
- **自动编码**：使用 all-MiniLM-L6-v2 模型（384维向量）
- **智能匹配**：同时支持标题、标签、关键词、语义相似度
- **增量更新**：只在需要时重建向量数据库

## 安装依赖

```bash
cd ~/.claude/vector-memory-mcp
pip install -r requirements.txt
```

## 配置

在 `E:/skewliness/2FA/.mcp.json` 中添加：

```json
{
  "mcpServers": {
    "vector-memory": {
      "command": "python",
      "args": ["C:/Users/Administrator/.claude/vector-memory-mcp/server.py"]
    }
  }
}
```

## 工具列表

| 工具 | 功能 |
|------|------|
| `vector_search` | 语义搜索记忆 |
| `vector_import` | 导入/重建向量数据库 |
| `vector_stats` | 获取统计信息 |

## 使用示例

```python
# 语义搜索
vector_search(query="临时任务 OKX", limit=5)

# 导入向量数据库
vector_import(force_rebuild=True)

# 查看统计
vector_stats()
```

## 数据存储

- 记忆树：`~/.memory-tree.json`
- 向量数据库：`~/.agent-memory/vector_db/memory_vectors/`
