# AI 记忆系统

一套完整的跨会话 AI 记忆管理解决方案，包含两个互补的记忆系统。

## 系统组成

### 1. 记忆树 - 轻量级 JSON 文件存储

基于 JSON 文件的轻量级记忆管理，支持自动衰减、归档和清理。

**特点**：
- ✅ 无外部依赖
- ✅ 关键词/标签搜索
- ✅ 自动维护（衰减、归档、清理）
- ✅ 永久记忆支持
- ✅ 访问统计和置信度管理

**适用场景**：
- 快速存储和检索
- 关键词精确匹配
- 低资源消耗环境

### 2. 向量记忆 - 语义搜索数据库

基于 LanceDB + SentenceTransformer 的向量数据库，支持语义相似度搜索。

**特点**：
- ✅ 语义理解搜索（不依赖精确关键词）
- ✅ 384维向量嵌入 (all-MiniLM-L6-v2)
- ✅ 相似度排序
- ✅ 向量增删改查

**适用场景**：
- 模糊语义搜索
- 跨会话知识关联
- 智能记忆检索

## 安装

### 记忆树

```bash
pip install mcp
```

### 向量记忆

```bash
pip install mcp lancedb sentence-transformers pyarrow
```

## 使用方法

### 记忆树工具

| 工具 | 功能 |
|------|------|
| `memory_load` | 加载相关记忆 |
| `memory_add` | 添加新记忆 |
| `memory_search` | 搜索记忆（关键词/标签） |
| `memory_get` | 获取单条记忆 |
| `memory_update` | 更新记忆 |
| `memory_delete` | 删除记忆 |
| `memory_maintain` | 维护记忆树 |
| `memory_stats` | 获取统计信息 |

### 向量记忆工具

| 工具 | 功能 |
|------|------|
| `vector_search` | 语义搜索记忆 |
| `vector_add` | 添加向量记忆 |
| `vector_delete` | 删除向量记忆 |
| `vector_import` | 导入/重建向量数据库 |
| `vector_stats` | 获取统计信息 |

## 配置示例

### Claude Code 配置 (settings.json)

```json
{
  "mcpServers": {
    "memory-tree": {
      "command": "python",
      "args": ["path/to/memory-tree-mcp/server.py"]
    },
    "vector-memory": {
      "command": "python",
      "args": ["path/to/vector-memory-mcp/server.py"]
    }
  }
}
```

## 数据存储

- **记忆树**: `~/.memory-tree.json`
- **向量数据库**: `~/.agent-memory/vector_db/`

## 维护机制

### 记忆树自动维护

- **衰减率**: 0.02
- **归档阈值**: confidence < 0.5
- **删除阈值**: confidence < 0.1
- **永久记忆豁免**: 自动衰减排除

## 项目结构

```
.
├── memory-tree-mcp/       # 记忆树系统
│   ├── server.py          # MCP 服务器
│   ├── requirements.txt   # Python 依赖
│   ├── test.py           # 测试文件
│   └── README.md         # 详细文档
│
└── vector-memory-mcp/     # 向量记忆系统
    ├── server.py          # MCP 服务器
    ├── requirements.txt   # Python 依赖
    └── README.md         # 详细文档
```

## 开源协议

MIT License
