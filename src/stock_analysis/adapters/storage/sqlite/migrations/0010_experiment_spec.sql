-- Cấu trúc mô hình đăng ký cùng thí nghiệm (FR-030). Thí nghiệm cũ để trống nên không bị kiểm.
ALTER TABLE experiments ADD COLUMN registered_spec TEXT;

CREATE TRIGGER experiments_keep_registered_spec
BEFORE UPDATE ON experiments
WHEN NEW.registered_spec IS NOT OLD.registered_spec
BEGIN SELECT RAISE(ABORT, 'Cấu trúc đã đăng ký không được sửa'); END;
