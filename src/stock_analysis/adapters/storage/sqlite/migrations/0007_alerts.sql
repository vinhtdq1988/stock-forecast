-- Cảnh báo vận hành (FR-011). Khác `forecasts` và `forecast_outcomes`, bảng này được sửa:
-- phát hiện lại cùng điều kiện thì cập nhật `last_seen_at`, `occurrences`; hết điều kiện hoặc
-- người dùng xác nhận thì đóng. Chỉ chứa thông tin vận hành, không dùng để tính thống kê.

CREATE TABLE alerts (
    alert_id      INTEGER PRIMARY KEY AUTOINCREMENT,
    kind          TEXT NOT NULL CHECK (
        kind IN ('pipeline_failed', 'pipeline_missed', 'data_stale', 'disk_high', 'backup_failed')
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

-- Gom trùng bằng ràng buộc dữ liệu: mỗi điều kiện chỉ có một cảnh báo đang mở.
CREATE UNIQUE INDEX alerts_one_open
    ON alerts (kind, subject) WHERE status = 'open';
