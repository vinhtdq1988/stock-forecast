-- Nguồn dữ liệu thứ hai (US4): cổng chất lượng, nguồn dự phòng, đối chiếu giữa các nguồn.
--
-- SQLite không sửa được ràng buộc CHECK, nên ba bảng có thêm giá trị mới được dựng lại: tạo bảng
-- mới, chép nguyên mọi dòng, xóa bảng cũ, đổi tên, tạo lại index. Không bảng nào tham chiếu tới
-- ba bảng này. Cả file chạy trong một transaction (xem `migrator.py`), lỗi thì hoàn tác hết.

-- 1. pipeline_runs: thêm trạng thái 'blocked' (mã bị cổng chất lượng chặn).
CREATE TABLE pipeline_runs_new (
    run_id         TEXT NOT NULL,
    step           TEXT NOT NULL,
    symbol         TEXT NOT NULL DEFAULT '*',   -- '*' cho bước không theo mã
    target_session TEXT,
    "trigger"      TEXT NOT NULL CHECK ("trigger" IN ('manual', 'auto')),
    status         TEXT NOT NULL CHECK (
        status IN ('ok', 'skipped', 'waiting', 'failed', 'blocked')
    ),
    started_at     TEXT NOT NULL,
    finished_at    TEXT,
    message        TEXT,
    actions_hash   TEXT CHECK (actions_hash IS NULL OR step IN ('quality', 'adjust')),
    PRIMARY KEY (run_id, step, symbol)
);

INSERT INTO pipeline_runs_new (
    run_id, step, symbol, target_session, "trigger", status, started_at, finished_at, message,
    actions_hash
)
SELECT run_id, step, symbol, target_session, "trigger", status, started_at, finished_at, message,
       actions_hash
FROM pipeline_runs;

DROP TABLE pipeline_runs;
ALTER TABLE pipeline_runs_new RENAME TO pipeline_runs;
CREATE INDEX pipeline_runs_by_step ON pipeline_runs (step, symbol, started_at);

-- 2. alerts: thêm ba loại cảnh báo mới.
CREATE TABLE alerts_new (
    alert_id      INTEGER PRIMARY KEY AUTOINCREMENT,
    kind          TEXT NOT NULL CHECK (
        kind IN (
            'pipeline_failed', 'pipeline_missed', 'data_stale', 'disk_high', 'backup_failed',
            'quality_blocked', 'source_fallback', 'reconcile_failed'
        )
    ),
    subject       TEXT NOT NULL CHECK (subject <> ''),
    message       TEXT NOT NULL CHECK (message <> ''),
    first_seen_at TEXT NOT NULL,
    last_seen_at  TEXT NOT NULL,
    occurrences   INTEGER NOT NULL CHECK (occurrences >= 1),
    status        TEXT NOT NULL CHECK (status IN ('open', 'resolved')),
    resolved_at   TEXT,
    resolution    TEXT CHECK (resolution IS NULL OR resolution IN ('auto', 'ack')),
    CHECK ((status = 'open') = (resolved_at IS NULL AND resolution IS NULL))
);

INSERT INTO alerts_new (
    alert_id, kind, subject, message, first_seen_at, last_seen_at, occurrences, status,
    resolved_at, resolution
)
SELECT alert_id, kind, subject, message, first_seen_at, last_seen_at, occurrences, status,
       resolved_at, resolution
FROM alerts;

DROP TABLE alerts;
ALTER TABLE alerts_new RENAME TO alerts;
-- Gom trùng bằng ràng buộc dữ liệu: mỗi điều kiện chỉ có một cảnh báo đang mở.
CREATE UNIQUE INDEX alerts_one_open
    ON alerts (kind, subject) WHERE status = 'open';

-- 3. daily_bars_history: thêm lý do 'source_switch' (dòng cũ và dòng mới đến từ hai nguồn khác
-- nhau). Dòng cũ giữ lý do cũ.
CREATE TABLE daily_bars_history_new (
    history_id          INTEGER PRIMARY KEY,
    symbol              TEXT NOT NULL,
    date                TEXT NOT NULL,
    open                REAL NOT NULL,
    high                REAL NOT NULL,
    low                 REAL NOT NULL,
    close               REAL NOT NULL,
    volume              INTEGER NOT NULL,
    derived             INTEGER NOT NULL CHECK (derived IN (0, 1)),
    file_id             TEXT NOT NULL REFERENCES raw_files (file_id),
    ingested_at         TEXT NOT NULL,
    replaced_at         TEXT NOT NULL,
    replaced_by_file_id TEXT NOT NULL REFERENCES raw_files (file_id),
    reason              TEXT NOT NULL CHECK (
        reason IN ('source_revision', 'derived_replaced', 'derived_recomputed', 'source_switch')
    )
);

INSERT INTO daily_bars_history_new (
    history_id, symbol, date, open, high, low, close, volume, derived, file_id, ingested_at,
    replaced_at, replaced_by_file_id, reason
)
SELECT history_id, symbol, date, open, high, low, close, volume, derived, file_id, ingested_at,
       replaced_at, replaced_by_file_id, reason
FROM daily_bars_history;

DROP TABLE daily_bars_history;
ALTER TABLE daily_bars_history_new RENAME TO daily_bars_history;
CREATE INDEX daily_bars_history_by_symbol ON daily_bars_history (symbol, date);

-- 4. Kết quả đối chiếu giữa hai nguồn (FR-023). Chỉ thêm, giống `forecast_explanations`: khóa
-- chính chặn ghi trùng, trigger chặn sửa và xóa. Ngưỡng đã dùng nằm trong `thresholds` để kết
-- quả cũ vẫn đọc được khi ngưỡng đổi.
CREATE TABLE reconciliation_results (
    run_id          TEXT NOT NULL,
    symbol          TEXT NOT NULL,
    source_a        TEXT NOT NULL CHECK (source_a <> ''),
    source_b        TEXT NOT NULL CHECK (source_b <> ''),
    date_from       TEXT,
    date_to         TEXT,
    sessions        INTEGER NOT NULL CHECK (sessions >= 0),
    compared        INTEGER NOT NULL CHECK (compared >= 0),
    only_a          INTEGER NOT NULL CHECK (only_a >= 0),
    only_b          INTEGER NOT NULL CHECK (only_b >= 0),
    close_mismatch  INTEGER NOT NULL CHECK (close_mismatch >= 0),
    volume_mismatch INTEGER NOT NULL CHECK (volume_mismatch >= 0),
    missing_rate    REAL NOT NULL CHECK (missing_rate >= 0),
    mismatch_rate   REAL NOT NULL CHECK (mismatch_rate >= 0),
    verdict         TEXT NOT NULL CHECK (verdict IN ('PASS', 'FAIL', 'NO_DATA')),
    median_ratio    REAL CHECK (median_ratio IS NULL OR median_ratio >= 0),
    worst           TEXT NOT NULL CHECK (json_valid(worst)),
    thresholds      TEXT NOT NULL CHECK (json_valid(thresholds)),
    created_at      TEXT NOT NULL,
    PRIMARY KEY (run_id, symbol, source_a, source_b)
);

CREATE INDEX reconciliation_results_by_symbol ON reconciliation_results (symbol, created_at);

CREATE TRIGGER reconciliation_results_no_update BEFORE UPDATE ON reconciliation_results
BEGIN SELECT RAISE(ABORT, 'Kết quả đối chiếu không được sửa'); END;
CREATE TRIGGER reconciliation_results_no_delete BEFORE DELETE ON reconciliation_results
BEGIN SELECT RAISE(ABORT, 'Kết quả đối chiếu không được xóa'); END;
