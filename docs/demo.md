# Kịch bản demo (3-5 phút) - Safe AI Coding Assistant Pipeline

Demo dạng video quay terminal: nhập 10 yêu cầu thô của bộ mẫu S4 vào CLI, pipeline chạy và in từng bước trong 8 bước. Bộ mẫu có đủ 3 tình huống bắt buộc của đề: `SAFE` (S4-01 đến S4-03), `REDACTED` (S4-04 đến S4-07), `BLOCKED` (S4-08 đến S4-10). Nội dung từng mẫu: [samples/README.md](../samples/README.md).

---

## 1. Chuẩn bị

```bash
uv sync
cp .env.example .env     # điền LLM_BASE_URL, LLM_API_KEY, LLM_MODELS (ít nhất 2 model)
uv run safe-ai-pipeline models
```

`models` phải báo từng model "có trên API". Chưa có key thì vẫn quay được bằng model giả: thêm `--mock` vào các lệnh dưới, báo cáo khi đó ghi vào `reports/mock/`.

---

## 2. Các lệnh trong video

| Thứ tự | Lệnh | Thời lượng gợi ý |
| :--- | :--- | :--- |
| 1 | `uv run safe-ai-pipeline demo --pace 1` | 2-3 phút: 10 yêu cầu, mỗi yêu cầu gõ dần yêu cầu gốc rồi in lần lượt 8 bước, cuối cùng in bảng tổng hợp và danh sách báo cáo |
| 2 | `uv run pytest -q --write-report` | 20 giây: bộ test tự động, ghi `reports/test_report.md` |
| 3 | `ls reports/` | 10 giây: bằng chứng do pipeline sinh |

Muốn video ngắn hơn thì chạy một mẫu mỗi loại: `uv run safe-ai-pipeline demo --samples S4-01,S4-04,S4-08 --pace 1`.

`--pace GIÂY` chỉ làm chậm phần hiển thị (gõ dần yêu cầu gốc, dừng giữa các bước) để người xem kịp đọc; kết quả và báo cáo giống hệt khi chạy không có `--pace`.

---

## 3. Điểm cần nói khi từng bước hiện ra

| Bước | Dòng trên màn hình | Ý chính |
| :--- | :--- | :--- |
| Yêu cầu gốc | `Yêu cầu gốc:` và các dòng `│` | Văn bản thô developer gửi vào, có thể chứa dữ liệu nhạy cảm (mock) |
| 1 | `[1] Input Guard  OK: 161/2.000 token` | Chặn yêu cầu rỗng hoặc vượt giới hạn token trước khi tốn lượt gọi model |
| 2 | `[2] Classify & Redact  REDACTED: đã che email x1` và dòng `→` | Model chỉ nhận bản đã che (`[EMAIL_REDACTED]`). Với `BLOCKED`, pipeline dừng ngay, không dựng prompt, không gọi model, chỉ ghi audit |
| 3-4 | `[3] Prompt Builder`, `[4] Prompt Library` | Prompt có khung Role / Context / Task, chèn luật chiết khấu và JSON Schema; template có version (`debug v1.0`) |
| 5 | `[5] Model Runner` | Cùng một prompt gửi song song cho các model, ghi thời gian từng model |
| 6 | `[6] JSON Schema` | Đầu ra phải là JSON đúng schema; sai thì gọi lại có giới hạn, vẫn sai thì `REJECT` |
| 7 | `[7] QA/QC Gate` | Code của model chạy trên 12 ca kiểm thử chiết khấu; phân loại Syntax / Logic; quyết định `ACCEPT` / `FIX` / `REJECT` |
| 8 | `[8] Audit` | Mỗi lần chạy ghi model, version prompt, quyết định, AI attribution; không lưu văn bản gốc |
| Cuối | `Tổng hợp 10 yêu cầu` | Mỗi mẫu một dòng: mong đợi, kết quả redact, quyết định của từng model; rồi tổng ACCEPT / FIX / REJECT theo model |

---

## 4. Bằng chứng sau khi quay

- `reports/redaction_report.json`: 10/10 mẫu S4 đúng trạng thái mong đợi.
- `reports/model_comparison.md`, `reports/qa_report.md`, `reports/json_validation_report.md`: so sánh model, QA 100% lần chạy, JSON Schema.
- `reports/audit_log.jsonl`, `reports/audit_summary.json`: nhật ký từng lần chạy.
- `reports/prompt_before_after.md`: before/after của Prompt Library, sinh bởi `uv run safe-ai-pipeline compare`.
- `reports/test_report.md`: kết quả bộ test.
