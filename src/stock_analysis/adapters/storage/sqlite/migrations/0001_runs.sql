-- Nhật ký chạy và bản chụp cấu hình (data-model.md, mục “Vận hành” và “Phân tích và dự báo”).

CREATE TABLE config_versions (
    config_version     TEXT PRIMARY KEY,
    model_spec_version TEXT NOT NULL,
    snapshot           TEXT NOT NULL CHECK (json_valid(snapshot)),
    first_seen_at      TEXT NOT NULL
);

CREATE TABLE pipeline_runs (
    run_id         TEXT NOT NULL,
    step           TEXT NOT NULL,
    symbol         TEXT NOT NULL DEFAULT '*',   -- '*' cho bước không theo mã
    target_session TEXT,
    "trigger"      TEXT NOT NULL CHECK ("trigger" IN ('manual', 'auto')),
    status         TEXT NOT NULL CHECK (status IN ('ok', 'skipped', 'waiting', 'failed')),
    started_at     TEXT NOT NULL,
    finished_at    TEXT,
    message        TEXT,
    actions_hash   TEXT CHECK (actions_hash IS NULL OR step IN ('quality', 'adjust')),
    PRIMARY KEY (run_id, step, symbol)
);

CREATE INDEX pipeline_runs_by_step ON pipeline_runs (step, symbol, started_at);
