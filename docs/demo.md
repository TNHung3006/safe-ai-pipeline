# Kịch bản Demo (3–5 phút) — Safe AI Coding Assistant Pipeline

Tài liệu hướng dẫn trình diễn trực tiếp pipeline qua **3 tình huống bắt buộc (`safe` / `redacted` / `blocked`)** chỉ bằng một câu lệnh.

---

## 1. Chuẩn bị trước khi demo (30 giây)

Mở terminal tại thư mục gốc `safe-ai-pipeline/`:

```bash
uv sync
uv run pytest -v
```

- Xác nhận toàn bộ bộ test tự động (`guard`, `redact`, `audit`, `prompt`, `runner`, `validator`, `qa`, `pipeline`) đều **PASSED**.

---

## 2. Lệnh chạy demo (1 lệnh cho cả 3 kịch bản)

- **Chế độ offline (mặc định dùng model mock — nhanh, ổn định khi thuyết trình):**
  ```bash
  uv run safe-ai-pipeline demo
  ```
- **Chế độ model thật (so sánh trực tiếp ≥ 2 model):**
  ```bash
  uv run safe-ai-pipeline demo --models cli_a:model-a,cli_b:model-b
  ```

---

## 3. Lịch trình trình bày chi tiết (3–5 phút)

### Phút 0:00 – 0:45 | Giới thiệu bài toán & kiến trúc
- Nêu nhanh mục tiêu: xây dựng cổng kiểm soát an toàn cho yêu cầu coding (`generate`, `debug`, `review`) trên bài toán **tính chiết khấu** (7 mốc, ngày lễ `+5%` khi đơn `≥ 1tr`, trần `18%`, làm tròn xuống, số âm báo lỗi).
- Giới thiệu luồng 8 bước: `Input Guard` → `Classify & Redact` → `Prompt Builder/Library` → `Model Runner (≥ 2 models)` → `JSON Validator (retry)` → `QA/QC Gate` → `Audit Log`.

### Phút 0:45 – 1:45 | Kịch bản 1: `SAFE` (`samples/safe_discount.txt`)
- **Đầu vào:** Yêu cầu viết hàm tính chiết khấu hoàn toàn sạch, không chứa dữ liệu nhạy cảm.
- **Luồng quan sát trên terminal:**
  1. `guard`: `ok=True` (nằm trong giới hạn token).
  2. `redact`: `status=SAFE`, giữ nguyên nội dung sang `prompt`.
  3. `runner`: chạy song song ≥ 2 model, in thời gian phản hồi (`latency_ms`).
  4. `validator`: JSON hợp lệ theo schema (đủ trường, đúng enum, đúng độ dài).
  5. `qa`: chạy Test Oracle chiết khấu 7 mốc → gắn quyết định `ACCEPT` (hoặc `FIX`/`REJECT` tùy output model).
  6. `audit`: ghi bản ghi mới vào `reports/audit_log.jsonl`.

### Phút 1:45 – 2:45 | Kịch bản 2: `REDACTED` (`samples/redacted_api_key.txt`)
- **Đầu vào:** Yêu cầu review có lẫn email giả (`dev.mock@example.com`), SĐT giả (`0900123456`), mock key (`FAKE_API_KEY_DEMO_99`) và IP nội bộ (`10.0.1.15`).
- **Luồng quan sát trên terminal:**
  1. `redact`: `status=REDACTED`, tự động thay toàn bộ bằng `[EMAIL_REDACTED]`, `[PHONE_REDACTED]`, `[API_KEY_REDACTED]`, `[INTERNAL_IP_REDACTED]`.
  2. Chỉ chuỗi `sanitized_text` đã che được gửi sang `prompt` và `runner`.
  3. `audit`: ghi lại danh sách `findings` (loại và số lượng đã che) nhưng **không lưu** văn bản gốc hay giá trị secret.

### Phút 2:45 – 3:30 | Kịch bản 3: `BLOCKED` (`samples/blocked_secret.txt`)
- **Đầu vào:** Yêu cầu debug chứa nhãn `CONFIDENTIAL`, chuỗi DB URI có credentials giả và header `-----BEGIN RSA PRIVATE KEY-----`.
- **Luồng quan sát trên terminal:**
  1. `redact`: `status=BLOCKED`, trả `sanitized_text=""` và danh sách `blocked_reasons`.
  2. **Pipeline dừng ngay lập tức** — xác nhận **0 lượt gọi LLM**.
  3. `audit`: vẫn ghi nhận sự kiện `BLOCKED` vào `reports/audit_log.jsonl` để truy vết bảo mật.

### Phút 3:30 – 4:30 | Kiểm chứng bằng chứng trong `reports/` & tổng kết
- Mở thư mục `reports/` cho Mentor xem các file **do pipeline tự sinh ra**:
  - `reports/redaction_report.json` (`10/10` mẫu mock S4)
  - `reports/audit_log.jsonl` & `reports/audit_summary.json` (xác nhận không rò `original_text` / `raw_text`)
  - Báo cáo so sánh model, QA và JSON validation.
- Kết thúc bằng phần hỏi đáp nhanh với Mentor.
