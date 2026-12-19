# Stock Analysis Constitution

Tài liệu này nêu các nguyên tắc mà mọi spec, plan, task và mã nguồn của dự án phải tuân theo.
Yêu cầu chi tiết nằm ở [requirements.md](../../docs/requirements.md) và
[features.md](../../docs/features.md).

Cách đọc mức độ bắt buộc:

- **PHẢI** / **KHÔNG ĐƯỢC**: bắt buộc. Vi phạm thì không được merge.
- **NÊN**: làm theo mặc định. Muốn làm khác thì ghi lý do trong `plan.md`.

## Core Principles

### I. Đúng thời điểm (point-in-time) – KHÔNG THƯƠNG LƯỢNG

Khi tính toán cho ngày *t*, hệ thống chỉ được dùng thông tin đã biết tại ngày *t*.

- Chỉ báo, Analyzer, Aggregator và backtest KHÔNG ĐƯỢC đọc dữ liệu sau *t*.
- Mức giá tuyệt đối tại *t* (hỗ trợ, kháng cự, trần, sàn) PHẢI chỉ dùng sự kiện doanh nghiệp có
  ngày giao dịch không hưởng quyền ≤ *t*.
- Khi học trọng số hoặc huấn luyện mô hình, chỉ được dùng nhãn đã biết tại mốc học. Ví dụ: nhãn
  h20 của ngày *d* chỉ biết sau *d* + 20 phiên.
- Dữ liệu cơ bản PHẢI tính theo ngày công bố, không theo ngày kết thúc quý.

**Lý do:** Chỉ một chỗ nhìn trước tương lai là đủ làm backtest đẹp giả, và lỗi này không làm chương
trình báo lỗi nên rất khó thấy.

### II. Test trước, code sau – KHÔNG THƯƠNG LƯỢNG

- Với mọi logic mới, PHẢI viết test trước, chạy để thấy test thất bại đúng lý do, rồi mới viết code
  cho test đạt.
- Mỗi tiêu chí chấp nhận PHẢI có ít nhất một test tự động. Nếu không tự động được, ghi rõ bước kiểm
  tra thủ công.
- Trong `tasks.md`, task viết test PHẢI đứng trước task viết code tương ứng.
- Khi sửa lỗi, PHẢI có test tái hiện lỗi trước khi sửa.
- KHÔNG ĐƯỢC xóa, bỏ qua hoặc nới lỏng test chỉ để kết quả xanh. Test sai thì sửa và ghi lý do trong
  commit.

Ngoại lệ: script thử nghiệm trong `scripts/spike/` và thay đổi chỉ liên quan đến tài liệu. Mã
spike KHÔNG ĐƯỢC dùng lại trong sản phẩm nếu chưa có test.

**Lý do:** Sai số trong tính toán tài chính thường cho ra con số trông vẫn hợp lý. Viết kết quả mong
đợi trước giúp test không chỉ lặp lại những gì code đang làm.

### III. Kiểm thử theo loại thành phần

Mỗi loại thành phần PHẢI có tối thiểu các test sau:

| Thành phần | Test bắt buộc |
|---|---|
| Chỉ báo | So với giá trị tham chiếu; không trả giá trị khi chưa đủ dữ liệu; chống nhìn trước tương lai |
| Analyzer | Chống nhìn trước tương lai; chạy lại cho cùng kết quả; đầu ra đúng schema; không truy cập mạng |
| Aggregator, hàm sinh nhãn, chỉ số đánh giá | So với ví dụ tính tay |
| Adapter (nguồn dữ liệu, lưu trữ) | Contract test: bộ test chung cho mọi adapter cùng loại, chạy trên dữ liệu mẫu đã lưu |
| Tính mức giá tuyệt đối | Thêm một sự kiện doanh nghiệp sau *t* không làm đổi kết quả tại *t* |
| Học trọng số, hiệu chỉnh xác suất, mô hình ML | Không dùng nhãn chưa biết tại mốc học |
| Lệnh CLI và pipeline | Test tích hợp với cơ sở dữ liệu tạm; lỗi ở một mã không làm hỏng mã khác; chạy lại không tạo dữ liệu trùng |

Quy tắc chung:

- Test chống nhìn trước tương lai PHẢI so kết quả tại *t* trên dữ liệu đầy đủ với kết quả trên dữ
  liệu cắt tại *t*. Test này PHẢI tự áp dụng cho mọi chỉ báo và Analyzer đã đăng ký.
- Giá trị tham chiếu PHẢI đến từ nguồn độc lập (tính tay hoặc thư viện khác), KHÔNG ĐƯỢC chép từ
  đầu ra của chính code đang kiểm.
