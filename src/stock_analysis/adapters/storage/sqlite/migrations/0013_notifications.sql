-- Cảnh báo suy giảm và thông báo đẩy (spec 003, US6).

-- 1. monitor_events: thêm loại `sequential`. SQLite không sửa được CHECK nên phải dựng lại bảng.
-- Bỏ bảng cũ cũng bỏ chỉ mục và trigger của nó, nên tạo lại đúng như `0011_learning.sql`. Trigger
-- chặn xóa không chạy khi DROP TABLE.
CREATE TABLE monitor_events_new (
    event_id INTEGER PRIMARY KEY AUTOINCREMENT,
    kind     TEXT NOT NULL CHECK (
        kind IN ('measure', 'data_revised', 'drift_anomaly', 'learn_checked', 'sequential')
    ),
    key      TEXT NOT NULL CHECK (key <> ''),
    session  TEXT NOT NULL,
    payload  TEXT NOT NULL CHECK (json_valid(payload)),
    at       TEXT NOT NULL
);

INSERT INTO monitor_events_new (event_id, kind, key, session, payload, at)
SELECT event_id, kind, key, session, payload, at FROM monitor_events;

DROP TABLE monitor_events;
ALTER TABLE monitor_events_new RENAME TO monitor_events;
CREATE INDEX monitor_events_by_kind ON monitor_events (kind, session);

CREATE TRIGGER monitor_events_no_update BEFORE UPDATE ON monitor_events
BEGIN SELECT RAISE(ABORT, 'Số đo giám sát không được sửa'); END;
CREATE TRIGGER monitor_events_no_delete BEFORE DELETE ON monitor_events
BEGIN SELECT RAISE(ABORT, 'Số đo giám sát không được xóa'); END;

-- 2. Nhật ký gửi thông báo. Dòng được ghi trước khi gửi (`pending`) rồi mới cập nhật kết quả. Khóa
-- duy nhất chống gửi trùng; `day` là ngày mở cảnh báo theo giờ Việt Nam. Dòng còn `pending` sau khi
-- chương trình dừng giữa chừng được coi như không rõ đã gửi hay chưa, nên không gửi lại.
CREATE TABLE notifications (
    notification_id INTEGER PRIMARY KEY AUTOINCREMENT,
    day             TEXT NOT NULL,
    kind            TEXT NOT NULL CHECK (kind <> ''),
    subject         TEXT NOT NULL CHECK (subject <> ''),
    channel         TEXT NOT NULL CHECK (channel <> ''),
    status          TEXT NOT NULL CHECK (status IN ('pending', 'sent', 'failed', 'unknown')),
    attempts        INTEGER NOT NULL CHECK (attempts >= 1),
    detail          TEXT NOT NULL DEFAULT '',
    created_at      TEXT NOT NULL,
    updated_at      TEXT NOT NULL,
    UNIQUE (day, kind, subject, channel)
);

CREATE TRIGGER notifications_no_delete BEFORE DELETE ON notifications
BEGIN SELECT RAISE(ABORT, 'Nhật ký gửi thông báo không được xóa'); END;
