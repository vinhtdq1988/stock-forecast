-- Kết quả chấm điểm hằng ngày. Chỉ thêm, không sửa, không xóa (cùng kiểu `forecasts`).
-- Chấm lại ghi dòng mới có `supersedes` trỏ về dòng cũ; dòng cũ giữ nguyên.

CREATE TABLE forecast_outcomes (
    outcome_id      TEXT PRIMARY KEY,
    forecast_id     TEXT NOT NULL REFERENCES forecasts (forecast_id),
    status          TEXT NOT NULL CHECK (status IN ('ok', 'unevaluable', 'suspect')),
    reason          TEXT,
    target_date     TEXT,
    period_return   REAL,
    thr             REAL CHECK (thr IS NULL OR thr >= 0),
    actual          TEXT CHECK (actual IS NULL OR actual IN ('UP', 'SIDEWAYS', 'DOWN')),
    hit             INTEGER CHECK (hit IS NULL OR hit IN (0, 1)),
    directional_hit INTEGER CHECK (directional_hit IS NULL OR directional_hit IN (0, 1)),
    brier           REAL CHECK (brier IS NULL OR brier >= 0),
    supersedes      TEXT REFERENCES forecast_outcomes (outcome_id),
    data_snapshot   TEXT NOT NULL,
    run_id          TEXT NOT NULL,
    code_version    TEXT NOT NULL,
    code_dirty      INTEGER NOT NULL CHECK (code_dirty IN (0, 1)),
    evaluated_at    TEXT NOT NULL
);

CREATE TABLE signal_outcomes (
    outcome_id      TEXT NOT NULL REFERENCES forecast_outcomes (outcome_id),
    signal_id       TEXT NOT NULL REFERENCES signals (signal_id),
    analyzer_id     TEXT NOT NULL,
    direction       INTEGER NOT NULL CHECK (direction IN (-1, 0, 1)),
    hit             INTEGER CHECK (hit IS NULL OR hit IN (0, 1)),
    directional_hit INTEGER CHECK (directional_hit IS NULL OR directional_hit IN (0, 1)),
    brier           REAL CHECK (brier IS NULL OR brier >= 0),
    informative     INTEGER NOT NULL CHECK (informative IN (0, 1)),
    PRIMARY KEY (outcome_id, signal_id)
);

-- `hit` và `directional_hit` là số thực: baseline `random` ghi xác suất đoán trúng kỳ vọng.
CREATE TABLE baseline_outcomes (
    outcome_id      TEXT NOT NULL REFERENCES forecast_outcomes (outcome_id),
    baseline        TEXT NOT NULL
        CHECK (baseline IN ('random', 'majority', 'persistence', 'buy_hold', 'climatology')),
    predicted_label TEXT CHECK (predicted_label IS NULL OR predicted_label IN ('UP', 'SIDEWAYS', 'DOWN')),
    p_up            REAL NOT NULL CHECK (p_up BETWEEN 0 AND 1),
    p_side          REAL NOT NULL CHECK (p_side BETWEEN 0 AND 1),
    p_down          REAL NOT NULL CHECK (p_down BETWEEN 0 AND 1),
    hit             REAL CHECK (hit IS NULL OR hit BETWEEN 0 AND 1),
    directional_hit REAL CHECK (directional_hit IS NULL OR directional_hit BETWEEN 0 AND 1),
    brier           REAL CHECK (brier IS NULL OR brier >= 0),
    PRIMARY KEY (outcome_id, baseline)
);

-- Chạy lại không sinh dòng trùng: một dòng gốc cho mỗi dự báo, và mỗi dòng bị thay thế tối đa
-- một lần.
CREATE UNIQUE INDEX forecast_outcomes_one_root
    ON forecast_outcomes (forecast_id) WHERE supersedes IS NULL;
CREATE UNIQUE INDEX forecast_outcomes_one_successor
    ON forecast_outcomes (supersedes) WHERE supersedes IS NOT NULL;
CREATE INDEX forecast_outcomes_by_forecast ON forecast_outcomes (forecast_id);

