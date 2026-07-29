CREATE TABLE IF NOT EXISTS audit_tasks (
    audit_id TEXT PRIMARY KEY,
    source_name TEXT NOT NULL,
    source_type TEXT NOT NULL,
    detector_mode TEXT NOT NULL,
    is_demo INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL,
    total_rows INTEGER NOT NULL DEFAULT 0,
    processed_rows INTEGER NOT NULL DEFAULT 0,
    error_rows INTEGER NOT NULL DEFAULT 0,
    review_count INTEGER NOT NULL DEFAULT 0,
    model_name TEXT NOT NULL DEFAULT '',
    prompt_version TEXT NOT NULL DEFAULT '',
    metrics_json TEXT NOT NULL DEFAULT '{}',
    error_summary TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    started_at TEXT,
    completed_at TEXT
);

CREATE INDEX IF NOT EXISTS idx_audit_tasks_created_at
    ON audit_tasks(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_audit_tasks_status
    ON audit_tasks(status);

CREATE TABLE IF NOT EXISTS audit_rows (
    record_id TEXT PRIMARY KEY,
    audit_id TEXT NOT NULL REFERENCES audit_tasks(audit_id) ON DELETE CASCADE,
    source_row_id TEXT NOT NULL,
    position INTEGER NOT NULL,
    text TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending',
    binary_label TEXT NOT NULL DEFAULT '',
    binary_confidence REAL,
    confidence_source TEXT NOT NULL DEFAULT 'none',
    category TEXT NOT NULL DEFAULT '',
    reason TEXT NOT NULL DEFAULT '',
    evidence TEXT NOT NULL DEFAULT '',
    used_llm INTEGER NOT NULL DEFAULT 0,
    parsed_ok INTEGER,
    review_required INTEGER NOT NULL DEFAULT 0,
    review_status TEXT NOT NULL DEFAULT 'not_required',
    model_name TEXT NOT NULL DEFAULT '',
    prompt_version TEXT NOT NULL DEFAULT '',
    input_tokens INTEGER NOT NULL DEFAULT 0,
    output_tokens INTEGER NOT NULL DEFAULT 0,
    retry_count INTEGER NOT NULL DEFAULT 0,
    raw_response TEXT NOT NULL DEFAULT '',
    final_binary_label TEXT NOT NULL DEFAULT '',
    final_category TEXT NOT NULL DEFAULT '',
    final_reason TEXT NOT NULL DEFAULT '',
    elapsed_sec REAL NOT NULL DEFAULT 0,
    error TEXT NOT NULL DEFAULT ''
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_audit_rows_position
    ON audit_rows(audit_id, position);
CREATE INDEX IF NOT EXISTS idx_audit_rows_review
    ON audit_rows(review_required, review_status);

CREATE TABLE IF NOT EXISTS review_events (
    event_id TEXT PRIMARY KEY,
    row_id TEXT NOT NULL REFERENCES audit_rows(record_id) ON DELETE CASCADE,
    audit_id TEXT NOT NULL REFERENCES audit_tasks(audit_id) ON DELETE CASCADE,
    action TEXT NOT NULL,
    operator TEXT NOT NULL,
    note TEXT NOT NULL,
    before_json TEXT NOT NULL,
    after_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_review_events_row_created
    ON review_events(row_id, created_at);
