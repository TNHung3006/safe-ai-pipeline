# Safe AI Coding Assistant Pipeline

CLI nhận yêu cầu coding (`generate`, `debug`, `review`), cho đi qua kiểm soát an toàn đầu vào, prompt chuẩn hóa có version, gọi và so sánh ít nhất 2 model qua LLM API, kiểm JSON Schema có retry, QA/QC bằng test oracle của bài toán chiết khấu, rồi ghi audit log. Mỗi đầu ra nhận một quyết định `ACCEPT` / `FIX` / `REJECT`.

Bài toán dùng chung: tính chiết khấu đơn hàng. Dưới 1 triệu 0%; 1 đến dưới 5 triệu 5%; 5 đến dưới 10 triệu 10%; từ 10 triệu 15%. Ngày lễ 01/01, 30/04, 01/05, 02/09 cộng 5% nếu đơn từ 1 triệu. Trần 18%, làm tròn xuống đến đồng, giá trị âm báo lỗi. Toàn bộ dữ liệu là mock.

---

## 1. Cài đặt và chạy

Yêu cầu: Python `>= 3.12` và [`uv`](https://docs.astral.sh/uv/).

```bash
uv sync                          # cài môi trường từ pyproject.toml / uv.lock
uv run pytest                    # chạy bộ test tự động (offline, không cần key)
uv run safe-ai-pipeline demo     # chạy 10 yêu cầu mẫu S4 qua pipeline và sinh báo cáo
```

Chưa cấu hình LLM API thì `demo` tự chạy bằng model giả (offline) và in thông báo; báo cáo khi đó ghi vào `reports/mock/` để không ghi đè bằng chứng trong `reports/`.

Để gọi LLM API thật, dùng nhà cung cấp và model nào cũng được, miễn API hỗ trợ chuẩn OpenAI Chat Completions:

```bash
cp .env.example .env               # .env nằm trong .gitignore, key không bị commit
# điền 3 dòng trong .env:
#   LLM_BASE_URL=https://<host>/v1   địa chỉ API của nhà cung cấp
#   LLM_API_KEY=<key>                bỏ trống nếu server không cần key
#   LLM_MODELS=<model-1>,<model-2>   ít nhất 2 model-id để so sánh
uv run safe-ai-pipeline models     # kiểm kết nối, key, và model có trên API không
uv run safe-ai-pipeline demo       # chạy bằng các model trong LLM_MODELS
```

Không muốn tạo tệp thì đặt 3 biến trên làm biến môi trường, ví dụ `LLM_BASE_URL=... LLM_API_KEY=... LLM_MODELS=a,b uv run safe-ai-pipeline demo`. Chi tiết và cách so sánh model của nhiều nhà cung cấp: mục 5.2.

Kịch bản demo 3-5 phút: [docs/demo.md](docs/demo.md). Backlog: [docs/backlog.md](docs/backlog.md). Nhật ký review chéo: [docs/peer_review.md](docs/peer_review.md).

---

## 2. Lệnh CLI

| Lệnh | Việc làm |
| :--- | :--- |
| `safe-ai-pipeline demo` | Chạy 10 yêu cầu mẫu S4 (`samples/s4_samples.json`: 3 SAFE, 4 REDACTED, 3 BLOCKED) qua 8 bước, in từng bước, cuối cùng in bảng tổng hợp; sinh báo cáo so sánh model, QA, JSON, redaction. `--samples S4-01,S4-04` để chạy bớt |
| `safe-ai-pipeline run S4-xx` | Chạy một yêu cầu mẫu, ví dụ `run S4-04` |
| `safe-ai-pipeline run TASK [FILE]` | Chạy một yêu cầu của bạn; `TASK` là `generate`, `debug` hoặc `review`. Không có `FILE` (hoặc `-`) thì nhập trực tiếp từ bàn phím hay qua pipe |
| `safe-ai-pipeline compare` | Chạy prompt v0.1 (before) và v1.0 (after) trên cùng đầu vào, không retry; sinh `prompt_before_after` |
| `safe-ai-pipeline check FILE` | Kiểm một tệp đầu ra của model theo JSON Schema |
| `safe-ai-pipeline prompts` | Liệt kê Prompt Library |
| `safe-ai-pipeline models` | Xem cấu hình LLM API (không in key), kiểm kết nối và từng model có trên API không; `models --all` in mọi model-id mà API có |

Tùy chọn của `demo`, `run`, `compare`: `--mock` (model giả, offline), `--models a,b` (thay `LLM_MODELS` cho lần chạy đó), `--reports-dir DIR`; `demo` và `run` có thêm `--max-retries N` (mặc định 1) và `--pace GIÂY` (dừng giữa các bước và gõ dần yêu cầu gốc, dùng khi trình bày). Xem chi tiết: `safe-ai-pipeline <lệnh> -h`.

Mỗi yêu cầu được in theo 8 bước, ngay khi từng bước xong. Ví dụ `run S4-04 --mock` (phần sau yêu cầu gốc):

```text
[1] Input Guard        OK: 161/2.000 token
[2] Classify & Redact  REDACTED: đã che email x1
      → Khi user [EMAIL_REDACTED] đặt đơn 10.000.000đ ngày 02/09 thì được giảm 2.500.000đ, vượt t...
[3] Prompt Builder     Role / Context / Task + delimiter, chèn business_rules + output_schema: 3.531 ký tự
[4] Prompt Library     template debug v1.0
[5] Model Runner       gọi 2 model song song, cùng một prompt ...
      mock:correct    0.0s  trả lời
      mock:buggy      0.0s  trả lời
[6] JSON Schema        kiểm syntax, field bắt buộc, enum, độ dài
      mock:correct  hợp lệ
      mock:buggy    hợp lệ
[7] QA/QC Gate         chạy code trên 12 ca kiểm thử chiết khấu
      mock:correct  12/12          ACCEPT
      mock:buggy    11/12  Logic   FIX     holiday_cap_18: expected 1800000, got 2000000
[8] Audit              đã ghi 2 bản ghi vào reports/mock/audit_log.jsonl (không lưu văn bản gốc)
```

---

## 3. Kiến trúc pipeline (8 bước)

```text
Developer Request (CLI: generate / debug / review)
  │
  ▼
[1] Input Guard (S1)              ─► Kiểm tra input rỗng / vượt giới hạn token
  │
  ▼
[2] Classify & Redact (S3-S4)     ─► SAFE / REDACTED / BLOCKED
  │                                   └─ BLOCKED ─► dừng pipeline, ghi audit, 0 lần gọi model
  ▼ (chỉ truyền sanitized_text)
[3-4] Prompt Builder & Library    ─► Khung Role / Context / Task + delimiter (≥ 3 template có version)
  │
  ▼
[5] Model Runner (S2)             ─► Gọi LLM API, so sánh ≥ 2 model (thời gian, đầu ra, lỗi riêng từng model)
  │
  ▼
[6] Structured Output & Validator ─► Kiểm tra JSON Schema (syntax, missing field, enum, length)
  │                                   └─ Invalid JSON ─► Retry giới hạn ─► Vẫn lỗi ─► REJECT
  ▼
[7] QA/QC Gate (S5-S6)            ─► Chạy test oracle chiết khấu (12 ca), phân loại Syntax/Logic
  │                                   └─ Quyết định cuối: ACCEPT / FIX / REJECT
  ▼
[8] Audit & AI Attribution (S3)   ─► Tự xuất reports/ (không lưu văn bản gốc và đầu ra thô của model)
```

---

## 4. Ánh xạ bước pipeline và session (S1-S9)

| Bước Pipeline | Session | Module / Thư mục | Thành phần tái sử dụng |
| :--- | :--- | :--- | :--- |
| 0. Requirement & Backlog | Foundation | `docs/backlog.md` | User stories, tiêu chí chấp nhận, so sánh phương án |
| 1. Input Guard | S1 | `src/safe_ai_pipeline/guard/` | Kiểm tra rỗng, ước lượng token/context |
| 2. Classify & Redact | S3, S4 | `src/safe_ai_pipeline/redact/`, `samples/s4_samples.json` | 10 mẫu mock S4, phân loại `SAFE / REDACTED / BLOCKED` |
| 3. Prompt Builder | S7 | `src/safe_ai_pipeline/prompt/` | Cấu trúc Role / Context / Task + thẻ phân cách XML |
| 4. Prompt Library | S8 | `prompts/` | ≥ 3 template có version (`v0.1` before / `v1.0` after) |
| 5. Model Runner | S2 | `src/safe_ai_pipeline/runner/` | Gọi & so sánh ≥ 2 model qua LLM API (kèm `mock:`) |
| 6. Structured Output | S9 | `src/safe_ai_pipeline/validator/`, `schemas/` | JSON Schema validator bắt 4 nhóm lỗi + retry giới hạn |
| 7. QA/QC Gate | S5, S6 | `src/safe_ai_pipeline/qa/` | Test Oracle chiết khấu (12 ca) + `ACCEPT / FIX / REJECT` |
| 8. Audit & Attribution | S3 | `src/safe_ai_pipeline/audit/`, `reports/` | `audit_log.jsonl`, `audit_summary.json`, `redaction_report.json` |

---

## 5. Chi tiết module

### 5.1. Input Guard, Redaction & Audit (`guard`, `redact`, `audit`)
- **`guard.check_input(text, max_tokens=2000)`:** Kiểm tra input rỗng, `max_tokens <= 0` và ước lượng thô số token, trả về `GuardResult`.
- **`redact.classify_and_redact(text)`:**
  - **`BLOCKED` (dừng pipeline ngay, `sanitized_text=""`):** PEM private key, DB connection URI chứa credentials, AWS access key (`AKIA...`), nhãn `CONFIDENTIAL`/`TOP SECRET`, CCCD/CMND, số thẻ thanh toán 16 chữ số có dấu cách/gạch hoặc dãy 13-19 chữ số viết liền vượt qua kiểm tra Luhn (tránh báo nhầm timestamp hay mã đơn hàng).
  - **`REDACTED` (che bằng placeholder):** Email (`[EMAIL_REDACTED]`), SĐT Việt Nam (`[PHONE_REDACTED]`, tránh bắt nhầm số thập phân như `0.123456789`), API key / Bearer token / `API_KEY=...` (`[API_KEY_REDACTED]`, bỏ qua giá trị thuần số như `max_token=4096`), mật khẩu JSON/env (`[PASSWORD_REDACTED]`), IP nội bộ hợp lệ với octet 0-255 không có số 0 đứng đầu (`[INTERNAL_IP_REDACTED]`, tránh bắt nhầm số tiền như `10.000.000.000`).
  - **`SAFE`:** Văn bản sạch, giữ nguyên sang bước tạo prompt.
  - Đã kiểm chứng `10/10` mẫu mock S4 tại `samples/s4_samples.json` và tự xuất bằng chứng ra `reports/redaction_report.json`.
- **`audit.record_audit(event, reports_dir="reports")`:** Ghi JSONL vào `reports/audit_log.jsonl` và tổng hợp `reports/audit_summary.json`. Tự động loại bỏ đệ quy các khóa cấm (`raw_text`, `original_text`, `text`, `secret`, `password`, `token`, `api_key`), hỗ trợ khóa không phải chuỗi, và quét redact các giá trị chuỗi (giữ nguyên metadata `blocked_reasons` và `findings`).

### 5.2. Model Runner và cấu hình LLM API (`runner`)

- `run_models(prompt, models)` gọi song song cùng một prompt trên các model (tối thiểu 2 model khác nhau). Model lỗi được ghi vào `error`, model khác vẫn chạy.
- Pipeline không gắn với nhà cung cấp nào. Mọi API hỗ trợ chuẩn OpenAI Chat Completions (`POST <LLM_BASE_URL>/chat/completions`, key gửi qua `Authorization: Bearer`) đều dùng được, trên cloud hay server tự dựng.
- Cấu hình, theo thứ tự ưu tiên: tùy chọn `--models` > biến môi trường > `.env` ở gốc repo > `llm_config.toml` (tùy chọn).

| Biến | Ý nghĩa |
| :--- | :--- |
| `LLM_BASE_URL` | Địa chỉ API, thường kết thúc bằng `/v1`; ghi kèm `/chat/completions` cũng được |
| `LLM_API_KEY` | Key; bỏ trống nếu server không cần. Ghi `${TÊN_BIẾN}` để lấy từ một biến môi trường có sẵn |
| `LLM_MODELS` | Ít nhất 2 model-id, cách nhau bằng dấu phẩy. Ghi đúng model-id của nhà cung cấp; `models --all` liệt kê các id có sẵn |
| `LLM_MAX_TOKENS`, `LLM_TEMPERATURE`, `LLM_TIMEOUT_S` | Tùy chọn; mặc định 4096, 0 và 120 giây. `LLM_TEMPERATURE=none` để không gửi tham số này |

- Khác biệt giữa các API được xử lý tự động:
  - API đòi `max_completion_tokens` thay cho `max_tokens`, hoặc model không nhận `temperature`: pipeline đổi tham số, gọi lại, và nhớ cho các lần sau.
  - Nội dung trả về dạng danh sách các phần văn bản cũng đọc được.
  - Lỗi 429 và 5xx được chờ theo `Retry-After` rồi gọi lại tối đa 4 lần.
  - Đầu ra bị cắt vì hết `max_tokens` được ghi là lỗi model, không tính là lỗi JSON.
- Thông báo lỗi ghi vào audit không chứa key và mã tài khoản (`org_...`).
- So sánh model của nhiều nhà cung cấp: chép `llm_config.example.toml` thành `llm_config.toml`, khai báo thêm `[providers.<tên>]` (gồm `base_url`, `api_key`, và `headers` nếu cần), rồi ghi model của provider đó là `<tên>:<model-id>`. Ví dụ: `LLM_MODELS=model-a,second:model-b`. Model-id có dấu `:` vẫn dùng được, vì tiền tố chỉ được hiểu là provider khi trùng tên đã khai báo.
- `mock:<tên>` là model giả, đọc câu trả lời có sẵn trong `samples/mock_models.json`; dùng cho test và khi chưa cấu hình LLM API.

### 5.3. Prompt Library

| Template | Version | Giai đoạn | Nội dung |
| :--- | :--- | :--- | :--- |
| `generate` | v0.1 | before | Một câu "Viết code cho yêu cầu sau", không có Role, Context, định dạng đầu ra |
| `generate` | v1.0 | after | `<role>`, `<context>`, `<request>`, `<task>`, `<output_schema>`; quy tắc chiết khấu và hợp đồng hàm; đầu ra chỉ JSON |
| `debug` | v0.1 / v1.0 | before / after | Như trên; v1.0 yêu cầu liệt kê từng lỗi trong `issues` và trả code đã sửa |
| `review` | v0.1 / v1.0 | before / after | Như trên; v1.0 yêu cầu nhận xét có mức độ và trả code đã chỉnh |

- Mục lục ở `prompts/library.json`; `load_template(task)` lấy bản mới nhất, `load_template(task, "0.1")` lấy bản cũ.
- Biến của v1.0: `{{request}}` (chỉ nhận `sanitized_text` từ redact), `{{business_rules}}` (`prompts/context/discount_rules.txt`), `{{output_schema}}` (`schemas/coding_output.schema.json`). `build_prompt` báo `ValueError` khi thiếu hoặc thừa biến.
- Bằng chứng before/after: `reports/prompt_before_after.md`, sinh bởi lệnh `compare`, không retry để so lần gọi đầu.

### 5.4. JSON Schema & Validator

- `schemas/coding_output.schema.json` (Draft 2020-12): 6 trường bắt buộc `task`, `summary`, `language`, `code`, `issues`, `confidence`; `additionalProperties: false`; enum cho `task`, `language`, `severity`, `confidence`; giới hạn độ dài `summary` 300, `code` 6000, mô tả issue 200, tối đa 10 issue.
- `validate_output(raw_text)` parse nghiêm: toàn bộ đầu ra phải là một JSON object, rào markdown bị tính là lỗi `syntax`. Lỗi được nhóm thành `syntax`, `missing_field`, `enum`, `length` (4 nhóm của đề), thêm `type` và `extra_field`. Thông báo lỗi không chép giá trị của model, vì nó đi vào audit log và prompt retry.
- `validate_with_retry`: lỗi thì gọi lại model với prompt gốc kèm `<validation_errors>`, tối đa `--max-retries` lần (mặc định 1). Vẫn lỗi thì QA gắn `REJECT`.
- Bằng chứng: `reports/json_validation_report.md` (6 tệp mẫu trong `samples/json_fixtures/` và lỗi thật của các model).

### 5.5. QA/QC Gate & Discount Test Oracle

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

- Code của model không được tin, nên qua 2 lớp chặn trước khi chạy:
  - Kiểm tĩnh bằng `ast`: chỉ cho import `math`, `datetime`, `decimal`, `functools` (và `from typing import` các tên kiểu như `Optional`), vì các module này không có thuộc tính dẫn tới `sys`, `os` hay builtins. Chặn `eval`, `exec`, `open`, `__import__`, `getattr`, thuộc tính dạng `__x__` và thuộc tính của frame (`gi_frame`, `f_builtins`, ...).
  - Chạy trong subprocess `python -I`, thư mục tạm, môi trường trống, timeout 10 giây. Trên Linux/macOS tiến trình này còn bị giới hạn: không tạo được tiến trình con, không ghi được tệp, tối đa 1 GiB bộ nhớ và 15 giây CPU.
  - Đây vẫn chưa phải sandbox đầy đủ (chưa chặn mạng, Windows không có giới hạn tài nguyên); môi trường thật nên chạy trong container.
- Phân loại mỗi lần chạy: `SYNTAX` (không qua validator, code không parse được, không an toàn, thiếu hàm, treo), `LOGIC` (chạy được nhưng sai ca), `NONE`. Kết quả trả về số thực thay vì `int` cũng tính là sai.
- Quyết định: đúng 12/12 ca là `ACCEPT`; đúng từ 50% là `FIX`; còn lại hoặc lỗi `SYNTAX` là `REJECT`.
- Bằng chứng: `reports/qa_report.md` (Syntax/Logic và quyết định cho 100% lần chạy), `reports/model_comparison.md`, `reports/audit_log.jsonl`.

---

## 6. Đối chiếu tiêu chí nghiệm thu của đề

| Tiêu chí | Cách đáp ứng | Bằng chứng |
| :--- | :--- | :--- |
| Redaction: 10 mẫu S4, Blocked phải dừng | `classify_and_redact` + 10 mẫu mock; BLOCKED dừng trước bước prompt, 0 lần gọi model | `reports/redaction_report.json`, mẫu S4-08 đến S4-10 trong `demo`, test `test_blocked_input_never_reaches_a_model` |
| Prompt: ≥ 3 template có version + before/after | 3 template, mỗi template có v0.1 (before) và v1.0 (after) | `prompts/`, `reports/prompt_before_after.md` |
| JSON output: 4 lỗi syntax, missing field, enum, length | `validate_output` nhóm lỗi đúng 4 nhóm; sai thì retry giới hạn, vẫn sai thì `REJECT` | `reports/json_validation_report.md` (6/6 tệp mẫu), `tests/test_validator.py` |
| Business logic: 999.999, 1tr, 5tr, 10tr, holiday, cap 18%, âm | Oracle 12 ca trong `qa/oracle.py`, có kiểm ngược bằng số tính tay | `tests/test_qa.py`, `reports/qa_report.json` (từng ca) |
| QA/QC: 100% lần chạy có Syntax/Logic + Accept/Fix/Reject | Mọi lần chạy đều qua `qa.evaluate` | `reports/qa_report.md` |
| Attribution: tool, mục đích, phần người viết/sửa | Khóa `ai_attribution` trong mỗi bản ghi audit; mục 9 | `reports/audit_log.jsonl` |
| Demo: 3 tình huống safe / redacted / blocked | `safe-ai-pipeline demo` chạy 10 mẫu S4 gồm cả 3 loại, in từng bước | `docs/demo.md`, `reports/model_comparison.md` |
| Pipeline chạy end-to-end bằng 1 lệnh | `uv run safe-ai-pipeline demo` | mục 1 |
| Bộ test tự động | `uv run pytest`; `uv run pytest --write-report` ghi báo cáo | `tests/`, `reports/test_report.md` |
| Evidence do pipeline sinh, không viết tay | Mọi tệp trong `reports/` do `demo`, `compare`, `pytest --write-report` sinh | `reports/` |

---

## 7. Kết quả chạy LLM API

Số liệu lấy từ `reports/`, sinh bởi `safe-ai-pipeline demo` và `safe-ai-pipeline compare` với 3 model LLM API: `openai/gpt-oss-120b`, `openai/gpt-oss-20b`, `qwen/qwen3.8-27b`.

| Model | JSON đúng lần đầu | ACCEPT / FIX / REJECT | Ca QA đúng | Tổng thời gian (s) |
| :--- | :---: | :---: | :---: | ---: |
| openai/gpt-oss-120b | 7/7 | 2 / 5 / 0 | 79/84 | 15.2 |
| openai/gpt-oss-20b | 5/7 | 6 / 1 / 0 | 82/84 | 124.1 |
| qwen/qwen3.8-27b | 7/7 | 7 / 0 / 0 | 84/84 | 22.0 |

- `S4-08`, `S4-09`, `S4-10` dừng ở bước redact, 0 lần gọi model.
- `openai/gpt-oss-120b`: 5 lần `FIX`, lý do: zero: expected 0, got ValueError.
- `openai/gpt-oss-20b`: 1 lần `FIX`, lý do: holiday_5m: expected 750000, got 500000; holiday_cap_18: expected 1800000, got 1500000.
- Số lần chạy phải gọi lại: 2: `openai/gpt-oss-20b` ở `S4-04` (lỗi lần đầu: model_error), `openai/gpt-oss-20b` ở `S4-06` (lỗi lần đầu: model_error).
- Prompt v0.1 (`compare`, không retry): 0/21 lần chạy ra JSON đúng schema; ACCEPT 0, FIX 0, REJECT 21; lỗi: syntax x17, model_error x4.
- Prompt v1.0 (`compare`, không retry): 19/21 lần chạy ra JSON đúng schema; ACCEPT 14, FIX 5, REJECT 2; lỗi: model_error x2.
- `model_error` là lỗi phía API, không phải lỗi định dạng của model: hết thời gian chờ x2, hết max_tokens x2, HTTP 429 vượt giới hạn token mỗi phút x2 (chi tiết trong `reports/audit_log.jsonl`).
- Bộ test (`reports/test_report.md`): 86 passed, 0 failed, 0 error, 0 skipped.
- Thời gian của model có thể gồm cả thời gian chờ khi API trả 429 (giới hạn token mỗi phút của tài khoản API), nên không phản ánh tốc độ sinh thuần.

---

## 8. Cấu trúc thư mục

```text
safe-ai-pipeline/
├── docs/
│   ├── backlog.md              # Bước 0: user story, tiêu chí chấp nhận, so sánh phương án
│   ├── demo.md                 # Kịch bản demo 3-5 phút
│   └── peer_review.md          # Nhật ký review chéo
├── src/safe_ai_pipeline/
│   ├── __init__.py             # CLI (`uv run safe-ai-pipeline`)
│   ├── pipeline.py             # Ghép 8 bước, chạy mẫu S4, so sánh prompt
│   ├── display.py              # In tiến trình từng bước trên CLI
│   ├── reports.py              # Sinh bằng chứng trong reports/
│   ├── guard/                  # Bước 1: Input Guard
│   ├── redact/                 # Bước 2: Classify & Redact
│   ├── prompt/                 # Bước 3-4: Prompt Builder & Library
│   ├── runner/                 # Bước 5: Model Runner, api.py gọi LLM API
│   ├── validator/              # Bước 6: JSON Schema Validator & Retry
│   ├── qa/                     # Bước 7: Test Oracle chiết khấu & QA/QC Gate
│   └── audit/                  # Bước 8: Audit Log & AI Attribution
├── prompts/                    # Template có version, library.json, context/discount_rules.txt
├── schemas/                    # coding_output.schema.json
├── samples/                    # Mock data: s4_samples.json, json_fixtures/, mock_models.json (xem samples/README.md)
├── tests/                      # Bộ test pytest
├── reports/                    # Bằng chứng do pipeline sinh
├── .env.example                # Mẫu cấu hình LLM API: LLM_BASE_URL, LLM_API_KEY, LLM_MODELS (bản thật .env không commit)
├── llm_config.example.toml     # Tùy chọn: cấu hình cố định hoặc nhiều nhà cung cấp (bản thật llm_config.toml không commit)
├── pyproject.toml
└── uv.lock
```

---

## 9. AI Attribution

| Thành phần | Công cụ / model | Mục đích | Phần người viết / sửa |
| :--- | :--- | :--- | :--- |
| Model trong pipeline | LLM API do người chạy cấu hình. Bằng chứng hiện có trong `reports/` dùng `openai/gpt-oss-120b`, `openai/gpt-oss-20b`, `qwen/qwen3.8-27b` | Sinh, debug và review hàm `calculate_discount` ở bước 5 | Không sửa tay đầu ra. Mọi đầu ra qua JSON Schema và QA gate trước khi có quyết định |
| Model giả | `mock:correct`, `mock:buggy`, `mock:fence_then_ok`, `mock:invalid` | Test offline, demo khi không có key | Nhóm soạn câu trả lời mẫu, gồm cả câu trả lời cố ý sai để kiểm QA và retry |
| Ghi vết từng lần chạy | Khóa `ai_attribution` trong `reports/audit_log.jsonl` | Lưu tool, model, mục đích, version prompt, phần người sửa của từng đầu ra | Nhóm thiết kế cấu trúc bản ghi; audit không lưu văn bản gốc và đầu ra thô của model |

Phần nhóm thực hiện: chia việc theo vai của đề (A: bước 1, 2, 8; B và C: bước 3-7), thống nhất contract giữa các module, quy tắc nghiệp vụ và test oracle, schema, prompt, mẫu dữ liệu, bộ test, và review chéo 3 vòng ([docs/peer_review.md](docs/peer_review.md)).