- Analyzer, Aggregator và hàm sinh nhãn PHẢI có golden test: so đầu ra trên dữ liệu mẫu với bản đã
  lưu. Đầu ra đổi thì PHẢI tăng version của thành phần đó.
- Test KHÔNG ĐƯỢC gọi mạng thật hay phụ thuộc giờ hệ thống. Dùng dữ liệu mẫu, đồng hồ giả và seed cố
  định.
- Test lúc đạt lúc không được coi là lỗi và PHẢI được sửa.
- Độ phủ test của lõi PHẢI ≥ 80%. Đây là mức sàn, không thay cho các test trong bảng trên.

**Lý do:** Mỗi loại thành phần hỏng theo một cách riêng. Một con số độ phủ chung không cho biết các
rủi ro đó đã được kiểm hay chưa.

### IV. Chất lượng mã

- Mọi thay đổi PHẢI đạt định dạng, lint, kiểm tra kiểu và toàn bộ test trước khi merge. Công cụ hiện
  dùng: `ruff`, `mypy` (chế độ strict cho lõi), `pytest`.
- Tắt một cảnh báo của công cụ PHẢI kèm lý do ngay tại dòng đó.
- Port và lớp công khai PHẢI có docstring.
- Tham số nghiệp vụ và quy tắc thị trường (biên độ, lô, phí, thuế, ngày nghỉ) PHẢI nằm trong cấu
  hình được kiểm tra khi khởi động, KHÔNG ĐƯỢC viết cứng trong code.
- Lỗi PHẢI được báo rõ ràng kèm ngữ cảnh (mã, ngày, bước). KHÔNG ĐƯỢC nuốt lỗi hoặc âm thầm thay dữ
  liệu thiếu bằng giá trị đoán.
- NÊN chọn giải pháp đơn giản nhất đáp ứng yêu cầu của phase hiện tại. Phần phức tạp hơn PHẢI được
  giải thích trong mục Complexity Tracking của `plan.md`.

**Lý do:** Dự án do một người vận hành. Mã nhất quán và lỗi hiện rõ giúp sửa nhanh khi pipeline hỏng.

### V. Bằng chứng trung thực và tái lập được

- Cùng dữ liệu, cấu hình, phiên bản code và seed PHẢI cho cùng kết quả.
- Dự báo đã lưu KHÔNG ĐƯỢC sửa hay ghi đè. Mỗi dự báo PHẢI truy ngược được về dữ liệu, cấu hình và
  phiên bản code đã tạo ra nó.
- Chỉ số chất lượng dự báo PHẢI đi kèm baseline, khoảng tin cậy và số mẫu hiệu dụng (số mẫu thực sự
  độc lập).
- Tập holdout (phần dữ liệu cuối được khóa lại để kiểm tra) KHÔNG ĐƯỢC dùng để chỉnh tham số. Mỗi
  lần dùng PHẢI được ghi nhận và nêu trong báo cáo.
- Mọi backtest PHẢI gắn với một thí nghiệm trong sổ thí nghiệm, kể cả chạy thăm dò. Muốn dùng kết
  quả làm bằng chứng cải tiến thì giả thuyết và tiêu chí thành công PHẢI được đăng ký trước khi
  chạy.
- Thay đổi cấu trúc mô hình trên production PHẢI có bằng chứng và được người duyệt. Hệ thống KHÔNG
  ĐƯỢC tự thay đổi.
- “Không tìm thấy lợi thế dự báo” là kết luận hợp lệ và PHẢI được báo cáo đúng như vậy.

**Lý do:** Dữ liệu ít, các mã tương quan cao và thị trường nhiễu lớn. Thử đủ nhiều lần thì luôn tìm
được một kết quả đẹp do may mắn.

### VI. Lõi độc lập, mở rộng bằng plugin

- Lõi chỉ định nghĩa giao diện (port). Mọi thứ bên ngoài như nguồn dữ liệu, cơ sở dữ liệu, kênh gửi
  PHẢI nằm sau adapter.
- Lõi KHÔNG ĐƯỢC import adapter. Quy tắc này PHẢI được kiểm bằng test tự động.
- Thêm một nguồn dữ liệu hoặc Analyzer mới PHẢI chỉ cần một module và một đoạn cấu hình, không sửa
  lõi.
- Analyzer PHẢI là hàm thuần: không gọi mạng, không dùng trạng thái toàn cục, không gọi Analyzer
  khác.

**Lý do:** Nguồn dữ liệu miễn phí có thể đổi hoặc biến mất bất cứ lúc nào. Ranh giới rõ giúp thay
nguồn mà không viết lại hệ thống, và giúp từng phần dễ kiểm thử.

## Ràng buộc về dữ liệu, bảo mật và đầu ra

