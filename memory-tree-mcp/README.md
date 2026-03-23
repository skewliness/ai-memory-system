# 记忆树 MCP Server

轻量级跨会话记忆管理，让你的 AI 助手"记住"重要信息。

## 功能

- **自动加载**：会话启动时根据工作目录自动加载相关记忆
- **智能添加**：添加新记忆，自动去重
- **灵活搜索**：支持关键词、标签、置信度过滤
- **自动维护**：衰减旧记忆，归档低置信度，清理过期记忆

## 安装

```bash
cd ~/.claude/memory-tree-mcp
pip install -r requirements.txt
```

## 配置

在 `~/.claude/mcp.json` 中添加：

```json
{
  "mcpServers": {
    "memory-tree": {
      "command": "python",
      "args": ["C:/Users/Administrator/.claude/memory-tree-mcp/server.py"]
    }
  }
}
```

## 工具列表

| 工具 | 功能 |
|------|------|
| `memory_load` | 加载相关记忆（会话启动时调用） |
| `memory_add` | 添加新记忆 |
| `memory_search` | 搜索记忆 |
| `memory_get` | 获取单条记忆 |
| `memory_update` | 更新记忆 |
| `memory_delete` | 删除记忆 |
| `memory_maintain` | 维护记忆树 |
| `memory_stats` | 获取统计信息 |

## 使用示例

```python
# 会话启动时
memory_load(context="开发 2FA 项目", working_dir="E:/2FA")

# 添加记忆
memory_add(
    title="API 配置",
    content="API Key: sk-xxx",
    tags=["config", "api"],
    permanent=True
)

# 搜索记忆
memory_search(query="API", tags=["config"])
```

## 数据存储

记忆存储在 `~/.memory-tree.json`

## 维护规则

- 每次访问：confidence +0.05
- 每天衰减：confidence -0.02
- confidence < 0.5：归档
- confidence < 0.1：删除
- 永久记忆：不受影响
