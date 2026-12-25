-- Tự học có người duyệt, drift và safe mode (US6).

-- 1. forecasts: mở ba cột đang bị CHECK khóa ở giá trị rỗng. SQLite không sửa được CHECK, nhưng
-- bỏ rồi thêm lại cột thì không phải dựng lại bảng đang được nhiều bảng khác tham chiếu. Mọi dòng
-- cũ đều có giá trị 0, 0, NULL (CHECK cũ bảo đảm) nên giá trị mặc định giữ nguyên dữ liệu.
-- `scoring_outcomes` đọc `scoring_forecasts`, nên phải bỏ và tạo lại cả hai view.
DROP VIEW scoring_outcomes;
DROP VIEW scoring_forecasts;

ALTER TABLE forecasts DROP COLUMN calibrated;
ALTER TABLE forecasts DROP COLUMN safe_mode;
ALTER TABLE forecasts DROP COLUMN learned_state_version;
ALTER TABLE forecasts ADD COLUMN calibrated INTEGER NOT NULL DEFAULT 0
    CHECK (calibrated IN (0, 1));
ALTER TABLE forecasts ADD COLUMN safe_mode INTEGER NOT NULL DEFAULT 0
    CHECK (safe_mode IN (0, 1));
ALTER TABLE forecasts ADD COLUMN learned_state_version TEXT
    CHECK (learned_state_version IS NULL OR learned_state_version <> '');

CREATE VIEW scoring_forecasts AS
SELECT f.*
FROM forecasts f
WHERE f.live_eligible = 1
  AND f.rowid = (
      SELECT g.rowid
      FROM forecasts g
      WHERE g.live_eligible = 1
        AND g.symbol = f.symbol
        AND g.as_of_date = f.as_of_date
        AND g.horizon = f.horizon
        AND g.model_spec_version = f.model_spec_version
        AND g.role = f.role
      ORDER BY julianday(g.created_at), g.rowid
      LIMIT 1
  );

CREATE VIEW scoring_outcomes AS
SELECT o.*
FROM current_outcomes o
JOIN scoring_forecasts f ON f.forecast_id = o.forecast_id
WHERE o.status = 'ok';

