# GitBranchMCP Git Mode

Git Mode turns GitBranchMCP from a branch note manager into a Git-like conversation graph. It uses a local SQLite message DAG plus optional model API calls to isolate branch context at request time.

## Product Modes

LiteBranchMCP is the free local mode. It does not call model APIs. It manages branches, notes, summaries, and Markdown exports, but it cannot make the host model forget what already appeared in the same Claude Code, Claude Desktop, or Cursor chat window.

GitBranchMCP is API Mode. It stores conversation messages in a DAG and calls a configured model client through `branch_chat`. Each call sends only the selected branch's `build_context`, so forked branch messages do not enter main unless you explicitly summary-merge them.

Standalone App is the future Web/App shape. It can build on the same database and services to visualize the graph, inspect diffs, run merges, and manage exports.

## Message DAG

Every model-visible conversation item is stored as a `message_nodes` row:

- `id`: node id
- `parent_id`: previous node in the branch path
- `branch_id`: branch that appended this node
- `role`: `user`, `assistant`, `system`, or `summary`
- `content`: message text
- `node_type`: `message`, `merge_summary`, or operational types such as `error`

The graph is a DAG because forked branches can share ancestors. Forking does not copy nodes. It only creates a new branch pointer.

## Branch HEAD

Each row in `branches` has a `head_node_id`. This is the branch's current tip, similar to Git HEAD.

When `branch_chat` appends a user message and an assistant reply, only the target branch's `head_node_id` moves. Switching active branches does not rewrite any other branch.

## fork_node_id

When you create a branch from the current HEAD:

- `parent_id` stores the parent branch id
- `fork_node_id` stores the parent branch's current `head_node_id`
- `head_node_id` starts at the same node

The new branch sees all ancestors up to the fork point. New messages after the fork belong to that branch path only.

## build_context

`build_context(branch_id)` starts from `branches.head_node_id`, walks backward through `message_nodes.parent_id` to the root, then reverses the list.

That means:

- main context is root -> main HEAD
- branch context is root -> fork point -> branch HEAD
- another branch's post-fork messages are not reachable from this branch's HEAD

This is the core reason Git Mode avoids branch pollution.

## branch_chat

`branch_chat(message, branch_id=None)` performs:

1. Resolve the target branch, defaulting to the active branch.
2. Append the user message node to that branch.
3. Build context using only that branch's HEAD path.
4. Create a model client from current settings.
5. Call `client.chat(messages=context, model=model_name)`.
6. Append the assistant reply to the same branch.
7. Return the assistant reply and branch info.

If the model call fails, the user message remains in the branch. GitBranchMCP records a non-chat error node so the failure is auditable without sending it as normal context.

## Branch Diff

`get_branch_diff(branch_id)` walks from branch HEAD back to root, finds `fork_node_id`, and returns only nodes after the fork point.

The fork node itself is not included.

## Summary Merge

GitBranchMCP v1.0 defaults to summary merge, not full merge.

`summarize_branch_diff(source_branch_id)`:

1. Reads the source branch diff after `fork_node_id`.
2. Formats the diff as model input.
3. Calls the configured model client.
4. Returns a structured summary.
5. Does not modify any branch.

`merge_branch_summary(source_branch_id, target_branch_id=None, summary=None)`:

1. Defaults target to main.
2. Uses the provided summary, or generates one from the source diff.
3. Appends one `node_type="merge_summary"` node after the target branch HEAD.
4. Updates the target branch HEAD to that summary node.
5. Writes a row to `merges`.
6. Writes the same summary to the legacy `summaries` table for Lite compatibility.
7. Marks the source branch as `merged`.

It does not copy the source branch's full messages into the target branch.

## Why Main Is Not Polluted

Suppose main has:

```text
A -> B -> C
```

You fork `jwt` at C:

```text
main: A -> B -> C
jwt:  A -> B -> C -> D -> E
```

Before merge, main HEAD is still C, so main `build_context` cannot reach D or E.

After summary merge, GitBranchMCP appends only M to main:

```text
main: A -> B -> C -> M
jwt:  A -> B -> C -> D -> E
```

M is a summary node. Main receives the decision-level summary, not the full branch transcript.

## Recommended Workflow

```text
create_branch_from_head
branch_chat
get_branch_diff
summarize_branch_diff
merge_branch_summary
get_merge_history
export_main_markdown
```

For real model calls, configure a supported provider and API key first:

```text
set_model_provider(provider="openai-compatible", model="qwen-plus")
set_model_api_key(provider="openai-compatible", api_key="your-api-key")
```

OpenAI-compatible providers also need `GITBRANCHMCP_MODEL_BASE_URL` in `.env`.
API Mode may incur model provider charges.
