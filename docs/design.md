# Design

## System Architecture

Branch Context Manager MCP is a local-first MCP Server.

The first version has four responsibilities:

1. expose branch-management tools through MCP
2. persist branch state in SQLite
3. provide structured summaries and merge records
4. export selected context to Markdown

It deliberately avoids becoming a chat proxy. The MCP client remains responsible for the conversation with the user and the model. This server only stores the structured memory that the client or model explicitly asks it to save.

```text
MCP Client
  Claude Code / Claude Desktop / Cursor
        |
        | MCP tool calls
        v
Branch Context Manager MCP Server
        |
        | Repository/service layer
        v
SQLite database
        |
        v
Markdown export files
```

## Module Division

Suggested Python package layout:

```text
branch_context_manager/
  __init__.py
  server.py
  config.py
  db.py
  models.py
  repository.py
  tools/
    __init__.py
    branches.py
    notes.py
    summaries.py
    export.py
```

### `server.py`

Creates and runs the MCP Server. Registers tools and wires dependencies.

### `config.py`

Loads local configuration such as database path and export directory.

### `db.py`

Owns SQLite connection handling, schema initialization, migrations, and transaction helpers.

### `models.py`

Defines typed data structures for branches, notes, summaries, settings, and tool responses.

### `repository.py`

Contains persistence logic. MCP tools should call repository methods rather than embedding SQL directly.

### `tools/branches.py`

Branch lifecycle tools:

- create
- list
- get
- update
- close

### `tools/notes.py`

Branch note tools:

- add note
- list notes
- update note
- delete note if needed later

### `tools/summaries.py`

Summary and merge tools:

- add summary
- list summaries
- mark summary as merged
- get mainline merged summaries

### `tools/export.py`

Markdown export tools.

## Database Design

The database is intentionally small and inspectable.

### `branches`

Stores branch identity and lifecycle.

Important fields:

- `id`: stable branch ID
- `parent_id`: optional parent branch
- `title`: human-readable branch title
- `purpose`: why the branch exists
- `status`: active, resolved, abandoned, merged, archived
- `is_mainline`: marks the mainline branch
- `created_at`, `updated_at`, `closed_at`

### `notes`

Stores short branch-specific notes. Notes are not full chat logs.

Important fields:

- `id`
- `branch_id`
- `kind`: observation, question, decision, risk, todo, reference
- `content`
- `source`: user, assistant, system, import
- `created_at`, `updated_at`

### `summaries`

Stores branch summaries and merge records.

Important fields:

- `id`
- `branch_id`
- `summary_type`: branch, conclusion, decision, merge
- `content`
- `merged_to_branch_id`
- `merged_at`
- `created_at`, `updated_at`

When a branch conclusion is merged into the mainline, the original branch summary remains intact and the merge is recorded through `merged_to_branch_id` and `merged_at`.

### `settings`

Stores simple local key-value settings.

Important fields:

- `key`
- `value`
- `value_type`
- `updated_at`

## MCP Tool Design

Tool responses should be compact, structured, and easy for an AI client to reuse.

Recommended response shape:

```json
{
  "ok": true,
  "data": {},
  "message": "Human-readable result"
}
```

Errors should also be structured:

```json
{
  "ok": false,
  "error": {
    "code": "branch_not_found",
    "message": "Branch not found"
  }
}
```

### Branch Tools

- `branch_create(title, purpose, parent_id=None)`
- `branch_list(status=None, parent_id=None, include_archived=False)`
- `branch_get(branch_id, include_notes=True, include_summaries=True)`
- `branch_update(branch_id, title=None, purpose=None, status=None)`
- `branch_close(branch_id, status="resolved")`

### Note Tools

- `note_add(branch_id, content, kind="observation", source="user")`
- `note_list(branch_id, kind=None, limit=50)`

### Summary Tools

- `summary_add(branch_id, content, summary_type="branch")`
- `summary_list(branch_id, summary_type=None)`
- `summary_merge_to_mainline(summary_id, mainline_branch_id=None, merge_note=None)`
- `mainline_get(include_merged=True)`

### Export Tools

- `export_markdown(branch_id=None, include_notes=True, include_summaries=True)`

## Free Mode vs Future Agent Mode

### Free Mode

Free Mode is the first version and the core product promise.

It:

- requires no additional model API key
- makes no model API calls
- adds no model usage cost
- stores only explicit branch state
- depends on the MCP client for all conversation
- gives the user and client structured tools for memory management

In Free Mode, the AI client may decide what to save, but this server does not perform model reasoning.

### Future Agent Mode

Agent Mode may be added later as an optional feature.

It could:

- call a model API using a user-provided key
- suggest branch summaries
- detect conflicts between branch conclusions
- propose merge text
- classify notes automatically

Agent Mode must not replace Free Mode. Users should always be able to run the project locally without extra API keys or model costs.

## Risks

### Context Misclassification

The MCP client or user may save tentative exploration as a decision. Tool descriptions and user guidance should make note kinds and summary types clear.

### Over-Collection

Saving too many notes can recreate the same noise problem the project is meant to solve. The recommended behavior is to save concise notes and summaries, not full chat logs.

### Merge Ambiguity

A branch summary may be merged into the mainline even when the underlying branch has unresolved risks. Merge records should preserve branch status and timestamps.

### Client Differences

Claude Code, Claude Desktop, Cursor, and other clients may present MCP tools differently. Tool names and responses should stay simple and predictable.

### Schema Migration

Even a small local SQLite app needs migration discipline. The first implementation should include a schema version setting and forward-only migrations.

### Privacy

Local storage reduces exposure, but users may still save sensitive content in notes. Documentation should state where the database lives and how to delete or export it.

