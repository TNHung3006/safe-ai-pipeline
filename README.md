# Safe AI Coding Assistant Pipeline

CLI pipeline nhận yêu cầu coding (`generate`, `debug`, `review`), đi qua lớp kiểm soát an toàn đầu vào, prompt chuẩn hóa có version, so sánh ít nhất 2 model, validate JSON Schema có retry, QA/QC theo bài toán tính chiết khấu và tự động sinh audit log truy vết.

---

## 1. Cài đặt & Chạy bằng `uv`

Yêu cầu: Python `>= 3.12` và [`uv`](https://docs.astral.sh/uv/).

```bash
# Cài đặt môi trường ảo và dependencies từ pyproject.toml / uv.lock
uv sync

# Chạy toàn bộ bộ kiểm thử tự động (offline)
uv run pytest -v

# Chạy demo 3 kịch bản (safe / redacted / blocked) bằng model mock
uv run safe-ai-pipeline demo

# Chạy demo với model thật
uv run safe-ai-pipeline demo --models cli_a:model-a,cli_b:model-b
```

Xem kịch bản trình diễn chi tiết 3–5 phút tại [docs/demo.md](docs/demo.md) và Product Backlog tại [docs/backlog.md](docs/backlog.md).

---

## 2. Kiến trúc Pipeline (8 bước)

```text
Developer Request (CLI: generate / debug / review)
  │
  ▼
[1] Input Guard (S1)              ─► Kiểm tra input rỗng / vượt giới hạn token
  │
  ▼
[2] Classify & Redact (S3–S4)     ─► SAFE / REDACTED / BLOCKED
  │                                   └─ Nếu BLOCKED ─► DỪNG PIPELINE NGAY + ghi Audit Log (0 lần gọi LLM)
  ▼ (chỉ truyền sanitized_text)
[3–4] Prompt Builder & Library    ─► Khung Role / Context / Task + delimiters (≥ 3 templates có version)
  │
  ▼
[5] Model Runner (S2)             ─► Chạy & so sánh ≥ 2 models (latency, output, error isolation)
  │
  ▼
[6] Structured Output & Validator ─► Kiểm tra JSON Schema (syntax, missing field, enum, length)
  │                                   └─ Invalid JSON ─► Retry giới hạn ─► Vẫn lỗi ─► REJECT
  ▼
[7] QA/QC Gate (S5–S6)            ─► Chạy Test Oracle chiết khấu (7 mốc) + phân loại Syntax/Logic
  │                                   └─ Quyết định cuối: ACCEPT / FIX / REJECT
  ▼
[8] Audit & AI Attribution (S3)   ─► Tự xuất reports/ (không lưu text gốc và raw_text của model)
```

---

## 3. Ánh xạ Bước Pipeline ↔ Session (S1–S9)

| Bước Pipeline | Session | Module / Thư mục | Thành phần tái sử dụng |
| :--- | :--- | :--- | :--- |
| 0. Requirement & Backlog | Foundation | `docs/backlog.md` | User stories, AC, so sánh approaches |
| 1. Input Guard | S1 | `src/safe_ai_pipeline/guard/` | Kiểm tra rỗng, ước lượng token/context |
| 2. Classify & Redact | S3, S4 | `src/safe_ai_pipeline/redact/` | 10 mẫu mock S4, `SAFE / REDACTED / BLOCKED` |
| 3. Prompt Builder | S7 | `src/safe_ai_pipeline/prompt/` | Cấu trúc Role / Context / Task + delimiters |
| 4. Prompt Library | S8 | `prompts/` | ≥ 3 versioned templates + before/after |
| 5. Model Runner | S2 | `src/safe_ai_pipeline/runner/` | So sánh ≥ 2 models (hỗ trợ `mock:` và model thật) |
| 6. Structured Output | S9 | `src/safe_ai_pipeline/validator/`, `schemas/` | JSON Schema validator bắt 4 lỗi + retry |
| 7. QA/QC Gate | S5, S6 | `src/safe_ai_pipeline/qa/` | Test Oracle chiết khấu (7 mốc) + `ACCEPT/FIX/REJECT` |
| 8. Audit & Attribution | S3 | `src/safe_ai_pipeline/audit/`, `reports/` | `audit_log.jsonl`, `audit_summary.json`, `redaction_report.json` |

---

## 4. Chi tiết các module chính

### 4.1. Input Guard, Redaction & Audit (`guard`, `redact`, `audit`)
- **`guard.check_input(text, max_tokens=2000)`:** Kiểm tra input rỗng, `max_tokens <= 0` và ước lượng token cho cả tiếng Việt lẫn tiếng Anh, trả về `GuardResult`.
- **`redact.classify_and_redact(text)`:**
  - **`BLOCKED` (dừng pipeline ngay, `sanitized_text=""`):** PEM private key, DB connection URI chứa credentials, AWS access key (`AKIA...`), nhãn `CONFIDENTIAL`/`TOP SECRET`, CCCD/CMND, số thẻ thanh toán 13–19 chữ số (viết liền hoặc có dấu cách/gạch).
  - **`REDACTED` (che bằng placeholder):** Email (`[EMAIL_REDACTED]`), SĐT Việt Nam (`[PHONE_REDACTED]`, tránh bắt nhầm số thập phân như `0.123456789`), API key / Bearer token / `API_KEY=...` (`[API_KEY_REDACTED]`), mật khẩu JSON/env (`[PASSWORD_REDACTED]`), IP nội bộ (`[INTERNAL_IP_REDACTED]`).
  - **`SAFE`:** Văn bản sạch, giữ nguyên sang bước tạo prompt.
  - Đã kiểm chứng `10/10` mẫu mock S4 tại `samples/s4_redaction_samples.json` và tự xuất bằng chứng ra `reports/redaction_report.json`.
- **`audit.record_audit(event, reports_dir="reports")`:** Ghi JSONL vào `reports/audit_log.jsonl` và tổng hợp `reports/audit_summary.json`. Tự động loại bỏ đệ quy các khóa cấm (`raw_text`, `original_text`, `text`, `secret`, `password`, `token`, `api_key`), hỗ trợ khóa không phải chuỗi, và quét redact mọi giá trị chuỗi để không làm rò secret vào log.

### 4.2. CLI Usage
*(Đang cập nhật khi ghép nhánh `feat/prompt-runner-qa`)*

### 4.3. Prompt Library
*(Đang cập nhật khi ghép nhánh `feat/prompt-runner-qa`)*

### 4.4. JSON Schema & Validator
*(Đang cập nhật khi ghép nhánh `feat/prompt-runner-qa`)*

### 4.5. QA/QC Gate & Discount Test Oracle
*(Đang cập nhật khi ghép nhánh `feat/prompt-runner-qa`)*

---

## 5. Cấu trúc thư mục

```text
safe-ai-pipeline/
├── docs/
│   ├── backlog.md              # Bước 0: User stories, AC, so sánh approaches
│   └── demo.md                 # Kịch bản demo 3–5 phút (safe / redacted / blocked)
├── src/safe_ai_pipeline/
│   ├── __init__.py             # Entry point CLI (`uv run safe-ai-pipeline`)
│   ├── guard/                  # Bước 1: Input Guard
│   ├── redact/                 # Bước 2: Classify & Redact
│   ├── prompt/                 # Bước 3–4: Prompt Builder & Loader
│   ├── runner/                 # Bước 5: Multi-model Runner
│   ├── validator/              # Bước 6: JSON Schema Validator & Retry
│   ├── qa/                     # Bước 7: Discount Test Oracle & QA/QC Gate
│   └── audit/                  # Bước 8: Audit Log & AI Attribution
├── prompts/                    # Versioned prompt templates (≥ 3)
├── schemas/                    # JSON Schema definitions
├── samples/                    # 100% mock data (không chứa dữ liệu confidential)
├── tests/                      # Automated pytest suite
├── reports/                    # Bằng chứng do pipeline tự generate
├── pyproject.toml
└── uv.lock
```

---

## 6. AI Attribution

Nhóm sử dụng công cụ AI có kiểm soát theo đúng nguyên tắc minh bạch và kiểm chứng:

| Công cụ / Model | Mục đích sử dụng | Phần con người thiết kế, viết & kiểm sửa |
| :--- | :--- | :--- |
| **LLM trong Pipeline (`mock:` / multi-model)** | Đối tượng benchmark trong Bước 5 (`Model Runner`) cho 3 tác vụ `generate`, `debug`, `review` | Mọi đầu ra của model đều đi qua JSON Schema validator và QA/QC Gate; không dùng trực tiếp khi chưa được kiểm chứng. |
