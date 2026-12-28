# Nhật ký Peer Review chéo - Safe AI Coding Assistant Pipeline

Tài liệu ghi nhận 3 vòng review chéo giữa 2 thành viên nhóm (Trần Ngọc Hùng - `hung` trên Windows và Vi Phúc Thịnh - `thinh` trên Linux) trong quá trình xây dựng và tích hợp pipeline.

---

## Tổng quan 3 vòng Peer Review

| Vòng | Người review | Nhánh & Commit được review | Số mục phát hiện | Commit sửa | Commit merge `main` | Kết quả test sau sửa |
| :---: | :--- | :--- | :---: | :---: | :---: | :--- |
| 1 | `thinh` | `feat/security-audit` (`6d9402e`) | 4 | `8750a3d` | `624426e` | `12/12 passed` (Windows & Linux) |
| 2 | `thinh` | `main` (`624426e`, khi ghép CLI) | 1 | `09bf224` | `984cb46` | `13/13 passed` (Windows & Linux) |
| 3 | `hung` | `feat/prompt-runner-qa` (`9d31461`) | 3 | `e052340` | `a36e4c4` | `73/73 passed` tại `347f825` & `c4b10de`; `74/74 passed` trên `main` (`a36e4c4`) |

---

## Chi tiết từng vòng review

### Vòng 1: `thinh` review `feat/security-audit` (`6d9402e`)
- Phạm vi: các module `guard`, `redact`, `audit`, 10 mẫu mock S4 và bộ test ban đầu (`9/9 passed`).
- 4 mục phát hiện:
  1. Một số secret phổ biến lọt qua với trạng thái `SAFE`:
     - JSON dạng `{"password": "hunter2xyz"}` (có dấu `"` trước `:`).
     - Biến môi trường dạng `DB_PASSWORD=hunter2xyz` (có tiền tố và dấu `_`).
     - `API_KEY=abcd1234efgh5678ijkl` và `api_key = 'abcd1234efgh5678ijkl'` (giá trị không có tiền tố `sk-`, `ghp_` hay `FAKE_API_KEY_`).
     - Số thẻ thanh toán viết liền `4111111111111111` (không có dấu gạch hoặc khoảng trắng).
  2. Báo nhầm (false positive): chuỗi số thập phân `"ty le 0.123456789"` bị che nhầm thành `[PHONE_REDACTED]`.
  3. Rò secret trong giá trị chuỗi của `audit`: `record_audit({"qa": {"failures": ["leak sk-abcdefgh12345678"]}})` ghi nguyên chuỗi `sk-...` vì mới chỉ lọc theo tên khóa.
  4. Lỗi khóa không phải chuỗi: `record_audit({1: "x"})` gây `AttributeError` khi gọi `k.lower()`.
- Khắc phục (`8750a3d`, merge `624426e`):
  - Cập nhật regex bắt mật khẩu/API key dạng JSON và env, bổ sung kiểm tra dãy số thẻ viết liền.
  - Thu hẹp regex SĐT Việt Nam (`0[3-9]...` / `+84[3-9]...`), loại bỏ báo nhầm số thập phân.
  - Cho giá trị chuỗi trong `record_audit` đi qua `classify_and_redact`, ép khóa về `str(k)`.
  - Bổ sung unit test bao phủ cả 4 mục.
- Kết quả sau sửa: `uv run pytest -v` đạt `12/12 passed` (`0.29s`).

---

### Vòng 2: `thinh` phát hiện lỗi `audit` khi ghép CLI (`main` `624426e`)
- Phạm vi: tích hợp `redact` -> `audit` cho kịch bản `BLOCKED`.
- 1 mục phát hiện:
  - Hàm `_sanitize_value` trong `audit` chạy lại `classify_and_redact` lên cả `redaction.blocked_reasons` do chính `redact` tạo ra. Chuỗi `"Detected confidential document marker"` khớp từ khóa `confidential` nên bị thay thành `"[BLOCKED_CONTENT_REDACTED]"` trong `audit_log.jsonl`.
- Khắc phục (`fix/audit-blocked-reasons` `09bf224`, merge `984cb46`):
  - Bỏ qua bước redact lại cho 2 trường metadata `blocked_reasons` và `findings` trong `_sanitize_value`.
  - Thêm test hồi quy `test_record_audit_preserves_redaction_blocked_reasons`.
- Kết quả sau sửa: `uv run pytest -v` đạt `13/13 passed` (`0.24s`).

---

### Vòng 3: `hung` review `feat/prompt-runner-qa` (`9d31461`)
- Phạm vi: các module `prompt`, `runner` (`api.py`), `validator`, `qa` (`check_code_safety`, `run_cases`), luồng `BLOCKED` trong `pipeline.py` và kiểm thử chéo hệ điều hành trên Windows (ổ `E:`).
- Kết quả chạy trước khi sửa: `64/66 passed, 2 failed` trên Windows.
- 3 mục phát hiện:
  1. Lỗi tương thích Windows khác ổ đĩa (fail 2 test CLI): hàm `relpath` trong `__init__.py` (tại `9d31461`) gây `ValueError: path is on mount 'C:', start on mount 'E:'` khi `tmp_path` nằm trên ổ `C:` còn repo ở ổ `E:`.
  2. Bảo mật và chống crash trong `qa/__init__.py`:
     - `check_code_safety` chỉ kiểm `ast.Call` với `ast.Name` nên có thể bị lách bằng gán alias (`f = open; f('x')` hoặc `g = __import__`).
     - `run_cases` có thể crash `IndexError`/`JSONDecodeError` thay vì trả `REJECT` nếu code của model thoát sớm (`raise SystemExit(0)` khiến stdout rỗng).
  3. Tổng hợp `latency_ms` trong `pipeline.py`: công thức cộng chỉ tính lần gọi đầu và cuối nếu `max_retries > 1`.
- Khắc phục (`e052340`, thêm `28b7c79` tách `reports/mock/`, merge `a36e4c4`):
  - Bọc `os.path.relpath` với fallback sang đường dẫn đầy đủ khi khác ổ đĩa.
  - Chặn mọi tham chiếu `ast.Name` tới builtin cấm và tên dunder (trừ `__name__`), xử lý thoát sớm thành `REJECT`, và bổ sung `SYSTEMROOT` cho subprocess trên Windows.
  - Cộng tổng `latency_ms` qua mọi lần retry kèm unit test với `max_retries=2`.
- Kết quả sau sửa:
  - Tại `347f825` và `c4b10de`: `73/73 passed` trên cả Windows (`16.93s`) và Linux.
  - Sau khi merge `main` (`a36e4c4`, kèm `28b7c79`): `74/74 passed` trên cả Windows (`16.25s`) và Linux.
