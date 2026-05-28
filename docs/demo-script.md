# Demo Script

这是一个 3 到 5 分钟的演示脚本，用于展示 Branch Context Manager MCP Free Mode。

## 演示目标

展示当前版本解决的是结构化分支记忆管理，而不是模型上下文物理隔离。

演示场景：

```text
主线：开发 FastAPI 登录系统
分支 1：JWT 算法选择
分支 2：Refresh Token 设计
分支 3：密码哈希方案
最终主线结论：认证系统采用 RS256 + refresh token 数据库存储 + bcrypt。
```

## 1. 介绍项目定位

可以这样说：

```text
这个 MCP Server 不调用任何模型 API，也不需要额外 API Key。
Claude Code / Cursor 负责理解和总结，MCP 只负责本地保存、查询、合并和导出。
当前 Free Mode 解决的是结构化分支记忆隔离，不是模型上下文物理隔离。
```

## 2. 生成演示数据

调用：

```text
create_demo_data
```

预期展示：

```text
主线：开发 FastAPI 登录系统
分支：JWT 算法选择，Refresh Token 设计，密码哈希方案
主线结论：认证系统采用 RS256 + refresh token 数据库存储 + bcrypt。
```

## 3. 查看上下文总览

调用：

```text
get_context_overview
```

展示重点：

- 当前活跃分支
- open / merged 分支
- 每个分支笔记数量
- 最近 notes
- 最近合并 summaries

## 4. 展示创建分支和保存结论

可以口头说明，也可以现场调用：

```text
create_branch(title="登录限流策略", description="研究登录接口的限流和防爆破策略")
switch_branch(branch_id=新分支ID)
save_note(content="登录接口需要按 IP 和用户维度做限流，失败次数过多时增加冷却时间。")
```

展示重点：

- 支线问题进入分支
- 重要结论用 note 保存
- 不保存完整聊天记录

## 5. 展示合并摘要到主线

流程：

```text
get_branch_notes(branch_id=新分支ID)
merge_summary_to_main(source_branch_id=新分支ID, summary="登录接口需要按 IP 和用户维度限流，并对连续失败登录增加冷却时间。")
```

展示重点：

- summary 由宿主模型生成
- MCP 只保存合并记录
- 主线只接收显式合并的摘要

## 6. 查看主线决策

调用：

```text
list_main_summaries
```

展示最终结论：

```text
认证系统采用 RS256 + refresh token 数据库存储 + bcrypt。
```

## 7. 导出 Markdown

调用：

```text
export_demo_markdown
```

或者：

```text
export_main_markdown
export_branch_markdown(branch_id=2)
```

展示生成的 Markdown 文件：

- 主线决策记录
- JWT 算法选择分支
- Refresh Token 设计分支
- 密码哈希方案分支

## 8. 收尾说明

可以这样总结：

```text
Free Mode 不试图替代 Claude Code 或 Cursor，也不做模型上下文物理隔离。
它提供的是一个本地、轻量、无额外 API Key 的结构化记忆层。
支线可以探索，结论可以保存，主线只接收显式合并过的摘要。
```

