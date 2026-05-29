# BranchFlow User Guide

BranchFlow 是本地 AI 对话分支工作台。你可以把 main 当作主线，把不确定的问题放到分支中探索，再把确认后的引用或摘要合并回 main。

## 创建工作区

打开 Web UI：

```text
http://127.0.0.1:5173
```

左侧是工作区和分支列表。点击工作区区域右上角的加号创建工作区。创建后 BranchFlow 会自动切换到新工作区，并为它创建 main 分支。

## 配置 API Key

点击左下角“设置”，填写：

- Provider
- Model
- Base URL，可选
- API Key
- Temperature
- Max Tokens

保存后 API Key 只会脱敏显示。可以点击“测试连接”确认配置是否可用。

工作区默认继承全局模型配置。选择某个工作区后，可以在设置页下半部分保存该工作区的覆盖配置，让不同项目使用不同模型、Base URL 或 API Key。

费用提醒：BranchFlow 调用的是你配置的模型服务商 API，费用由服务商收取。

## 主线聊天

选择 main 分支，在中间输入框发送消息。main 用来记录当前任务的稳定路径和最终决策。

适合 main 的内容：

- 任务目标
- 已确认方案
- 最终决策
- 从分支引用或合并回来的结论

## 创建分支

当某条消息引出了支线问题，把鼠标移到消息上，点击“从这里创建分支”。

填写：

- 分支名称
- 可选描述

创建后会自动切换到新分支。新分支的上下文包含 fork 前的主线消息，以及分支自己的后续消息。

## 分支聊天

在分支中继续发送消息。BranchFlow 只会更新当前分支 HEAD，不会把分支 fork 后的普通消息写进 main。

典型流程：

```text
main: A -> B
从 B 创建 JWT 分支
JWT 分支: D
回到 main: C
```

此时 main 显示 A/B/C，JWT 分支显示 A/B/D，不显示 C。

## 标记重要

把鼠标移到消息上，点击图钉按钮。重要消息会显示在右侧 Inspector 的“重要消息”区域。

适合标记：

- 分支结论
- 风险
- 关键事实
- 待办
- 需要合并回主线的候选内容

## 引用回主线

把鼠标移到分支消息上，点击引用按钮。弹窗中可以编辑引用内容和备注。

确认后，main 会新增一条 `branch_reference` 消息，样式会明确显示：

```text
来自分支「xxx」的引用
source branch #x · message #y
```

引用不会伪装成普通 user/assistant 消息。

## 摘要合并

在分支结束时，右侧 Inspector 使用“摘要合并”：

1. 点击“生成摘要草稿”。
2. 编辑摘要内容。
3. 点击“确认合并到主线”。

确认后 main 会新增一条 `merge_summary` 消息，source branch 会标记为 `merged`。

合并只写入摘要，不复制分支完整消息。

## 搜索历史

左侧搜索框可以搜索：

- messages.content
- branches.title
- notes.content
- merges.summary_content

结果会标记类型：message、branch、note、merge。点击结果会跳转到对应分支。

## Demo 数据

已移除演示数据生成功能。若需要示例数据，请手动创建工作区并根据使用场景添加分支与消息。
