-- Sự kiện doanh nghiệp, giá tự điều chỉnh, chỗ lệch và vấn đề chất lượng (data-model.md).

CREATE TABLE corporate_actions (
    symbol     TEXT NOT NULL REFERENCES instruments (symbol),
    ex_date    TEXT NOT NULL,
    type       TEXT NOT NULL CHECK (type IN (
        'cash_dividend', 'stock_dividend', 'bonus_share', 'split', 'rights_issue', 'inferred'
    )),
    seq        INTEGER NOT NULL CHECK (seq >= 1),
    ratio      REAL CHECK (ratio > 0),
    amount     REAL CHECK (amount > 0),
    price      REAL CHECK (price > 0),
    factor     REAL CHECK (factor > 0),
    source     TEXT NOT NULL,
    source_ref TEXT,
    verified   INTEGER NOT NULL CHECK (verified IN (0, 1)),
    PRIMARY KEY (symbol, ex_date, type, seq),
    CHECK (verified = 0 OR (source = 'manual' AND source_ref IS NOT NULL))
);

CREATE TABLE adjusted_bars (
    symbol     TEXT NOT NULL REFERENCES instruments (symbol),
    date       TEXT NOT NULL,
    adj_factor REAL NOT NULL,
    vol_factor REAL NOT NULL,
    open       REAL NOT NULL,
    high       REAL NOT NULL,
    low        REAL NOT NULL,
    close      REAL NOT NULL,
    volume     INTEGER NOT NULL,
    PRIMARY KEY (symbol, date)
);

CREATE TABLE adjustment_mismatches (
    symbol            TEXT NOT NULL REFERENCES instruments (symbol),
    change_date       TEXT NOT NULL,
    kind              TEXT NOT NULL CHECK (kind IN ('missing_day', 'price_mismatch', 'inferred')),
    own_factor        REAL,
    source_factor     REAL,
    affected_sessions INTEGER NOT NULL CHECK (affected_sessions >= 0),
    explanation       TEXT,
    PRIMARY KEY (symbol, change_date, kind)
);

-- Không có khóa ngoại cho `symbol`: chỉ số (VNINDEX) cũng có vấn đề chất lượng.
CREATE TABLE data_quality_issues (
    issue_id INTEGER PRIMARY KEY,
    run_id   TEXT NOT NULL,
    symbol   TEXT NOT NULL,
    date     TEXT NOT NULL,
    rule     TEXT NOT NULL,
    severity TEXT NOT NULL CHECK (severity IN ('ERROR', 'WARN', 'INFO')),
    value    TEXT,
    message  TEXT NOT NULL,
    UNIQUE (run_id, symbol, date, rule)
);
