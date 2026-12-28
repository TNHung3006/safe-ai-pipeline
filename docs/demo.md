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
- Nếu demo bằng LLM API: `cp llm_config.example.toml llm_config.toml`, đặt `GROQ_API=...` trong `.env`, chạy `uv run safe-ai-pipeline api-models groq` để thử kết nối.

---

## 2. Lệnh chạy demo (1 lệnh cho cả 4 tình huống)

- **Offline (model mock, nhanh, ổn định khi thuyết trình), báo cáo ghi vào `reports/mock/` để không ghi đè bằng chứng thật:**
  ```bash
  uv run safe-ai-pipeline demo
  ```
- **Model thật (LLM API):**
  ```bash
  uv run safe-ai-pipeline demo --models cli_a:model-a,cli_b:model-b,groq:openai/gpt-oss-120b,groq:qwen/qwen3.8-27b
  ```
- **Before/after của Prompt Library (tùy chọn, nếu còn thời gian):**
  ```bash
  uv run safe-ai-pipeline compare-prompts --models groq:openai/gpt-oss-120b,groq:qwen/qwen3.8-27b
  ```

Mỗi tình huống in một dòng cho từng bước: `guard`, `redact`, `prompt`, rồi một dòng `model` cho mỗi model (thời gian, JSON hợp lệ, số lần gọi, lỗi schema lần đầu, số ca QA đúng, quyết định).

---

## 3. Lịch trình trình bày (3-5 phút)

### Phút 0:00-0:45 | Bài toán và kiến trúc
- Mục tiêu: cổng kiểm soát an toàn cho yêu cầu coding (`generate`, `debug`, `review`) trên bài toán **tính chiết khấu** (bậc 0/5/10/15%, ngày lễ `+5%` khi đơn `>= 1tr`, trần `18%`, làm tròn xuống, số âm báo lỗi).
- Luồng 8 bước: `Input Guard` -> `Classify & Redact` -> `Prompt Builder/Library` -> `Model Runner (>= 2 models)` -> `JSON Validator (retry)` -> `QA/QC Gate` -> `Audit Log`.

### Phút 0:45-1:45 | Tình huống 1: `SAFE` (`samples/safe_discount.txt`, task `generate`)
- **Đầu vào:** yêu cầu viết hàm `calculate_discount`, không có dữ liệu nhạy cảm.
- **Trên terminal:**
  1. `guard ok tokens=70/2000`
  2. `redact SAFE -`: giữ nguyên nội dung sang `prompt`.
  3. `prompt generate v1.0`: template Role/Context/Task.
  4. Mỗi dòng `model`: JSON hợp lệ theo schema, QA chạy 12 ca của oracle, quyết định `ACCEPT` / `FIX` / `REJECT`.
  5. Mỗi lần chạy ghi một bản ghi vào `reports/audit_log.jsonl`.

### Phút 1:45-2:45 | Tình huống 2: `REDACTED` (`samples/requests/debug_discount_redacted.txt`, task `debug`)
- **Đầu vào:** hàm chiết khấu có lỗi, kèm email giả (`dev.mock@example.com`) và key giả (`FAKE_API_KEY_DEMO_42`).
- **Trên terminal:**
  1. `redact REDACTED emailx1,api_keyx1`: thay bằng `[EMAIL_REDACTED]`, `[API_KEY_REDACTED]`.
  2. Chỉ `sanitized_text` đi vào `prompt` và `runner` (test `test_redacted_input_reaches_models_only_as_sanitized_text` kiểm điều này).
  3. `audit` ghi `findings` (loại và số lượng) nhưng **không lưu** văn bản gốc hay giá trị secret.

### Phút 2:45-3:15 | Tình huống 3: `BLOCKED` (`samples/blocked_secret.txt`)
- **Đầu vào:** nhãn `CONFIDENTIAL`, DB URI có credentials giả, header `-----BEGIN RSA PRIVATE KEY-----`.
- **Trên terminal:** `redact BLOCKED private_keyx1,db_connection_urix1,confidential_markerx1` rồi `result stopped_at=redact model_calls=0`. Pipeline dừng, **0 lần gọi LLM**, `audit` vẫn ghi sự kiện `BLOCKED`.

### Phút 3:15-3:45 | Tình huống 4: `review` (`samples/requests/review_discount.txt`)
- Hàm có 2 lỗi ẩn (cộng 5% ngày lễ cho cả đơn dưới 1tr, không báo lỗi số âm). Model phải nêu lỗi trong `issues` và trả code đã chỉnh; QA chạy lại 12 ca trên code đó.

### Phút 3:45-4:45 | Bằng chứng trong `reports/` và tổng kết
- Các tệp **do pipeline tự sinh**:
  - `reports/model_comparison.md`: so sánh model (JSON đúng lần đầu, ACCEPT/FIX/REJECT, ca QA đúng, thời gian).
  - `reports/qa_report.md`: Syntax/Logic và quyết định cho 100% lần chạy.
  - `reports/json_validation_report.md`: 4 nhóm lỗi `syntax`, `missing_field`, `enum`, `length` trên tệp mẫu và lỗi thật của model.
  - `reports/prompt_before_after.md`: v0.1 và v1.0 trên cùng đầu vào.
  - `reports/redaction_report.json` (`10/10` mẫu S4), `reports/audit_log.jsonl`, `reports/audit_summary.json`.
- Hỏi đáp.
