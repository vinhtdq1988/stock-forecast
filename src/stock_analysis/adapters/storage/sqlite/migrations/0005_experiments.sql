-- Sổ thí nghiệm, lần backtest và lần mở cửa sổ khóa (data-model.md, “Thí nghiệm và backtest”).

CREATE TABLE experiments (
    experiment_id         TEXT PRIMARY KEY,
    registered_at         TEXT NOT NULL,
    hypothesis            TEXT NOT NULL,
    spec_diff             TEXT NOT NULL DEFAULT '',
    success_criteria      TEXT NOT NULL,
    data_region           TEXT NOT NULL,
    registered_thresholds TEXT,
    status                TEXT NOT NULL CHECK (status IN ('registered', 'locked', 'closed')),
    result                TEXT,
    decision              TEXT CHECK (decision IN ('accepted', 'rejected', 'inconclusive')),
    CHECK ((decision IS NULL) = (status <> 'closed'))
);

-- Thí nghiệm có sẵn cho các lần thử tự do. Không đăng ký ngưỡng và vùng dữ liệu.
INSERT INTO experiments (
    experiment_id, registered_at, hypothesis, spec_diff, success_criteria, data_region, status
) VALUES (
    'exploration', strftime('%Y-%m-%dT%H:%M:%S+00:00', 'now'),
    'Thử tự do, không đăng ký trước', '', 'Không có', '[]', 'registered'
);

CREATE TABLE backtest_runs (
    run_id             TEXT PRIMARY KEY,
    experiment_id      TEXT NOT NULL REFERENCES experiments (experiment_id),
    config_version     TEXT NOT NULL REFERENCES config_versions (config_version),
    model_spec_version TEXT NOT NULL,
    code_version       TEXT NOT NULL,
    seed               INTEGER NOT NULL,
    data_hash          TEXT NOT NULL,
    raw_files_until    TEXT NOT NULL,
    period             TEXT NOT NULL,
    windows            TEXT NOT NULL,
    status             TEXT NOT NULL CHECK (status IN ('ok', 'partial', 'failed')),
    result_hash        TEXT,
    metrics            TEXT NOT NULL,
    artifacts_path     TEXT,
    created_at         TEXT NOT NULL
);

-- `run_id` không trỏ tới `backtest_runs`: dòng này được ghi trước khi đọc dữ liệu.
CREATE TABLE holdout_usage (
    usage_id       INTEGER PRIMARY KEY,
    window_id      TEXT NOT NULL UNIQUE,
    experiment_id  TEXT NOT NULL REFERENCES experiments (experiment_id),
    run_id         TEXT NOT NULL,
    config_version TEXT NOT NULL REFERENCES config_versions (config_version),
    opened_at      TEXT NOT NULL
);

CREATE INDEX backtest_runs_by_experiment ON backtest_runs (experiment_id);

CREATE TRIGGER experiments_keep_thresholds BEFORE UPDATE ON experiments
WHEN NEW.registered_thresholds IS NOT OLD.registered_thresholds
    OR NEW.experiment_id <> OLD.experiment_id
    OR NEW.registered_at <> OLD.registered_at
BEGIN SELECT RAISE(ABORT, 'Ngưỡng đã đăng ký không được sửa'); END;
CREATE TRIGGER experiments_keep_text BEFORE UPDATE ON experiments
WHEN OLD.status <> 'registered' AND (
    NEW.hypothesis <> OLD.hypothesis
    OR NEW.spec_diff <> OLD.spec_diff
    OR NEW.success_criteria <> OLD.success_criteria
    OR NEW.data_region <> OLD.data_region
)
BEGIN SELECT RAISE(ABORT, 'Thí nghiệm đã khóa sau khi có kết quả'); END;
CREATE TRIGGER experiments_no_delete BEFORE DELETE ON experiments
BEGIN SELECT RAISE(ABORT, 'Thí nghiệm không được xóa'); END;
CREATE TRIGGER experiments_no_replace BEFORE INSERT ON experiments
WHEN EXISTS (SELECT 1 FROM experiments WHERE experiment_id = NEW.experiment_id)
BEGIN SELECT RAISE(ABORT, 'Thí nghiệm không được ghi đè'); END;

CREATE TRIGGER backtest_runs_no_update BEFORE UPDATE ON backtest_runs
BEGIN SELECT RAISE(ABORT, 'Lần backtest không được sửa'); END;
CREATE TRIGGER backtest_runs_no_delete BEFORE DELETE ON backtest_runs
BEGIN SELECT RAISE(ABORT, 'Lần backtest không được xóa'); END;
CREATE TRIGGER backtest_runs_no_replace BEFORE INSERT ON backtest_runs
WHEN EXISTS (SELECT 1 FROM backtest_runs WHERE run_id = NEW.run_id)
BEGIN SELECT RAISE(ABORT, 'Lần backtest không được ghi đè'); END;

CREATE TRIGGER holdout_usage_no_update BEFORE UPDATE ON holdout_usage
BEGIN SELECT RAISE(ABORT, 'Lần mở cửa sổ khóa không được sửa'); END;
CREATE TRIGGER holdout_usage_no_delete BEFORE DELETE ON holdout_usage
BEGIN SELECT RAISE(ABORT, 'Lần mở cửa sổ khóa không được xóa'); END;
CREATE TRIGGER holdout_usage_no_replace BEFORE INSERT ON holdout_usage
WHEN EXISTS (
    SELECT 1 FROM holdout_usage
    WHERE window_id = NEW.window_id OR usage_id = NEW.usage_id
)
BEGIN SELECT RAISE(ABORT, 'Lần mở cửa sổ khóa không được ghi đè'); END;
