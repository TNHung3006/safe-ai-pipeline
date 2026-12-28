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

# Chạy demo 4 tình huống (safe / redacted / blocked + review) bằng model mock, sinh reports/mock/
uv run safe-ai-pipeline demo

# Gọi LLM API ngoài: tạo cấu hình, đặt key trong .env (cả hai tệp đều nằm trong .gitignore)
cp llm_config.example.toml llm_config.toml
echo 'GROQ_API=<key của bạn>' >> .env

# Chạy demo với model thật (LLM API)
uv run safe-ai-pipeline demo --models cli_a:model-a,cli_b:model-b,groq:openai/gpt-oss-120b,groq:qwen/qwen3.8-27b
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
[7] QA/QC Gate (S5–S6)            ─► Chạy Test Oracle chiết khấu (12 ca)  + phân loại Syntax/Logic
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
| 7. QA/QC Gate | S5, S6 | `src/safe_ai_pipeline/qa/` | Test Oracle chiết khấu (12 ca, đủ các mốc của đề) + `ACCEPT/FIX/REJECT` |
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

Mọi lệnh chạy từ gốc repo. `--models` nhận danh sách cách nhau bởi dấu phẩy, tối thiểu 2 model khác nhau.

```bash
uv run safe-ai-pipeline demo                  # 4 tình huống (safe, redacted, blocked, review) bằng model mock, sinh reports/mock/
uv run safe-ai-pipeline demo --models cli_a:model-a,cli_b:model-b,groq:openai/gpt-oss-120b,groq:qwen/qwen3.8-27b
uv run safe-ai-pipeline run --task debug --input samples/requests/debug_discount_redacted.txt --models mock:correct,mock:buggy
uv run safe-ai-pipeline compare-prompts --models groq:openai/gpt-oss-120b,groq:qwen/qwen3.8-27b   # before/after v0.1 và v1.0
uv run safe-ai-pipeline validate samples/json_fixtures/enum_error.json   # kiểm một tệp đầu ra theo schema
uv run safe-ai-pipeline templates             # liệt kê Prompt Library
uv run safe-ai-pipeline api-models groq       # liệt kê model của provider trong llm_config.toml
```

| Dạng tên model | Nguồn |
| :--- | :--- |
| `mock:correct`, `mock:buggy`, `mock:fence_then_ok`, `mock:invalid` | Câu trả lời có sẵn trong `samples/mock_models.json`, chạy offline cho test và demo |
| `cli_a:<model>` | CLI A, mỗi lần gọi chạy trong thư mục tạm trống |
| `cli_b:<model>` | CLI B, sandbox chỉ đọc, thư mục tạm trống |
| `<provider>:<model>` | LLM API ngoài khai báo trong `llm_config.toml`, chuẩn OpenAI-compatible chat completions |

**Cấu hình LLM API ngoài:**

```bash
cp llm_config.example.toml llm_config.toml    # llm_config.toml nằm trong .gitignore
echo 'GROQ_API=<key của bạn>' >> .env          # .env nằm trong .gitignore
uv run safe-ai-pipeline api-models groq
```

Trong `llm_config.toml`, `api_key` có thể ghi key trực tiếp hoặc ghi `"${GROQ_API}"` để lấy từ biến môi trường. Pipeline tự nạp `.env` ở gốc repo, không ghi đè biến đã có. Lỗi 429 và 5xx được chờ theo `Retry-After` rồi gọi lại tối đa 4 lần. Thông báo lỗi HTTP không chứa key và mã tài khoản (`org_...`). Thêm provider khác (OpenAI, OpenRouter, server LLM chạy local) bằng một mục `[providers.<tên>]` mới với `base_url` riêng.

Mỗi tình huống in một dòng cho từng bước:

```text
== redacted_debug   task=debug
guard    ok        tokens=154/2000
redact   REDACTED  emailx1,api_keyx1
prompt   debug v1.0
model    mock:correct  0.0s  json=ok  attempts=1  first_errors=-  qa=12/12  ACCEPT
model    mock:buggy    0.0s  json=ok  attempts=1  first_errors=-  qa=11/12  FIX
```

### 4.3. Prompt Library

| Template | Version | Giai đoạn | Nội dung |
| :--- | :--- | :--- | :--- |
| `generate` | v0.1 | before | Một câu "Viết code cho yêu cầu sau", không có Role, Context, định dạng đầu ra |
| `generate` | v1.0 | after | `<role>`, `<context>`, `<request>`, `<task>`, `<output_schema>`; quy tắc chiết khấu và hợp đồng hàm; đầu ra chỉ JSON |
| `debug` | v0.1 / v1.0 | before / after | Như trên; v1.0 yêu cầu liệt kê từng lỗi trong `issues` và trả code đã sửa |
| `review` | v0.1 / v1.0 | before / after | Như trên; v1.0 yêu cầu nhận xét có mức độ và trả code đã chỉnh |

