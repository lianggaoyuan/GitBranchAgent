PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS workspaces (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    description TEXT,
    model_config_id INTEGER,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_workspaces_default_name
ON workspaces(name)
WHERE name = 'Default Workspace';

CREATE TABLE IF NOT EXISTS workspace_model_configs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    workspace_id INTEGER NOT NULL UNIQUE,
    provider TEXT NOT NULL,
    model TEXT NOT NULL,
    base_url TEXT DEFAULT '',
    api_key TEXT DEFAULT '',
    temperature TEXT DEFAULT '',
    max_tokens TEXT DEFAULT '',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_workspace_model_configs_workspace_id
ON workspace_model_configs(workspace_id);

CREATE TABLE IF NOT EXISTS branches (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    workspace_id INTEGER,
    title TEXT NOT NULL,
    description TEXT,
    parent_id INTEGER,
    status TEXT DEFAULT 'open',
    is_main INTEGER DEFAULT 0,
    is_active INTEGER DEFAULT 0,
    fork_node_id INTEGER,
    head_node_id INTEGER,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (workspace_id) REFERENCES workspaces(id),
    FOREIGN KEY (parent_id) REFERENCES branches(id)
);

CREATE INDEX IF NOT EXISTS idx_branches_parent_id
ON branches(parent_id);

CREATE INDEX IF NOT EXISTS idx_branches_status
ON branches(status);

CREATE UNIQUE INDEX IF NOT EXISTS idx_branches_single_active
ON branches(is_active)
WHERE is_active = 1;

CREATE TABLE IF NOT EXISTS notes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    workspace_id INTEGER,
    branch_id INTEGER NOT NULL,
    content TEXT NOT NULL,
    source TEXT DEFAULT 'manual',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (branch_id) REFERENCES branches(id)
);

CREATE INDEX IF NOT EXISTS idx_notes_branch_id
ON notes(branch_id);

CREATE TABLE IF NOT EXISTS summaries (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    workspace_id INTEGER,
    source_branch_id INTEGER,
    target_branch_id INTEGER NOT NULL,
    content TEXT NOT NULL,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (source_branch_id) REFERENCES branches(id) ON DELETE SET NULL,
    FOREIGN KEY (target_branch_id) REFERENCES branches(id)
);

CREATE INDEX IF NOT EXISTS idx_summaries_source_branch_id
ON summaries(source_branch_id);

CREATE INDEX IF NOT EXISTS idx_summaries_target_branch_id
ON summaries(target_branch_id);

CREATE TABLE IF NOT EXISTS merges (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    workspace_id INTEGER,
    source_branch_id INTEGER,
    target_branch_id INTEGER NOT NULL,
    source_head_node_id INTEGER,
    target_base_node_id INTEGER,
    merge_node_id INTEGER,
    summary_message_id INTEGER,
    merge_type TEXT NOT NULL,
    summary TEXT NOT NULL,
    summary_content TEXT,
    status TEXT DEFAULT 'merged',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_merges_source_branch_id
ON merges(source_branch_id);

CREATE INDEX IF NOT EXISTS idx_merges_target_branch_id
ON merges(target_branch_id);

CREATE TABLE IF NOT EXISTS message_nodes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    workspace_id INTEGER,
    parent_id INTEGER,
    branch_id INTEGER NOT NULL,
    role TEXT NOT NULL,
    content TEXT NOT NULL,
    node_type TEXT DEFAULT 'message',
    message_type TEXT DEFAULT 'normal',
    is_starred INTEGER DEFAULT 0,
    metadata TEXT,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_message_nodes_parent_id
ON message_nodes(parent_id);

CREATE INDEX IF NOT EXISTS idx_message_nodes_branch_id
ON message_nodes(branch_id);

CREATE TABLE IF NOT EXISTS branch_references (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    workspace_id INTEGER NOT NULL,
    source_branch_id INTEGER NOT NULL,
    source_message_id INTEGER NOT NULL,
    target_branch_id INTEGER NOT NULL,
    target_message_id INTEGER NOT NULL,
    quoted_content TEXT NOT NULL,
    user_note TEXT,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_branch_references_workspace_id
ON branch_references(workspace_id);

CREATE INDEX IF NOT EXISTS idx_branch_references_source_branch_id
ON branch_references(source_branch_id);

CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

INSERT OR IGNORE INTO settings (key, value)
VALUES
    ('schema_version', '9'),
    ('store_full_chat_logs', 'false'),
    ('model_provider', ''),
    ('model_name', ''),
    ('model_base_url', ''),
    ('api_key', ''),
    ('temperature', ''),
    ('max_tokens', '');

UPDATE settings
SET value = '9', updated_at = CURRENT_TIMESTAMP
WHERE key = 'schema_version';
