-- Challenger chạy shadow và promotion có người duyệt (spec 003, US1).

-- 1. forecasts: mở cột `role` và thêm `experiment_id`, theo cách của `0011_learning.sql`. Mọi dòng
-- cũ đều là `champion` (CHECK cũ bảo đảm) nên giá trị mặc định giữ nguyên dữ liệu.
DROP VIEW scoring_outcomes;
DROP VIEW scoring_forecasts;
DROP INDEX forecasts_by_key;

ALTER TABLE forecasts DROP COLUMN role;
ALTER TABLE forecasts ADD COLUMN role TEXT NOT NULL DEFAULT 'champion'
    CHECK (role IN ('champion', 'challenger'));
ALTER TABLE forecasts ADD COLUMN experiment_id TEXT REFERENCES experiments (experiment_id)
    CHECK ((role = 'challenger') = (experiment_id IS NOT NULL));

CREATE INDEX forecasts_by_key
    ON forecasts (symbol, as_of_date, horizon, model_spec_version, role);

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

-- 2. alerts: thêm sáu loại cảnh báo của Phase 3.
CREATE TABLE alerts_new (
    alert_id      INTEGER PRIMARY KEY AUTOINCREMENT,
    kind          TEXT NOT NULL CHECK (
        kind IN (
            'pipeline_failed', 'pipeline_missed', 'data_stale', 'disk_high', 'backup_failed',
            'quality_blocked', 'source_fallback', 'reconcile_failed',
            'refit_rejected', 'approval_overdue', 'data_revised', 'drift', 'safe_mode',
            'degradation', 'degradation_warn', 'challenger_failed', 'training_failed',
            'notify_failed', 'extra_data_missing'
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

-- 3. Challenger: nội dung file phủ lưu tại đây, nên sửa file sau đó không đổi mô hình đang chạy.
-- Mở và đóng là sự kiện chỉ ghi thêm.
CREATE TABLE challengers (
    model_spec_version TEXT NOT NULL CHECK (model_spec_version <> ''),
    experiment_id      TEXT NOT NULL REFERENCES experiments (experiment_id),
    overlay            TEXT NOT NULL CHECK (json_valid(overlay)),
    created_at         TEXT NOT NULL,
    PRIMARY KEY (model_spec_version, experiment_id)
);

CREATE TABLE challenger_events (
    event_id           INTEGER PRIMARY KEY AUTOINCREMENT,
    model_spec_version TEXT NOT NULL,
    experiment_id      TEXT NOT NULL,
    kind               TEXT NOT NULL CHECK (kind IN ('opened', 'closed', 'promoted')),
    actor              TEXT NOT NULL CHECK (actor <> ''),
    at                 TEXT NOT NULL,
    note               TEXT NOT NULL DEFAULT '',
    FOREIGN KEY (model_spec_version, experiment_id)
        REFERENCES challengers (model_spec_version, experiment_id)
);

-- 4. Promotion: spec cũ, spec mới, kết quả từng điều kiện, người duyệt và phiên hiệu lực.
CREATE TABLE promotions (
    promotion_id   INTEGER PRIMARY KEY AUTOINCREMENT,
    old_spec       TEXT NOT NULL CHECK (old_spec <> ''),
    new_spec       TEXT NOT NULL CHECK (new_spec <> ''),
    experiment_id  TEXT NOT NULL REFERENCES experiments (experiment_id),
    overlay        TEXT NOT NULL CHECK (json_valid(overlay)),
    conditions     TEXT NOT NULL CHECK (json_valid(conditions)),
    approver       TEXT NOT NULL CHECK (approver <> ''),
    note           TEXT NOT NULL CHECK (note <> ''),
    at             TEXT NOT NULL,
    effective_from TEXT NOT NULL
);

CREATE TRIGGER challengers_no_update BEFORE UPDATE ON challengers
BEGIN SELECT RAISE(ABORT, 'Challenger không được sửa'); END;
CREATE TRIGGER challengers_no_delete BEFORE DELETE ON challengers
BEGIN SELECT RAISE(ABORT, 'Challenger không được xóa'); END;
CREATE TRIGGER challengers_no_replace BEFORE INSERT ON challengers
WHEN EXISTS (
    SELECT 1 FROM challengers
    WHERE model_spec_version = NEW.model_spec_version AND experiment_id = NEW.experiment_id
)
BEGIN SELECT RAISE(ABORT, 'Challenger không được ghi đè'); END;

CREATE TRIGGER challenger_events_no_update BEFORE UPDATE ON challenger_events
BEGIN SELECT RAISE(ABORT, 'Sự kiện challenger không được sửa'); END;
CREATE TRIGGER challenger_events_no_delete BEFORE DELETE ON challenger_events
BEGIN SELECT RAISE(ABORT, 'Sự kiện challenger không được xóa'); END;
CREATE TRIGGER challenger_events_no_replace BEFORE INSERT ON challenger_events
WHEN EXISTS (SELECT 1 FROM challenger_events WHERE event_id = NEW.event_id)
BEGIN SELECT RAISE(ABORT, 'Sự kiện challenger không được ghi đè'); END;

CREATE TRIGGER promotions_no_update BEFORE UPDATE ON promotions
BEGIN SELECT RAISE(ABORT, 'Promotion không được sửa'); END;
CREATE TRIGGER promotions_no_delete BEFORE DELETE ON promotions
BEGIN SELECT RAISE(ABORT, 'Promotion không được xóa'); END;
CREATE TRIGGER promotions_no_replace BEFORE INSERT ON promotions
WHEN EXISTS (SELECT 1 FROM promotions WHERE promotion_id = NEW.promotion_id)
BEGIN SELECT RAISE(ABORT, 'Promotion không được ghi đè'); END;
