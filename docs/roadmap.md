# Roadmap

## V3.5 Free Mode 收尾版

当前版本。

目标：

- 明确 Free Mode 定位
- 明确不保证模型上下文物理隔离
- 提供稳定 demo 数据
- 提供演示脚本
- 完善 README 和用户文档

## V4 Core Engine 重构

目标是整理核心业务层，让后续模式更容易扩展。

可能包括：

- 更清晰的 repository 层
- 更完整的数据模型
- 更稳定的迁移机制
- 更细的错误类型
- 更强的测试夹具

## V5 Git-like Conversation Core

目标是探索类似 Git 的对话结构核心。

可能包括：

- message node
- branch pointer
- commit-like summary
- merge record
- branch diff
- branch history

这不是当前 Free Mode 的能力。

## V6 Isolated API Mode

目标是探索真正隔离的模型调用模式。

可能包括：

- 用户提供模型 API Key
- 每个分支使用独立上下文
- 分支摘要由隔离会话生成
- 主线只接收显式 merge summary

这会改变成本和隐私边界，必须保持可选。

## V7 CLI 外壳

目标是提供 MCP 之外的命令行体验。

可能包括：

- branchmcp branch list
- branchmcp note add
- branchmcp summary merge
- branchmcp export main

## V8 Web / Desktop 外壳

目标是提供可视化管理界面。

可能包括：

- 分支树
- 笔记列表
- 主线决策时间线
- Markdown 导出管理
- SQLite 数据库查看

Web / Desktop 外壳不应取代 MCP Server，而应作为可选管理界面。