-- `UPDATE` và `DELETE` bị chặn. `INSERT OR REPLACE` xóa dòng cũ mà không gọi trigger xóa, nên
-- chặn thêm ở lúc chèn dòng trùng khóa hoặc trùng index duy nhất ở trên.
CREATE TRIGGER forecast_outcomes_no_update BEFORE UPDATE ON forecast_outcomes
BEGIN SELECT RAISE(ABORT, 'Kết quả chấm điểm không được sửa'); END;
CREATE TRIGGER forecast_outcomes_no_delete BEFORE DELETE ON forecast_outcomes
BEGIN SELECT RAISE(ABORT, 'Kết quả chấm điểm không được xóa'); END;
CREATE TRIGGER forecast_outcomes_no_replace BEFORE INSERT ON forecast_outcomes
WHEN EXISTS (SELECT 1 FROM forecast_outcomes WHERE outcome_id = NEW.outcome_id)
BEGIN SELECT RAISE(ABORT, 'Kết quả chấm điểm không được ghi đè'); END;
CREATE TRIGGER forecast_outcomes_no_second_root BEFORE INSERT ON forecast_outcomes
WHEN NEW.supersedes IS NULL
 AND EXISTS (
    SELECT 1 FROM forecast_outcomes
    WHERE forecast_id = NEW.forecast_id AND supersedes IS NULL
 )
BEGIN SELECT RAISE(ABORT, 'Dự báo đã có kết quả gốc, không được ghi đè'); END;
CREATE TRIGGER forecast_outcomes_no_second_successor BEFORE INSERT ON forecast_outcomes
WHEN NEW.supersedes IS NOT NULL
 AND EXISTS (SELECT 1 FROM forecast_outcomes WHERE supersedes = NEW.supersedes)
BEGIN SELECT RAISE(ABORT, 'Kết quả này đã bị thay thế, không được ghi đè'); END;
CREATE TRIGGER forecast_outcomes_same_forecast BEFORE INSERT ON forecast_outcomes
WHEN NEW.supersedes IS NOT NULL
 AND NOT EXISTS (
    SELECT 1 FROM forecast_outcomes
    WHERE outcome_id = NEW.supersedes AND forecast_id = NEW.forecast_id
 )
BEGIN SELECT RAISE(ABORT, 'Dòng thay thế phải cùng dự báo với dòng cũ'); END;

CREATE TRIGGER signal_outcomes_no_update BEFORE UPDATE ON signal_outcomes
BEGIN SELECT RAISE(ABORT, 'Kết quả của phương pháp không được sửa'); END;
CREATE TRIGGER signal_outcomes_no_delete BEFORE DELETE ON signal_outcomes
BEGIN SELECT RAISE(ABORT, 'Kết quả của phương pháp không được xóa'); END;
CREATE TRIGGER signal_outcomes_no_replace BEFORE INSERT ON signal_outcomes
WHEN EXISTS (
    SELECT 1 FROM signal_outcomes
    WHERE outcome_id = NEW.outcome_id AND signal_id = NEW.signal_id
)
BEGIN SELECT RAISE(ABORT, 'Kết quả của phương pháp không được ghi đè'); END;

CREATE TRIGGER baseline_outcomes_no_update BEFORE UPDATE ON baseline_outcomes
BEGIN SELECT RAISE(ABORT, 'Kết quả của baseline không được sửa'); END;
CREATE TRIGGER baseline_outcomes_no_delete BEFORE DELETE ON baseline_outcomes
BEGIN SELECT RAISE(ABORT, 'Kết quả của baseline không được xóa'); END;
CREATE TRIGGER baseline_outcomes_no_replace BEFORE INSERT ON baseline_outcomes
WHEN EXISTS (
    SELECT 1 FROM baseline_outcomes
    WHERE outcome_id = NEW.outcome_id AND baseline = NEW.baseline
)
BEGIN SELECT RAISE(ABORT, 'Kết quả của baseline không được ghi đè'); END;

-- Dòng hiện hành: chưa bị chấm lại.
CREATE VIEW current_outcomes AS
SELECT o.*
FROM forecast_outcomes o
WHERE NOT EXISTS (SELECT 1 FROM forecast_outcomes n WHERE n.supersedes = o.outcome_id);

-- Thống kê chính: dòng hiện hành có `status = 'ok'` của dự báo thật đầu tiên mỗi khóa.
CREATE VIEW scoring_outcomes AS
SELECT o.*
FROM current_outcomes o
JOIN scoring_forecasts f ON f.forecast_id = o.forecast_id
WHERE o.status = 'ok';
