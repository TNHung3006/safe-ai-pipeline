# samples/

Toàn bộ là dữ liệu mock, không có dữ liệu thật.

| Tệp | Dùng ở bước | Nội dung |
| :--- | :--- | :--- |
| `s4_samples.json` | 1-8, toàn pipeline | 10 yêu cầu thô của bộ mẫu S4, cùng bài toán chiết khấu: 3 `SAFE`, 4 `REDACTED`, 3 `BLOCKED`. Mỗi mẫu có `id`, `task` (`generate`, `debug`, `review`), `expected_status`, `description`, `input`. Lệnh `demo` chạy cả 10 mẫu; `run S4-xx` chạy một mẫu; báo cáo redaction kiểm 10/10 mẫu |
| `json_fixtures/` | 6, JSON Schema | 6 đầu ra mẫu của model: `valid.json` và 5 tệp lỗi (`syntax_error.txt`, `markdown_fence.txt`, `missing_field.json`, `enum_error.json`, `length_error.json`), để chứng minh validator bắt đủ 4 loại lỗi |
| `mock_models.json` | 5, Model Runner | Câu trả lời có sẵn của model giả `mock:correct`, `mock:buggy`, `mock:fence_then_ok`, `mock:invalid`, dùng cho test và khi chưa cấu hình LLM API |

Mẫu `debug` và `review` có đoạn code chiết khấu cố ý sai, để model có lỗi thật cần sửa và bước QA chấm được kết quả.
