-- Dữ liệu giá (data-model.md, mục “Dữ liệu giá”). Giá tính bằng đồng, chỉ số bằng điểm.
-- Ngày dạng YYYY-MM-DD, thời điểm dạng ISO-8601 có múi giờ.

CREATE TABLE raw_files (
    file_id    TEXT PRIMARY KEY,
    source     TEXT NOT NULL,
    dataset    TEXT NOT NULL CHECK (dataset IN ('raw', 'adjusted', 'index')),
    file_date  TEXT NOT NULL,
    sha256     TEXT NOT NULL CHECK (length(sha256) = 64),
    path       TEXT NOT NULL,
    size_bytes INTEGER NOT NULL,
    fetched_at TEXT NOT NULL,
    origin     TEXT NOT NULL CHECK (origin IN ('download', 'manual')),
    UNIQUE (source, dataset, sha256)
);

CREATE TABLE instruments (
    symbol         TEXT PRIMARY KEY,
    exchange       TEXT NOT NULL,
    name           TEXT NOT NULL DEFAULT '',
    sector         TEXT NOT NULL,
    is_vn30        INTEGER NOT NULL CHECK (is_vn30 IN (0, 1)),
    suspended_from TEXT,
    status         TEXT NOT NULL CHECK (status IN ('active', 'suspended')),
    CHECK ((status = 'suspended') = (suspended_from IS NOT NULL))
);

CREATE TABLE daily_bars (
    symbol      TEXT NOT NULL REFERENCES instruments (symbol),
    date        TEXT NOT NULL,
    open        REAL NOT NULL,
    high        REAL NOT NULL,
    low         REAL NOT NULL,
    close       REAL NOT NULL,
    volume      INTEGER NOT NULL,
    derived     INTEGER NOT NULL CHECK (derived IN (0, 1)),
    file_id     TEXT NOT NULL REFERENCES raw_files (file_id),
    ingested_at TEXT NOT NULL,
    PRIMARY KEY (symbol, date)
);

CREATE TABLE daily_bars_history (
    history_id          INTEGER PRIMARY KEY,
    symbol              TEXT NOT NULL,
    date                TEXT NOT NULL,
    open                REAL NOT NULL,
    high                REAL NOT NULL,
    low                 REAL NOT NULL,
    close               REAL NOT NULL,
    volume              INTEGER NOT NULL,
    derived             INTEGER NOT NULL CHECK (derived IN (0, 1)),
    file_id             TEXT NOT NULL REFERENCES raw_files (file_id),
    ingested_at         TEXT NOT NULL,
    replaced_at         TEXT NOT NULL,
    replaced_by_file_id TEXT NOT NULL REFERENCES raw_files (file_id),
    reason              TEXT NOT NULL
        CHECK (reason IN ('source_revision', 'derived_replaced', 'derived_recomputed'))
);

CREATE INDEX daily_bars_history_by_symbol ON daily_bars_history (symbol, date);

CREATE TABLE source_adjusted_bars (
    symbol  TEXT NOT NULL REFERENCES instruments (symbol),
    date    TEXT NOT NULL,
    source  TEXT NOT NULL,
    open    REAL NOT NULL,
    high    REAL NOT NULL,
    low     REAL NOT NULL,
    close   REAL NOT NULL,
    volume  INTEGER NOT NULL,
    file_id TEXT NOT NULL REFERENCES raw_files (file_id),
    PRIMARY KEY (symbol, date, source)
);

CREATE TABLE index_bars (
    index_code TEXT NOT NULL,
    date       TEXT NOT NULL,
    open       REAL NOT NULL,
    high       REAL NOT NULL,
    low        REAL NOT NULL,
    close      REAL NOT NULL,
    volume     INTEGER NOT NULL,
    file_id    TEXT NOT NULL REFERENCES raw_files (file_id),
    PRIMARY KEY (index_code, date)
);
