# Kịch bản Demo (3-5 phút) - Safe AI Coding Assistant Pipeline

Trình diễn pipeline qua **3 tình huống bắt buộc (`safe` / `redacted` / `blocked`)** và một tình huống `review` bổ sung, chỉ bằng một lệnh.

---

## 1. Chuẩn bị trước khi demo (30 giây)

Mở terminal tại thư mục gốc `safe-ai-pipeline/`:

```bash
uv sync
uv run pytest -q
```

- Xác nhận toàn bộ test (`guard`, `redact`, `audit`, `prompt`, `runner`, `api`, `validator`, `qa`, `pipeline`) đều **passed**.
- Nếu demo bằng LLM API: `cp llm_config.example.toml llm_config.toml`, đặt `GROQ_API=...` trong `.env`, chạy `uv run safe-ai-pipeline models` để kiểm cấu hình và key.

---

## 2. Lệnh chạy demo (1 lệnh cho cả 4 tình huống)

- **LLM API (các model trong `llm_config.toml`):**
  ```bash
  uv run safe-ai-pipeline demo
  ```
- **Offline (model giả, nhanh, ổn định khi thuyết trình), báo cáo ghi vào `reports/mock/` để không ghi đè bằng chứng thật:**
  ```bash
  uv run safe-ai-pipeline demo --mock
  ```
  Chưa có key thì lệnh đầu tự chạy chế độ này và in thông báo.
- **Before/after của Prompt Library (tùy chọn, nếu còn thời gian):**
  ```bash
  uv run safe-ai-pipeline compare
  ```

Mỗi tình huống in theo bước: `[1] Input Guard`, `[2] Redact`, `[3-4] Prompt`, `[5-7] Model, JSON Schema, QA` (mỗi model một dòng: thời gian, JSON, số ca QA đúng, quyết định), `[8] Audit`. Cuối cùng là bảng tổng hợp ACCEPT / FIX / REJECT theo model và danh sách báo cáo.

---

## 3. Lịch trình trình bày (3-5 phút)

### Phút 0:00-0:45 | Bài toán và kiến trúc
- Mục tiêu: cổng kiểm soát an toàn cho yêu cầu coding (`generate`, `debug`, `review`) trên bài toán **tính chiết khấu** (bậc 0/5/10/15%, ngày lễ `+5%` khi đơn `>= 1tr`, trần `18%`, làm tròn xuống, số âm báo lỗi).
- Luồng 8 bước: `Input Guard` -> `Classify & Redact` -> `Prompt Builder/Library` -> `Model Runner (>= 2 models)` -> `JSON Validator (retry)` -> `QA/QC Gate` -> `Audit Log`.

### Phút 0:45-1:45 | Tình huống 1: `SAFE` (`samples/safe_discount.txt`, task `generate`)
- **Đầu vào:** yêu cầu viết hàm `calculate_discount`, không có dữ liệu nhạy cảm.
- **Trên terminal:**
  1. `[1] Input Guard  OK, 70/2000 token`
  2. `[2] Redact  SAFE, không có dữ liệu nhạy cảm`: giữ nguyên nội dung sang prompt.
  3. `[3-4] Prompt  generate v1.0`: template Role/Context/Task.
  4. `[5-7]`: mỗi model một dòng, JSON hợp lệ theo schema, QA chạy 12 ca của oracle, quyết định `ACCEPT` / `FIX` / `REJECT`.
  5. `[8] Audit`: mỗi lần chạy ghi một bản ghi vào `reports/audit_log.jsonl`.

### Phút 1:45-2:45 | Tình huống 2: `REDACTED` (`samples/requests/debug_discount_redacted.txt`, task `debug`)
- **Đầu vào:** hàm chiết khấu có lỗi, kèm email giả (`dev.mock@example.com`) và key giả (`FAKE_API_KEY_DEMO_42`).
- **Trên terminal:**
  1. `[2] Redact  REDACTED: đã che email x1, api_key x1`: thay bằng `[EMAIL_REDACTED]`, `[API_KEY_REDACTED]`.
  2. Chỉ `sanitized_text` đi vào `prompt` và `runner` (test `test_redacted_input_reaches_models_only_as_sanitized_text` kiểm điều này).
  3. `audit` ghi `findings` (loại và số lượng) nhưng **không lưu** văn bản gốc hay giá trị secret.

### Phút 2:45-3:15 | Tình huống 3: `BLOCKED` (`samples/blocked_secret.txt`)
- **Đầu vào:** nhãn `CONFIDENTIAL`, DB URI có credentials giả, header `-----BEGIN RSA PRIVATE KEY-----`.
- **Trên terminal:** `[2] Redact  BLOCKED: private_key x1, db_connection_uri x1, confidential_marker x1` rồi `Dừng pipeline, không gọi model. Đã ghi audit.` Pipeline dừng, **0 lần gọi LLM**, audit vẫn ghi sự kiện `BLOCKED`.

### Phút 3:15-3:45 | Tình huống 4: `review` (`samples/requests/review_discount.txt`)
- Hàm có 2 lỗi ẩn (cộng 5% ngày lễ cho cả đơn dưới 1tr, không báo lỗi số âm). Model phải nêu lỗi trong `issues` và trả code đã chỉnh; QA chạy lại 12 ca trên code đó.

### Phút 3:45-4:45 | Bằng chứng trong `reports/` và tổng kết
- Các tệp **do pipeline tự sinh**:
  - `reports/model_comparison.md`: so sánh model (JSON đúng lần đầu, ACCEPT/FIX/REJECT, ca QA đúng, thời gian).
  - `reports/qa_report.md`: Syntax/Logic và quyết định cho 100% lần chạy.
  - `reports/json_validation_report.md`: 4 nhóm lỗi `syntax`, `missing_field`, `enum`, `length` trên tệp mẫu và lỗi thật của model.
  - `reports/prompt_before_after.md`: v0.1 và v1.0 trên cùng đầu vào.
  - `reports/redaction_report.json` (`10/10` mẫu S4), `reports/audit_log.jsonl`, `reports/audit_summary.json`.
  - `reports/test_report.md`: kết quả bộ test, sinh bởi `uv run pytest --write-report`.
- Hỏi đáp.
