# Product Backlog & User Stories — Safe AI Coding Assistant Pipeline

Tài liệu Bước 0 (Foundation) mô tả các User Stories, tiêu chí chấp nhận (Acceptance Criteria), phân công nhóm 2 thành viên và so sánh các phương án thiết kế cho dự án **Safe AI Coding Assistant Pipeline**.

---

## 1. Phân công nhóm (2 thành viên)

| Thành viên | Nhánh làm việc | Phạm vi phụ trách |
| :--- | :--- | :--- |
| **Trần Ngọc Hùng (`hung`)** | `feat/security-audit`, `feat/docs-demo` | Bước 0 (Backlog, Docs, Demo), Bước 1 (`guard`), Bước 2 (`redact` + 10 mẫu mock S4), Bước 8 (`audit` & `ai_attribution`), `README.md` |
| **Vi Phúc Thịnh (`thinh`)** | `feat/prompt-runner-qa` | Bước 3 (`prompt` builder), Bước 4 (`prompts/` library), Bước 5 (`runner` ≥ 2 models), Bước 6 (`validator` + `schemas/`), Bước 7 (`qa` Test Oracle chiết khấu), ghép CLI chính |

---

## 2. User Stories & Acceptance Criteria (Bước 1 → Bước 8)

### US-01 — Input Guard (Bước 1 · Session 1)
- **User Story:** Là lập trình viên, tôi muốn hệ thống kiểm tra yêu cầu đầu vào trước khi xử lý để tránh gửi văn bản rỗng hoặc vượt quá giới hạn token/context.
- **Tiêu chí chấp nhận (AC):**
  - Từ chối input rỗng hoặc chỉ chứa khoảng trắng (`ok = False`).
  - Ước lượng số token cho cả tiếng Việt và tiếng Anh, từ chối nếu vượt `max_tokens` (mặc định `2000`) hoặc `max_tokens <= 0`.
  - Trả về `GuardResult(ok, token_count, max_tokens, reason)`.

### US-02 — Classify & Redact (Bước 2 · Session 3, 4)
- **User Story:** Là kỹ sư bảo mật, tôi muốn tự động phát hiện, che thông tin nhạy cảm (`REDACTED`) và chặn đứng các dữ liệu bí mật bị cấm (`BLOCKED`) trước khi gọi LLM.
- **Tiêu chí chấp nhận (AC):**
  - Phân loại đúng 3 trạng thái `SAFE`, `REDACTED`, `BLOCKED` trên đủ **10 mẫu mock S4** (`samples/s4_redaction_samples.json`).
  - Mẫu `REDACTED`: thay email, SĐT VN, API key/token, mật khẩu, IP nội bộ bằng placeholder (`[EMAIL_REDACTED]`, `[API_KEY_REDACTED]`, ...) và không bắt nhầm số thập phân (như `0.123456789`).
  - Mẫu `BLOCKED` (private key PEM, DB URI có credentials, AWS key, `CONFIDENTIAL`, CCCD, số thẻ 13–19 chữ số): trả về `sanitized_text = ""`, **dừng pipeline ngay**, không gọi LLM.

### US-03 — Prompt Builder (Bước 3 · Session 7)
- **User Story:** Là lập trình viên, tôi muốn hệ thống tự động đóng gói yêu cầu đã làm sạch vào khung chuẩn `Role / Context / Task` kèm delimiters để tăng chất lượng và giảm prompt injection.
- **Tiêu chí chấp nhận (AC):**
  - Chỉ nhận `sanitized_text` từ Bước 2, không nhận text gốc chưa lọc.
  - Kiểm tra biến bắt buộc; nếu thiếu hoặc thừa biến phải raise `ValueError`.
  - Trả về `BuiltPrompt(template_id, version, text)`.

### US-04 — Versioned Prompt Library (Bước 4 · Session 8)
- **User Story:** Là thành viên trong team, tôi muốn dùng lại bộ template prompt có đánh phiên bản cho 3 tác vụ `generate`, `debug`, `review` và so sánh được hiệu quả Before/After.
- **Tiêu chí chấp nhận (AC):**
  - Lưu tối thiểu **3 template có version** trong `prompts/` (hỗ trợ tải bản mới nhất khi `version=None`).
  - Có minh chứng so sánh đầu ra **Before / After** giữa weak prompt và R/C/T prompt.

