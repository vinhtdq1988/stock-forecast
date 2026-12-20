-- Tín hiệu và dự báo. Chỉ thêm, không sửa, không xóa (data-model.md, F2.03).

CREATE TABLE signals (
    signal_id        TEXT PRIMARY KEY,
    run_id           TEXT NOT NULL,
    symbol           TEXT NOT NULL REFERENCES instruments (symbol),
    as_of_date       TEXT NOT NULL,
    analyzer_id      TEXT NOT NULL,
    analyzer_version TEXT NOT NULL,
    horizon          TEXT NOT NULL,
    direction        INTEGER NOT NULL CHECK (direction IN (-1, 0, 1)),
    strength         REAL NOT NULL CHECK (strength BETWEEN 0 AND 1),
    confidence       REAL NOT NULL CHECK (confidence BETWEEN 0 AND 1),
    probs            TEXT,
    rationale        TEXT NOT NULL,
    metadata         TEXT NOT NULL
);

CREATE TABLE forecasts (
    forecast_id           TEXT PRIMARY KEY,
    run_id                TEXT NOT NULL,
    symbol                TEXT NOT NULL REFERENCES instruments (symbol),
    as_of_date            TEXT NOT NULL,
    horizon               TEXT NOT NULL,
    p_up                  REAL NOT NULL CHECK (p_up BETWEEN 0 AND 1),
    p_side                REAL NOT NULL CHECK (p_side BETWEEN 0 AND 1),
    p_down                REAL NOT NULL CHECK (p_down BETWEEN 0 AND 1),
    label                 TEXT NOT NULL CHECK (label IN ('UP', 'SIDEWAYS', 'DOWN')),
    uncertain             INTEGER NOT NULL CHECK (uncertain IN (0, 1)),
    confidence            REAL NOT NULL CHECK (confidence BETWEEN 0 AND 1),
    agreement             REAL NOT NULL CHECK (agreement BETWEEN 0 AND 1),
    key_levels            TEXT NOT NULL,
    contributions         TEXT NOT NULL,
    aggregator_id         TEXT NOT NULL,
    label_rule            TEXT NOT NULL,
    ref_close             REAL NOT NULL CHECK (ref_close > 0),
    data_cutoff           TEXT NOT NULL,
    calibrated            INTEGER NOT NULL CHECK (calibrated = 0),
    safe_mode             INTEGER NOT NULL CHECK (safe_mode = 0),
    role                  TEXT NOT NULL CHECK (role = 'champion'),
    learned_state_version TEXT CHECK (learned_state_version IS NULL),
    model_spec_version    TEXT NOT NULL,
    config_version        TEXT NOT NULL REFERENCES config_versions (config_version),
    code_version          TEXT NOT NULL,
    code_dirty            INTEGER NOT NULL CHECK (code_dirty IN (0, 1)),
    input_hash            TEXT NOT NULL,
    raw_files_until       TEXT NOT NULL,
    created_at            TEXT NOT NULL,
    live_eligible         INTEGER NOT NULL CHECK (live_eligible IN (0, 1)),
    CHECK (abs(p_up + p_side + p_down - 1) <= 0.000001)
);

CREATE TABLE forecast_signals (
    forecast_id TEXT NOT NULL REFERENCES forecasts (forecast_id),
    signal_id   TEXT NOT NULL REFERENCES signals (signal_id),
    PRIMARY KEY (forecast_id, signal_id)
);

CREATE INDEX forecasts_by_key
    ON forecasts (symbol, as_of_date, horizon, model_spec_version, role);
CREATE INDEX signals_by_run ON signals (run_id);

-- `UPDATE` và `DELETE` bị chặn. `INSERT OR REPLACE` xóa dòng cũ mà không gọi trigger xóa,
-- nên chặn thêm ở lúc chèn dòng trùng khóa.
CREATE TRIGGER signals_no_update BEFORE UPDATE ON signals
BEGIN SELECT RAISE(ABORT, 'Tín hiệu không được sửa'); END;
CREATE TRIGGER signals_no_delete BEFORE DELETE ON signals
BEGIN SELECT RAISE(ABORT, 'Tín hiệu không được xóa'); END;
CREATE TRIGGER signals_no_replace BEFORE INSERT ON signals
WHEN EXISTS (SELECT 1 FROM signals WHERE signal_id = NEW.signal_id)
BEGIN SELECT RAISE(ABORT, 'Tín hiệu không được ghi đè'); END;

CREATE TRIGGER forecasts_no_update BEFORE UPDATE ON forecasts
BEGIN SELECT RAISE(ABORT, 'Dự báo không được sửa'); END;
CREATE TRIGGER forecasts_no_delete BEFORE DELETE ON forecasts
BEGIN SELECT RAISE(ABORT, 'Dự báo không được xóa'); END;
CREATE TRIGGER forecasts_no_replace BEFORE INSERT ON forecasts
WHEN EXISTS (SELECT 1 FROM forecasts WHERE forecast_id = NEW.forecast_id)
BEGIN SELECT RAISE(ABORT, 'Dự báo không được ghi đè'); END;

CREATE TRIGGER forecast_signals_no_update BEFORE UPDATE ON forecast_signals
BEGIN SELECT RAISE(ABORT, 'Liên kết dự báo và tín hiệu không được sửa'); END;
CREATE TRIGGER forecast_signals_no_delete BEFORE DELETE ON forecast_signals
BEGIN SELECT RAISE(ABORT, 'Liên kết dự báo và tín hiệu không được xóa'); END;
CREATE TRIGGER forecast_signals_no_replace BEFORE INSERT ON forecast_signals
WHEN EXISTS (
    SELECT 1 FROM forecast_signals
    WHERE forecast_id = NEW.forecast_id AND signal_id = NEW.signal_id
)
BEGIN SELECT RAISE(ABORT, 'Liên kết dự báo và tín hiệu không được ghi đè'); END;

-- Mỗi (mã, ngày, khung, phiên bản mô hình, vai trò): dự báo thật được tạo sớm nhất.
-- `julianday` quy mọi múi giờ về cùng một thời điểm.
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
