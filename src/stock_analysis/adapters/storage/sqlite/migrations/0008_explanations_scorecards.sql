-- Giải thích song ngữ của dự báo (FR-012) và bảng điểm hiệu quả thực tế (FR-019).

-- Giải thích lưu bất biến cùng dự báo, nên sửa mẫu câu về sau không đổi bản đã lưu. Bảng riêng vì
-- `forecasts` không được sửa; dự báo có từ trước được bù muộn (`backfilled = 1`). Chỉ thêm, cùng
-- kiểu `forecasts`: chặn sửa, xóa, ghi đè (kể cả `INSERT OR REPLACE`).
CREATE TABLE forecast_explanations (
    forecast_id      TEXT NOT NULL REFERENCES forecasts (forecast_id),
    lang             TEXT NOT NULL CHECK (lang IN ('vi', 'en')),
    text             TEXT NOT NULL CHECK (text <> ''),
    template_version TEXT NOT NULL CHECK (template_version <> ''),
    backfilled       INTEGER NOT NULL CHECK (backfilled IN (0, 1)),
    -- Chỉ để truy vết, không dùng trong tính toán, nên để cơ sở dữ liệu tự điền.
    created_at       TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
    PRIMARY KEY (forecast_id, lang)
);

CREATE TRIGGER forecast_explanations_no_update BEFORE UPDATE ON forecast_explanations
BEGIN SELECT RAISE(ABORT, 'Giải thích không được sửa'); END;
CREATE TRIGGER forecast_explanations_no_delete BEFORE DELETE ON forecast_explanations
BEGIN SELECT RAISE(ABORT, 'Giải thích không được xóa'); END;
CREATE TRIGGER forecast_explanations_no_replace BEFORE INSERT ON forecast_explanations
WHEN EXISTS (
    SELECT 1 FROM forecast_explanations
    WHERE forecast_id = NEW.forecast_id AND lang = NEW.lang
)
BEGIN SELECT RAISE(ABORT, 'Giải thích không được ghi đè'); END;

-- Bảng điểm chụp mỗi ngày cho từng `model_spec_version`. Khác `forecasts`, đây là dữ liệu dẫn xuất
-- (tính lại được từ dự báo và kết quả vốn bất biến): cùng `outcomes_digest` thì không ghi, khác
-- thì thay dòng của ngày đó. `payload` là JSON, khung ở `contracts/dashboard.md`.
CREATE TABLE scorecard_snapshots (
    snapshot_id        INTEGER PRIMARY KEY AUTOINCREMENT,
    data_day           TEXT NOT NULL,
    model_spec_version TEXT NOT NULL CHECK (model_spec_version <> ''),
    backtest_run_id    TEXT,
    outcomes_digest    TEXT NOT NULL CHECK (outcomes_digest <> ''),
    payload            TEXT NOT NULL,
    run_id             TEXT NOT NULL,
    code_version       TEXT NOT NULL,
    created_at         TEXT NOT NULL
);

CREATE UNIQUE INDEX scorecard_snapshots_one_per_day
    ON scorecard_snapshots (data_day, model_spec_version);
