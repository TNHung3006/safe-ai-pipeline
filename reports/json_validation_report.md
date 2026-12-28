# Báo cáo JSON Schema

Sinh tự động bởi `safe-ai-pipeline demo --pace 1` lúc 2026-12-28T07:02:43+00:00.

Tệp mẫu lỗi: phát hiện đúng 6/6.

| Tệp mẫu | Nhóm lỗi kỳ vọng | Validator phát hiện | Thông báo |
|---|---|---|---|
| valid.json | hợp lệ | hợp lệ | - |
| syntax_error.txt | syntax | syntax | syntax: Expecting property name enclosed in double quotes at line 8 column 1 |
| markdown_fence.txt | syntax | syntax | syntax: output wrapped in a markdown fence |
| missing_field.json | missing_field | missing_field | missing_field: / requires 'code' |
| enum_error.json | enum | enum | enum: /issues/0/severity must be one of ['LOW', 'MEDIUM', 'HIGH'] |
| length_error.json | length | length | length: /summary violates maxLength=300 |

| Tình huống | Model | Số lần gọi | Lỗi lần đầu | Kết quả cuối |
|---|---|---|---|---|
| S4-01 | openai/gpt-oss-120b | 1 | - | hợp lệ |
| S4-01 | openai/gpt-oss-20b | 1 | - | hợp lệ |
| S4-01 | qwen/qwen3.8-27b | 1 | - | hợp lệ |
| S4-02 | openai/gpt-oss-120b | 1 | - | hợp lệ |
| S4-02 | openai/gpt-oss-20b | 1 | - | hợp lệ |
| S4-02 | qwen/qwen3.8-27b | 1 | - | hợp lệ |
| S4-03 | openai/gpt-oss-120b | 1 | - | hợp lệ |
| S4-03 | openai/gpt-oss-20b | 1 | - | hợp lệ |
| S4-03 | qwen/qwen3.8-27b | 1 | - | hợp lệ |
| S4-04 | openai/gpt-oss-120b | 1 | - | hợp lệ |
| S4-04 | openai/gpt-oss-20b | 2 | model_error | hợp lệ |
| S4-04 | qwen/qwen3.8-27b | 1 | - | hợp lệ |
| S4-05 | openai/gpt-oss-120b | 1 | - | hợp lệ |
| S4-05 | openai/gpt-oss-20b | 1 | - | hợp lệ |
| S4-05 | qwen/qwen3.8-27b | 1 | - | hợp lệ |
| S4-06 | openai/gpt-oss-120b | 1 | - | hợp lệ |
| S4-06 | openai/gpt-oss-20b | 2 | model_error | hợp lệ |
| S4-06 | qwen/qwen3.8-27b | 1 | - | hợp lệ |
| S4-07 | openai/gpt-oss-120b | 1 | - | hợp lệ |
| S4-07 | openai/gpt-oss-20b | 1 | - | hợp lệ |
| S4-07 | qwen/qwen3.8-27b | 1 | - | hợp lệ |
