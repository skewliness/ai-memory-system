#!/usr/bin/env python3
"""
记忆树 MCP Server 测试脚本
"""
import sys
sys.path.insert(0, __import__('pathlib').Path(__file__).parent.parent)

from server import tree

print("=== 记忆树测试 ===\n")

# 1. 查看统计
print("1. 当前统计：")
stats = tree.get_stats()
for k, v in stats.items():
    print(f"  {k}: {v}")

# 2. 搜索记忆
print("\n2. 搜索高优先级记忆：")
results = tree.search(min_confidence=0.8, limit=5)
for r in results:
    print(f"  - [{r['id']}] {r['title']} (confidence: {r['confidence']})")

# 3. 添加测试记忆
print("\n3. 添加测试记忆：")
result = tree.add(
    title="测试记忆 - MCP 功能",
    content="这是通过 MCP Server 添加的测试记忆",
    confidence=0.9,
    priority="P2",
    tags=["test", "mcp"],
    permanent=False
)
print(f"  结果: {result}")

# 4. 加载相关记忆
print("\n4. 加载相关记忆（模拟 2FA 项目）：")
loaded = tree.load_relevant(working_dir="E:/skewliness/2FA", context="开发项目", limit=3)
print(f"  已加载: {loaded['loaded']} 条")
print(f"  匹配标签: {loaded['matched_tags']}")
for m in loaded['memories']:
    print(f"  - {m['title']}")

print("\n=== 测试完成 ===")