-- 2. alerts: thêm năm loại cảnh báo mới, dựng lại bảng như `0009_sources.sql`.
CREATE TABLE alerts_new (
    alert_id      INTEGER PRIMARY KEY AUTOINCREMENT,
    kind          TEXT NOT NULL CHECK (
        kind IN (
            'pipeline_failed', 'pipeline_missed', 'data_stale', 'disk_high', 'backup_failed',
            'quality_blocked', 'source_fallback', 'reconcile_failed',
            'refit_rejected', 'approval_overdue', 'data_revised', 'drift', 'safe_mode'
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
CREATE UNIQUE INDEX alerts_one_open
    ON alerts (kind, subject) WHERE status = 'open';

-- 3. Trạng thái học: bất biến. Duyệt, từ chối, thay thế, khôi phục là sự kiện chỉ ghi thêm.
CREATE TABLE learned_states (
    state_id           TEXT PRIMARY KEY CHECK (state_id <> ''),
    model_spec_version TEXT NOT NULL,
    parent_id          TEXT REFERENCES learned_states (state_id),
    cutoff             TEXT NOT NULL,   -- mốc học T
    params             TEXT NOT NULL CHECK (json_valid(params)),
    guards             TEXT NOT NULL CHECK (json_valid(guards)),
    data_fingerprint   TEXT NOT NULL,
    n_samples          INTEGER NOT NULL CHECK (n_samples >= 0),
    run_id             TEXT NOT NULL,
    code_version       TEXT NOT NULL,
    created_at         TEXT NOT NULL
);

CREATE TABLE learned_state_events (
    event_id INTEGER PRIMARY KEY AUTOINCREMENT,
    state_id TEXT NOT NULL REFERENCES learned_states (state_id),
    kind     TEXT NOT NULL CHECK (
        kind IN ('created', 'approved', 'rejected', 'superseded', 'restored')
    ),
    actor    TEXT NOT NULL CHECK (actor <> ''),
    at       TEXT NOT NULL,
    note     TEXT NOT NULL DEFAULT ''
);
CREATE INDEX learned_state_events_by_state ON learned_state_events (state_id);

-- 4. Drift: phân phối tham chiếu kèm ngưỡng, và số đo hoặc sự kiện của từng phiên.
CREATE TABLE drift_references (
    reference_id       INTEGER PRIMARY KEY AUTOINCREMENT,
    model_spec_version TEXT NOT NULL,
    date_from          TEXT NOT NULL,
    date_to            TEXT NOT NULL,
    payload            TEXT NOT NULL CHECK (json_valid(payload)),
    created_at         TEXT NOT NULL
);

CREATE TABLE monitor_events (
    event_id INTEGER PRIMARY KEY AUTOINCREMENT,
    kind     TEXT NOT NULL CHECK (
        kind IN ('measure', 'data_revised', 'drift_anomaly', 'learn_checked')
    ),
    key      TEXT NOT NULL CHECK (key <> ''),
    session  TEXT NOT NULL,
    payload  TEXT NOT NULL CHECK (json_valid(payload)),
    at       TEXT NOT NULL
);
CREATE INDEX monitor_events_by_kind ON monitor_events (kind, session);

-- 5. Safe mode: bật và thoát.
CREATE TABLE safe_mode_events (
    event_id       INTEGER PRIMARY KEY AUTOINCREMENT,
    kind           TEXT NOT NULL CHECK (kind IN ('enter', 'exit')),
    actor          TEXT NOT NULL CHECK (actor <> ''),
    reason         TEXT NOT NULL CHECK (reason <> ''),
    effective_from TEXT NOT NULL,
    keys           TEXT NOT NULL CHECK (json_valid(keys)),
    at             TEXT NOT NULL
);

-- `INSERT OR REPLACE` xóa dòng cũ mà không gọi trigger xóa, nên chặn thêm lúc chèn trùng khóa.
CREATE TRIGGER learned_states_no_update BEFORE UPDATE ON learned_states
BEGIN SELECT RAISE(ABORT, 'Trạng thái học không được sửa'); END;
CREATE TRIGGER learned_states_no_delete BEFORE DELETE ON learned_states
BEGIN SELECT RAISE(ABORT, 'Trạng thái học không được xóa'); END;
CREATE TRIGGER learned_states_no_replace BEFORE INSERT ON learned_states
WHEN EXISTS (SELECT 1 FROM learned_states WHERE state_id = NEW.state_id)
BEGIN SELECT RAISE(ABORT, 'Trạng thái học không được ghi đè'); END;

CREATE TRIGGER learned_state_events_no_update BEFORE UPDATE ON learned_state_events
BEGIN SELECT RAISE(ABORT, 'Sự kiện trạng thái học không được sửa'); END;
CREATE TRIGGER learned_state_events_no_delete BEFORE DELETE ON learned_state_events
BEGIN SELECT RAISE(ABORT, 'Sự kiện trạng thái học không được xóa'); END;

CREATE TRIGGER drift_references_no_update BEFORE UPDATE ON drift_references
BEGIN SELECT RAISE(ABORT, 'Tham chiếu drift không được sửa'); END;
CREATE TRIGGER drift_references_no_delete BEFORE DELETE ON drift_references
BEGIN SELECT RAISE(ABORT, 'Tham chiếu drift không được xóa'); END;

CREATE TRIGGER monitor_events_no_update BEFORE UPDATE ON monitor_events
BEGIN SELECT RAISE(ABORT, 'Số đo giám sát không được sửa'); END;
CREATE TRIGGER monitor_events_no_delete BEFORE DELETE ON monitor_events
BEGIN SELECT RAISE(ABORT, 'Số đo giám sát không được xóa'); END;

CREATE TRIGGER safe_mode_events_no_update BEFORE UPDATE ON safe_mode_events
BEGIN SELECT RAISE(ABORT, 'Sự kiện safe mode không được sửa'); END;
CREATE TRIGGER safe_mode_events_no_delete BEFORE DELETE ON safe_mode_events
BEGIN SELECT RAISE(ABORT, 'Sự kiện safe mode không được xóa'); END;