### US-05 — Multi-Model Runner (Bước 5 · Session 2)
- **User Story:** Là kỹ sư đánh giá AI, tôi muốn chạy cùng một prompt trên ít nhất 2 model để so sánh độ chính xác và độ trễ.
- **Tiêu chí chấp nhận (AC):**
  - `run_models(prompt, models)` yêu cầu `len(models) >= 2`.
  - Ghi nhận `ModelOutput(model, raw_text, latency_ms, error)`; nếu 1 model lỗi thì lưu vào `error` và không làm dừng model còn lại.
  - Hỗ trợ model giả `mock:<tên>` đọc từ `samples/` để `uv run pytest` chạy offline ổn định.

### US-06 — Structured Output & JSON Validator (Bước 6 · Session 9)
- **User Story:** Là kỹ sư tích hợp, tôi muốn ép đầu ra về JSON đúng schema và tự động retry có giới hạn nếu JSON hỏng.
- **Tiêu chí chấp nhận (AC):**
  - Parse nghiêm ngặt toàn bộ `raw_text` là JSON thuần (từ chối rào Markdown ```` ```json ````).
  - Bắt đủ **4 loại lỗi**: `syntax`, `missing field`, `enum`, `length`.
  - Luồng lỗi: `Invalid JSON` → retry giới hạn (`max_retries`) → vẫn lỗi thì gắn **`REJECT`**.

### US-07 — QA/QC Gate & Discount Test Oracle (Bước 7 · Session 5, 6)
- **User Story:** Là QA Reviewer, tôi muốn tự động chạy code AI sinh ra với bộ test nghiệp vụ chiết khấu và phân loại kết quả rõ ràng thay vì tin tưởng mù quáng.
- **Tiêu chí chấp nhận (AC):**
  - Chạy code `generate`/`debug` trong subprocess có timeout.
  - Phủ đủ **7 mốc nghiệp vụ**: `999.999` (`0%`), `1.000.000` (`5%`), `5.000.000` (`10%`), `10.000.000` (`15%`), `holiday` (`01/01, 30/04, 01/05, 02/09` +5% khi `>= 1tr`), `cap 18%`, làm tròn xuống đến đồng, và `số âm` (báo lỗi).
  - `100%` lượt chạy được phân loại `Syntax / Logic` và gắn quyết định `ACCEPT / FIX / REJECT`.

### US-08 — Audit Log & AI Attribution (Bước 8 · Session 3)
- **User Story:** Là Mentor/Reviewer, tôi muốn mọi lượt chạy đều tự sinh báo cáo truy vết đầy đủ nhưng không làm rò rỉ dữ liệu nhạy cảm vào file log.
- **Tiêu chí chấp nhận (AC):**
  - Tự ghi `reports/audit_log.jsonl`, `reports/audit_summary.json` và `reports/redaction_report.json` từ chính pipeline (không viết tay).
  - Tuyệt đối **không lưu `original_text` hay `raw_text`** của model; tự động redact mọi chuỗi rò secret trong các trường log.
  - Ghi rõ AI Attribution: tool/model sử dụng, mục đích, và phần con người viết/sửa.

---

## 3. So sánh các phương án thiết kế (≥ 2 Approaches)

| Hạng mục | Phương án A (Đã chọn) | Phương án B (So sánh) | Lý do chọn |
| :--- | :--- | :--- | :--- |
| **Giao diện chạy** | **CLI bằng `uv run safe-ai-pipeline`** | Web app (Flask / Streamlit) | CLI chạy 1 lệnh gọn nhẹ, dễ tự động hóa và khớp quy trình chấm `clone → run → pytest`. |
| **Phát hiện & che dữ liệu mật** | **Rule-based Regex phân tầng `BLOCKED` / `REDACTED`** | Gọi LLM phụ để phân loại PII | Regex chạy cục bộ < 1ms, không gửi secret ra ngoài mạng, kiểm soát được 100% deterministic. |
| **Chạy test offline vs online** | **Hỗ trợ song song `mock:<name>` và model thật** | Chỉ gọi LLM API thật | `pytest` chạy nhanh, ổn định trong môi trường không có mạng/GPU, vẫn benchmark được model thật khi demo. |