- Mục lục ở `prompts/library.json`; `load_template(task)` lấy bản mới nhất, `load_template(task, "0.1")` lấy bản cũ.
- Biến của v1.0: `{{request}}` (chỉ nhận `sanitized_text` từ redact), `{{business_rules}}` (`prompts/context/discount_rules.txt`), `{{output_schema}}` (`schemas/coding_output.schema.json`). `build_prompt` báo `ValueError` khi thiếu hoặc thừa biến.
- Bằng chứng before/after: `reports/prompt_before_after.md`, sinh bởi `compare-prompts`, không retry để so lần gọi đầu.

### 4.4. JSON Schema & Validator

- `schemas/coding_output.schema.json` (Draft 2020-12): 6 trường bắt buộc `task`, `summary`, `language`, `code`, `issues`, `confidence`; `additionalProperties: false`; enum cho `task`, `language`, `severity`, `confidence`; giới hạn độ dài `summary` 300, `code` 6000, mô tả issue 200, tối đa 10 issue.
- `validate_output(raw_text)` parse nghiêm: toàn bộ đầu ra phải là một JSON object, rào markdown bị tính là lỗi `syntax`. Lỗi được nhóm thành `syntax`, `missing_field`, `enum`, `length` (4 nhóm của đề), thêm `type` và `extra_field`. Thông báo lỗi không chép giá trị của model, vì nó đi vào audit log và prompt retry.
- `validate_with_retry`: lỗi thì gọi lại model với prompt gốc kèm `<validation_errors>`, tối đa `--max-retries` lần (mặc định 1). Vẫn lỗi thì QA gắn `REJECT`.
- Bằng chứng: `reports/json_validation_report.md` (6 tệp mẫu trong `samples/json_fixtures/` và lỗi thật của các model).

### 4.5. QA/QC Gate & Discount Test Oracle

- Oracle `qa/oracle.py` tính bằng số nguyên (`order_value * rate // 100`), 12 ca:

| Ca | Giá trị đơn | Ngày | Kỳ vọng |
| :--- | ---: | :--- | ---: |
| below_1m | 999.999 | 15/03/2027 | 0 |
| exact_1m | 1.000.000 | 15/03/2027 | 50.000 |
| round_down | 1.234.567 | 15/03/2027 | 61.728 |
| just_below_5m | 4.999.999 | 15/03/2027 | 249.999 |
| exact_5m | 5.000.000 | 15/03/2027 | 500.000 |
| exact_10m | 10.000.000 | 15/03/2027 | 1.500.000 |
| holiday_1m | 1.000.000 | 01/01/2027 | 100.000 |
| holiday_below_1m | 999.999 | 30/04/2027 | 0 |
| holiday_5m | 5.000.000 | 01/05/2027 | 750.000 |
| holiday_cap_18 | 10.000.000 | 02/09/2027 | 1.800.000 |
| zero | 0 | 15/03/2027 | 0 |
| negative | -1 | 15/03/2027 | ValueError |

- Trước khi chạy, code của model qua kiểm tĩnh bằng `ast`: chỉ cho import `math`, `datetime`, `decimal`, `fractions`, `typing`, `dataclasses`, `functools`, `re`; chặn `eval`, `exec`, `open`, `__import__`, `getattr` và thuộc tính dạng `__x__`. Sau đó chạy trong subprocess `python -I`, thư mục tạm, môi trường trống, timeout 10 giây. Đây là lớp chặn cơ bản, chưa phải sandbox đầy đủ; môi trường thật nên chạy trong container.
- Phân loại mỗi lần chạy: `SYNTAX` (không qua validator, code không parse được, không an toàn, thiếu hàm, treo), `LOGIC` (chạy được nhưng sai ca), `NONE`. Kết quả trả về số thực thay vì `int` cũng tính là sai.
- Quyết định: đúng 12/12 ca là `ACCEPT`; đúng từ 50% là `FIX`; còn lại hoặc lỗi `SYNTAX` là `REJECT`.
- Bằng chứng: `reports/qa_report.md` (Syntax/Logic và quyết định cho 100% lần chạy), `reports/model_comparison.md`, `reports/audit_log.jsonl`.

---

## 5. Cấu trúc thư mục

