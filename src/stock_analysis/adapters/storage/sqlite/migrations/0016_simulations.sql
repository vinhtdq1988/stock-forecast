-- Các lần mô phỏng chiến lược (spec 004, US2). Mỗi lần chạy có một dòng cho mỗi biến thể và mức chi
-- phí. Bảng chỉ ghi thêm, để số biến thể đã thử không bao giờ bị đếm thiếu.
CREATE TABLE simulation_runs (
    run_id             TEXT NOT NULL CHECK (run_id <> ''),
    variant            TEXT NOT NULL CHECK (variant <> ''),
    cost_level         TEXT NOT NULL CHECK (cost_level <> ''),
    experiment_id      TEXT NOT NULL REFERENCES experiments (experiment_id),
    backtest_run_id    TEXT NOT NULL REFERENCES backtest_runs (run_id),
    -- Mã băm của bộ quy tắc mua bán; không gồm mức chi phí.
    rule_hash          TEXT NOT NULL CHECK (rule_hash <> ''),
    trading_rules_hash TEXT NOT NULL CHECK (trading_rules_hash <> ''),
    data_hash          TEXT NOT NULL CHECK (data_hash <> ''),
    result_hash        TEXT NOT NULL CHECK (result_hash <> ''),
    period             TEXT NOT NULL,
    metrics            TEXT NOT NULL,
    artifacts_path     TEXT NOT NULL,
    code_version       TEXT NOT NULL,
    created_at         TEXT NOT NULL,
    PRIMARY KEY (run_id, variant, cost_level)
);

CREATE INDEX simulation_runs_by_experiment ON simulation_runs (experiment_id);

CREATE TRIGGER simulation_runs_no_update BEFORE UPDATE ON simulation_runs
BEGIN SELECT RAISE(ABORT, 'Lần mô phỏng đã lưu không được sửa'); END;
CREATE TRIGGER simulation_runs_no_delete BEFORE DELETE ON simulation_runs
BEGIN SELECT RAISE(ABORT, 'Lần mô phỏng đã lưu không được xóa'); END;
CREATE TRIGGER simulation_runs_no_replace BEFORE INSERT ON simulation_runs
WHEN EXISTS (
    SELECT 1 FROM simulation_runs
    WHERE run_id = NEW.run_id AND variant = NEW.variant AND cost_level = NEW.cost_level
)
BEGIN SELECT RAISE(ABORT, 'Lần mô phỏng đã lưu không được ghi đè'); END;