- **Dữ liệu thô:** PHẢI lưu nguyên bản trước khi xử lý và KHÔNG ĐƯỢC ghi đè.
- **Cổng chất lượng dữ liệu:** Dữ liệu PHẢI qua kiểm tra chất lượng trước khi phân tích. Mã không đạt
  bị bỏ qua kèm lý do hiển thị được.
- **Điều khoản nguồn dữ liệu:** PHẢI tuân thủ giới hạn tần suất và điều khoản sử dụng của từng nguồn.
- **Ghi dữ liệu an toàn:** Lần chạy bị lỗi hoặc bị ngắt KHÔNG ĐƯỢC làm hỏng dữ liệu cũ.
- **Bí mật:** Mật khẩu, khóa API và token KHÔNG ĐƯỢC có trong mã nguồn, cấu hình được commit, log hay
  tài liệu.
- **Phụ thuộc:** Phiên bản thư viện PHẢI được cố định bằng lockfile và lockfile được commit.
- **Tuyên bố miễn trừ:** Mọi báo cáo, trang dashboard và kênh gửi PHẢI có tuyên bố miễn trừ song ngữ
  Việt – Anh. Thiếu tuyên bố là lỗi kiểm thử.
- **Phát hành:** Kết quả chỉ dùng cá nhân cho tới khi đạt đủ điều kiện `FR-807`.

## Quy trình phát triển và cổng chất lượng

Mỗi tính năng đi theo thứ tự: spec → plan → tasks → code. Mỗi bước có một cổng:

| Cổng | Điều kiện qua cổng |
|---|---|
| Spec | Mọi yêu cầu kiểm chứng được; có dẫn mã yêu cầu gốc (ví dụ `FR-602`) |
| Plan | Mục Constitution Check đạt ở hai lần: trước khi nghiên cứu và sau khi thiết kế |
| Tasks | Task test đứng trước task code; mỗi tiêu chí chấp nhận có task tương ứng |
| Merge | Đạt toàn bộ kiểm tra tự động ở nguyên tắc IV; đạt Definition of Done trong `features.md` mục 0.3 |
| Chuyển phase | Đạt tiêu chí nghiệm thu trong `requirements.md` mục 12.1 |

- Kiểm tra trên máy và trên CI PHẢI dùng cùng một lệnh, để kết quả giống nhau.
- Báo cáo kết quả PHẢI đúng thực tế: test thất bại hoặc bước bị bỏ qua phải được nêu rõ.
- Tài liệu liên quan PHẢI được cập nhật cùng thay đổi và theo quy tắc viết trong
  [CLAUDE.md](../../CLAUDE.md).

## Governance

**Thứ tự ưu tiên.** Khi tài liệu mâu thuẫn, áp dụng theo thứ tự: constitution → `requirements.md` →
`features.md` → spec, plan và tasks của từng tính năng. Tài liệu cấp thấp hơn phải được sửa cho khớp.

**Ngoại lệ.** Ngoại lệ PHẢI được ghi trong mục Complexity Tracking của `plan.md`, gồm lý do, phương án
tuân thủ đã cân nhắc và cách khắc phục. Chủ dự án duyệt ngoại lệ. Nguyên tắc I và II không có ngoại
lệ ngoài những gì đã ghi trong chính nguyên tắc đó; muốn khác thì phải sửa constitution.

**Sửa đổi.** Mỗi lần sửa constitution gồm các bước:

1. Nêu nội dung thay đổi, lý do và ảnh hưởng tới các spec đang làm.
2. Chủ dự án duyệt.
3. Tăng version, cập nhật ngày sửa và commit riêng.
4. Nếu thay đổi làm code hoặc spec hiện có không còn tuân thủ, ghi kế hoạch chuyển đổi.

**Cách đánh version.** Dùng dạng MAJOR.MINOR.PATCH:

- MAJOR: xóa nguyên tắc, hoặc đổi nguyên tắc theo cách không tương thích với bản cũ.
- MINOR: thêm nguyên tắc hoặc mục mới, hoặc mở rộng đáng kể nội dung.
- PATCH: sửa câu chữ, làm rõ nghĩa, không đổi quy tắc.

**Kiểm tra tuân thủ.** Mỗi lần review plan, tasks và code PHẢI đối chiếu với constitution. Vi phạm
không có ngoại lệ được duyệt là lỗi nghiêm trọng và chặn merge. Ở mỗi cổng chuyển phase, chủ dự án
xem lại constitution để bỏ quy tắc không còn phù hợp và bổ sung quy tắc còn thiếu.

**Version**: 1.0.0 | **Ratified**: 2026-12-19 | **Last Amended**: 2026-12-19