```text
safe-ai-pipeline/
├── docs/
│   ├── backlog.md              # Bước 0: User stories, AC, so sánh approaches
│   └── demo.md                 # Kịch bản demo 3–5 phút (safe / redacted / blocked)
├── src/safe_ai_pipeline/
│   ├── __init__.py             # Entry point CLI (`uv run safe-ai-pipeline`)
│   ├── pipeline.py             # Ghép 8 bước, tình huống demo, so sánh prompt
│   ├── reports.py              # Sinh bằng chứng trong reports/
│   ├── guard/                  # Bước 1: Input Guard
│   ├── redact/                 # Bước 2: Classify & Redact
│   ├── prompt/                 # Bước 3–4: Prompt Builder & Loader
│   ├── runner/                 # Bước 5: Multi-model Runner (mock, cli_a, cli_b, LLM API qua api.py)
│   ├── validator/              # Bước 6: JSON Schema Validator & Retry
│   ├── qa/                     # Bước 7: Discount Test Oracle & QA/QC Gate
│   └── audit/                  # Bước 8: Audit Log & AI Attribution
├── prompts/                    # Versioned prompt templates (≥ 3), library.json, context/discount_rules.txt
├── schemas/                    # JSON Schema definitions (coding_output.schema.json)
├── samples/                    # 100% mock data: S4, requests/, json_fixtures/, mock_models.json, demo_scenarios.json
├── tests/                      # Automated pytest suite
├── reports/                    # Bằng chứng do pipeline tự generate
├── llm_config.example.toml     # Mẫu cấu hình LLM API (bản thật llm_config.toml không commit)
├── pyproject.toml
└── uv.lock
```

---

## 6. AI Attribution

Nhóm sử dụng công cụ AI có kiểm soát theo đúng nguyên tắc minh bạch và kiểm chứng:

| Công cụ / Model | Mục đích sử dụng | Phần con người thiết kế, viết & kiểm sửa |
| :--- | :--- | :--- |
| **LLM trong Pipeline (`mock:`, Groq API `gpt-oss-120b` và `qwen3.8-27b`)** | Đối tượng benchmark trong Bước 5 (`Model Runner`) cho 3 tác vụ `generate`, `debug`, `review`; mỗi lần chạy ghi `ai_attribution` (tool, model, mục đích, version prompt, phần người sửa) vào `reports/audit_log.jsonl` | Mọi đầu ra của model đều đi qua JSON Schema validator và QA/QC Gate; không dùng trực tiếp khi chưa được kiểm chứng. |

---

## 7. Kết quả chạy thật (28/12/2026)

Số liệu lấy từ `reports/`, sinh bởi `demo` và `compare-prompts` với 4 model: `cli_a:model-a`, `cli_b:model-b`, `groq:openai/gpt-oss-120b`, `groq:qwen/qwen3.8-27b`.

| Model | JSON đúng lần đầu | ACCEPT / FIX / REJECT | Ca QA đúng | Tổng thời gian (s) |
| :--- | :---: | :---: | :---: | ---: |
| cli_a:model-a | 3/3 | 3 / 0 / 0 | 36/36 | 47.0 |
| cli_b:model-b | 3/3 | 3 / 0 / 0 | 36/36 | 35.6 |
| groq:openai/gpt-oss-120b | 3/3 | 1 / 2 / 0 | 34/36 | 7.1 |
| groq:qwen/qwen3.8-27b | 3/3 | 3 / 0 / 0 | 36/36 | 20.0 |

- Tình huống `blocked_debug` dừng ở bước redact, 0 lần gọi model. Hai lần `FIX` của `gpt-oss-120b` cùng một lỗi: hàm báo `ValueError` với đơn 0 đồng, trong khi quy tắc chỉ báo lỗi khi giá trị âm.
- Before/after (`reports/prompt_before_after.md`, không retry): v0.1 cho 0/12 lần chạy ra JSON đúng schema, cả 12 bị `REJECT` vì lỗi `syntax`; v1.0 cho 12/12 JSON hợp lệ, 9 `ACCEPT`, 3 `FIX` (cùng lỗi đơn 0 đồng của `gpt-oss-120b`).
- Trong lần chạy thật không model nào cần retry; luồng retry được kiểm bằng model `mock:fence_then_ok`, `mock:invalid` trong test và bằng 6 tệp mẫu của `reports/json_validation_report.md` (phát hiện đúng 6/6).
- Thời gian của model Groq gồm cả thời gian chờ khi API trả 429 (giới hạn token mỗi phút của gói miễn phí), nên không phản ánh tốc độ sinh thuần.
