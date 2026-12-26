-- Chế độ thị trường của dự báo (spec 003, US3). Trống khi cách tổng hợp không dùng chế độ, nên mọi
-- dòng cũ để trống là đúng.

-- `f.*` của view được chốt lúc tạo view, nên phải tạo lại view để có cột mới.
DROP VIEW scoring_outcomes;
DROP VIEW scoring_forecasts;

ALTER TABLE forecasts ADD COLUMN regime TEXT
    CHECK (regime IS NULL OR regime IN ('trending_up', 'trending_down', 'ranging', 'high_vol'));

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

CREATE VIEW scoring_outcomes AS
SELECT o.*
FROM current_outcomes o
JOIN scoring_forecasts f ON f.forecast_id = o.forecast_id
WHERE o.status = 'ok';
