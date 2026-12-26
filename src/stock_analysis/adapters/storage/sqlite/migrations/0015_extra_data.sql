-- Dữ liệu bổ sung (spec 003, US4): dòng tiền, độ rộng toàn sàn và số liệu quý. Cả ba bảng chỉ ghi
-- thêm, để phân tích lại một ngày cũ luôn thấy đúng số liệu của ngày đó.

-- Giá trị ròng (mua trừ bán) và giá trị thỏa thuận, tính bằng đồng. Phần nguồn không có thì để trống.
CREATE TABLE flow_daily (
    symbol          TEXT NOT NULL CHECK (symbol <> ''),
    date            TEXT NOT NULL CHECK (date GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'),
    foreign_net     REAL,
    proprietary_net REAL,
    put_through     REAL,
    source          TEXT NOT NULL CHECK (source <> ''),
    fetched_at      TEXT NOT NULL,
    PRIMARY KEY (symbol, date)
);

-- Số mã tăng, giảm, đứng giá của toàn sàn; không bao giờ tính từ danh mục theo dõi.
CREATE TABLE market_breadth_daily (
    date       TEXT NOT NULL PRIMARY KEY
        CHECK (date GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'),
    advancing  INTEGER NOT NULL CHECK (advancing >= 0),
    declining  INTEGER NOT NULL CHECK (declining >= 0),
    unchanged  INTEGER NOT NULL CHECK (unchanged >= 0),
    source     TEXT NOT NULL CHECK (source <> ''),
    fetched_at TEXT NOT NULL
);

-- `report_date` là ngày công bố, không phải ngày hết quý. Số bị sửa là một dòng mới có ngày công bố
-- mới, dòng cũ giữ nguyên.
CREATE TABLE fundamentals_quarterly (
    symbol      TEXT NOT NULL CHECK (symbol <> ''),
    quarter     TEXT NOT NULL CHECK (quarter GLOB '[0-9][0-9][0-9][0-9]Q[1-4]'),
    report_date TEXT NOT NULL
        CHECK (report_date GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'),
    net_profit  REAL,
    equity      REAL,
    source      TEXT NOT NULL CHECK (source <> ''),
    fetched_at  TEXT NOT NULL,
    PRIMARY KEY (symbol, quarter, report_date)
);

CREATE TRIGGER flow_daily_no_update BEFORE UPDATE ON flow_daily
BEGIN SELECT RAISE(ABORT, 'Dòng tiền đã lưu không được sửa'); END;
CREATE TRIGGER flow_daily_no_delete BEFORE DELETE ON flow_daily
BEGIN SELECT RAISE(ABORT, 'Dòng tiền đã lưu không được xóa'); END;
CREATE TRIGGER flow_daily_no_replace BEFORE INSERT ON flow_daily
WHEN EXISTS (SELECT 1 FROM flow_daily WHERE symbol = NEW.symbol AND date = NEW.date)
BEGIN SELECT RAISE(ABORT, 'Dòng tiền đã lưu không được ghi đè'); END;

CREATE TRIGGER market_breadth_daily_no_update BEFORE UPDATE ON market_breadth_daily
BEGIN SELECT RAISE(ABORT, 'Độ rộng thị trường đã lưu không được sửa'); END;
CREATE TRIGGER market_breadth_daily_no_delete BEFORE DELETE ON market_breadth_daily
BEGIN SELECT RAISE(ABORT, 'Độ rộng thị trường đã lưu không được xóa'); END;
CREATE TRIGGER market_breadth_daily_no_replace BEFORE INSERT ON market_breadth_daily
WHEN EXISTS (SELECT 1 FROM market_breadth_daily WHERE date = NEW.date)
BEGIN SELECT RAISE(ABORT, 'Độ rộng thị trường đã lưu không được ghi đè'); END;

CREATE TRIGGER fundamentals_quarterly_no_update BEFORE UPDATE ON fundamentals_quarterly
BEGIN SELECT RAISE(ABORT, 'Số liệu quý đã lưu không được sửa'); END;
CREATE TRIGGER fundamentals_quarterly_no_delete BEFORE DELETE ON fundamentals_quarterly
BEGIN SELECT RAISE(ABORT, 'Số liệu quý đã lưu không được xóa'); END;
CREATE TRIGGER fundamentals_quarterly_no_replace BEFORE INSERT ON fundamentals_quarterly
WHEN EXISTS (
    SELECT 1 FROM fundamentals_quarterly
    WHERE symbol = NEW.symbol AND quarter = NEW.quarter AND report_date = NEW.report_date
)
BEGIN SELECT RAISE(ABORT, 'Số liệu quý đã lưu không được ghi đè'); END;
