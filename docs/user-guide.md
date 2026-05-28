# User Guide

## 如何理解主线和分支

主线是当前最重要的任务路径。

分支是临时支线，用来探索一个问题，但不把探索过程直接混进主线。

适合开分支的情况：

- 比较两个实现方案
- 单独排查一个 bug
- 研究一个技术选型
- 讨论需求变更
- 记录一个暂时不确定的风险

不要把普通聊天、完整推理过程或整段对话都保存进去。这个 MCP 只保存分支、笔记、摘要合并记录和导出文件。

## Claude Code 使用建议

建议把 `get_workflow_prompt` 返回的内容加入 Claude Code 的项目规则中。

常见自然语言操作：

```text
开一个分支，研究 JWT 鉴权方案。
切换到 JWT 鉴权分支。
保存一条笔记：JWT 更适合无状态 API。
查看当前分支笔记。
把这个分支的结论合并到主线。
导出主线决策记录。
```

推荐工作方式：

- 遇到支线问题时，让 Claude Code 调用 `create_branch`
- 得到重要结论时，让它主动调用 `save_note`
- 合并前，让它先调用 `get_branch_notes` 读取材料
- 由 Claude Code 自己总结后，再调用 `merge_summary_to_main`
- 不要要求 MCP Server 自动总结，它只负责存储

## Cursor 使用建议

在 Cursor Rules 或项目说明中加入 `get_workflow_prompt` 返回的规则。

适合 Cursor 的场景：

- 长时间重构时隔离支线方案
- 调试时保存阶段性结论
- 把技术决策沉淀成主线摘要
- 在交接前导出 Markdown

Cursor 中可以这样说：

```text
如果接下来讨论偏离当前主任务，请帮我开分支并保存关键结论。
```

## 推荐项目规则提示词

可以直接通过 MCP 工具获取：

```text
get_workflow_prompt
```

这段提示词会告诉宿主模型：

- 什么时候调用 `create_branch`
- 什么时候调用 `save_note`
- 合并分支前先读取 notes
- summary 由宿主模型生成
- MCP Server 只负责状态管理和存储
- 不保存完整聊天记录

## 创建分支

当支线问题出现时，创建分支：

```text
开一个分支，研究 SQLite schema 迁移。
```

对应工具：

```text
create_branch
```

建议字段：

- `title`：简短标题
- `description`：这个分支要解决什么问题
- `parent_id`：可选，默认挂到当前活跃分支

## 切换分支

当你要进入某条支线或回到主线时：

```text
切换到分支 2。
回到主线。
```

对应工具：

```text
switch_branch
```

可以先用 `list_branches` 或 `get_context_overview` 找到分支 ID。

## 保存分支结论

保存笔记时只保存有长期价值的信息：

```text
保存笔记：JWT 方案适合无状态 API，但需要处理 token 过期和刷新。
```

对应工具：

```text
save_note
```

适合保存：

- 技术选择
- 方案取舍
- 风险
- 待办
- 需求变化
- 调试结论

不适合保存：

- 普通闲聊
- 完整聊天记录
- 大段推理过程

## 查看分支

查看所有分支：

```text
列出所有分支。
```

对应工具：

```text
list_branches
```

查看当前上下文总览：

```text
看一下当前项目上下文。
```

对应工具：

```text
get_context_overview
```

查看分支笔记：

```text
查看 JWT 鉴权分支的笔记。
```

对应工具：

```text
get_branch_notes
```

## 合并分支摘要到主线

合并摘要不是让 MCP 自动总结。

正确流程：

1. 调用 `get_branch_notes` 读取分支笔记
2. 宿主模型根据笔记生成 summary
3. 调用 `merge_summary_to_main`

自然语言示例：

```text
把 JWT 鉴权分支的结论合并到主线。
```

MCP 保存的是合并记录，不保存完整聊天记录。

## 导出 Markdown

导出某个分支：

```text
导出 JWT 鉴权分支 Markdown。
```

对应工具：

```text
export_branch_markdown
```

导出主线决策记录：

```text
导出主线决策记录。
```

对应工具：

```text
export_main_markdown
```

默认导出到：

```text
./exports/
```

## 分支工作流建议

如果不知道下一步怎么用，可以调用：

```text
suggest_branch_workflow
```

当前在主线时，它会建议创建分支探索支线问题。

当前在分支时，它会建议保存结论、读取笔记、合并摘要或切回主线。

