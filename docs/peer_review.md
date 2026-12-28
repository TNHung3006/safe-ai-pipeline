# Nhật ký Peer Review chéo — Safe AI Coding Assistant Pipeline

Tài liệu ghi nhận **3 vòng review chéo** thực tế giữa 2 thành viên nhóm (**Trần Ngọc Hùng (`hung`)** trên Windows và **Vi Phúc Thịnh (`thinh`)** trên Linux) trong quá trình xây dựng và tích hợp pipeline.

---

## Tổng quan 3 vòng Peer Review

| Vòng | Người review | Nhánh & Commit được review | Số mục phát hiện | Commit sửa | Commit merge `main` | Kết quả test sau sửa |
| :---: | :--- | :--- | :---: | :---: | :---: | :--- |
| **1** | `thinh` | `feat/security-audit` (`d7c410d`) | 4 | `4690953` | `c5f1b11` | `12/12 passed` (Windows & Linux) |
| **2** | `thinh` | `main` (`c5f1b11`) — phát hiện khi ghép CLI | 1 | `adba2a9` | `6143e46` | `13/13 passed` (Windows & Linux) |
| **3** | `hung` | `feat/prompt-runner-qa` (`6094a59`) | 3 | `0df2e92` | `66666e3` | `73/73 passed` tại `9980588` & `5c6d71a`; `74/74 passed` trên `main` (`66666e3`) |

---

## Chi tiết từng vòng review

### Vòng 1 — `thinh` review `feat/security-audit` (`d7c410d`)
- **Phạm vi:** Các module `guard`, `redact`, `audit`, 10 mẫu mock S4 và bộ test ban đầu (`9/9 passed`).
- **4 mục phát hiện:**
  1. **Secret phổ biến lọt qua với trạng thái `SAFE`:**
     - JSON dạng `{"password": "hunter2xyz"}` (có dấu `"` trước `:`).
     - Biến môi trường dạng `DB_PASSWORD=hunter2xyz` (có tiền tố trước `PASSWORD` và dấu `_`).
     - `API_KEY=abcd1234efgh5678ijkl` và `api_key = 'abcd1234efgh5678ijkl'` (giá trị không có tiền tố `sk-`/`ghp_`/`FAKE_API_KEY_`).
     - Số thẻ thanh toán viết liền `4111111111111111` (không có dấu gạch hoặc khoảng trắng).
  2. **Báo nhầm (false positive):** Chuỗi số thập phân `"ty le 0.123456789"` bị che nhầm thành `[PHONE_REDACTED]`.
  3. **Rò secret trong giá trị chuỗi của `audit`:** `record_audit({"qa": {"failures": ["leak sk-abcdefgh12345678"]}})` ghi nguyên chuỗi `sk-...` vì mới chỉ lọc theo tên khóa.
  4. **Lỗi khóa không phải chuỗi:** `record_audit({1: "x"})` gây `AttributeError` khi gọi `k.lower()`.
- **Khắc phục (`4690953` → merge `c5f1b11`):**
  - Cập nhật regex bắt mật khẩu/API key dạng JSON & env, bổ sung `\b\d{13,19}\b` cho số thẻ viết liền.
  - Thu hẹp regex SĐT Việt Nam (`0[3-9]...` / `+84[3-9]...`), loại bỏ báo nhầm số thập phân.
  - Cho toàn bộ giá trị chuỗi trong `record_audit` đi qua `classify_and_redact`, ép khóa về `str(k)`.
  - Bổ sung unit test bao phủ toàn bộ 4 mục.
- **Kết quả sau sửa:** `uv run pytest -v` → **`12/12 passed`** (`0.29s`).

---

### Vòng 2 — `thinh` phát hiện lỗi `audit` khi ghép CLI (`main` `c5f1b11`)
- **Phạm vi:** Tích hợp `redact` → `audit` cho kịch bản `BLOCKED`.
- **1 mục phát hiện:**
  - Hàm `_sanitize_value` trong `audit` chạy lại `classify_and_redact` lên cả `redaction.blocked_reasons` do chính `redact` tạo ra. Chuỗi `"Detected confidential document marker"` khớp từ khóa `confidential` nên bị thay thành `"[BLOCKED_CONTENT_REDACTED]"` trong `audit_log.jsonl`.
- **Khắc phục (`fix/audit-blocked-reasons` `adba2a9` → merge `6143e46`):**
  - Bỏ qua bước redact lại cho 2 trường metadata an toàn `blocked_reasons` và `findings` trong `_sanitize_value`.
  - Thêm test hồi quy `test_record_audit_preserves_redaction_blocked_reasons`.
- **Kết quả sau sửa:** `uv run pytest -v` → **`13/13 passed`** (`0.24s`).

---

### Vòng 3 — `hung` review `feat/prompt-runner-qa` (`6094a59`)
- **Phạm vi:** Các module `prompt`, `runner` (`api.py`), `validator`, `qa` (`check_code_safety`, `run_cases`), luồng `BLOCKED` trong `pipeline.py` và kiểm thử chéo hệ điều hành trên Windows (ổ `E:`).
- **Kết quả chạy trước khi sửa:** `64/66 passed, 2 failed` trên Windows.
- **3 mục phát hiện:**
  1. **Lỗi tương thích Windows khác ổ đĩa (fail 2 test CLI):** `src/safe_ai_pipeline/__init__.py:101` gọi `os.path.relpath(path)` gây `ValueError: path is on mount 'C:', start on mount 'E:'` khi `tmp_path` nằm trên ổ `C:` còn repo ở ổ `E:`.
  2. **Bảo mật & chống crash trong `qa/__init__.py`:**
     - `check_code_safety` chỉ kiểm `ast.Call` với `ast.Name` nên có thể bị lách bằng gán alias (`f = open; f('x')` hoặc `g = __import__`).
     - `run_cases` có thể crash `IndexError`/`JSONDecodeError` thay vì trả `REJECT` nếu code của model thoát sớm (`raise SystemExit(0)` khiến stdout rỗng).
  3. **Tổng hợp `latency_ms` trong `pipeline.py`:** Công thức cộng chỉ tính lần gọi đầu và cuối nếu `max_retries > 1`.
- **Khắc phục (`0df2e92`, thêm `035922a` tách `reports/mock/` → merge `66666e3`):**
  - Bọc `os.path.relpath` với fallback sang đường dẫn đầy đủ khi khác ổ đĩa.
  - Chặn mọi tham chiếu `ast.Name` tới builtin cấm và tên dunder (trừ `__name__`), xử lý thoát sớm thành `REJECT`, và bổ sung `SYSTEMROOT` cho subprocess trên Windows.
  - Cộng tổng `latency_ms` qua mọi lần retry kèm unit test với `max_retries=2`.
- **Kết quả sau sửa:**
  - Tại `9980588` và `5c6d71a`: **`73/73 passed`** trên cả Windows (`16.93s`) và Linux.
  - Sau khi merge `main` (`66666e3`, kèm commit `035922a` tách `reports/mock/`): **`74/74 passed`** trên cả Windows (`16.25s`) và Linux.
