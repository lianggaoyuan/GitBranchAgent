PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS branches (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    description TEXT,
    parent_id INTEGER,
    status TEXT DEFAULT 'open',
    is_main INTEGER DEFAULT 0,
    is_active INTEGER DEFAULT 0,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (parent_id) REFERENCES branches(id)
);

CREATE INDEX IF NOT EXISTS idx_branches_parent_id
ON branches(parent_id);

CREATE INDEX IF NOT EXISTS idx_branches_status
ON branches(status);

CREATE UNIQUE INDEX IF NOT EXISTS idx_branches_single_active
ON branches(is_active)
WHERE is_active = 1;

CREATE UNIQUE INDEX IF NOT EXISTS idx_branches_single_main
ON branches(is_main)
WHERE is_main = 1;

CREATE TABLE IF NOT EXISTS notes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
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

CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

INSERT OR IGNORE INTO settings (key, value)
VALUES
    ('schema_version', '2'),
    ('store_full_chat_logs', 'false');

UPDATE settings
SET value = '2', updated_at = CURRENT_TIMESTAMP
WHERE key = 'schema_version';
