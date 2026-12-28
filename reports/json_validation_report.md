# Báo cáo JSON Schema

Sinh tự động bởi `safe-ai-pipeline demo --models cli_a:model-a,cli_b:model-b,groq:openai/gpt-oss-120b,groq:qwen/qwen3.8-27b` lúc 2026-12-28T04:09:52+00:00.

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
| safe_generate | cli_a:model-a | 1 | - | hợp lệ |
| safe_generate | cli_b:model-b | 1 | - | hợp lệ |
| safe_generate | groq:openai/gpt-oss-120b | 1 | - | hợp lệ |
| safe_generate | groq:qwen/qwen3.8-27b | 1 | - | hợp lệ |
| redacted_debug | cli_a:model-a | 1 | - | hợp lệ |
| redacted_debug | cli_b:model-b | 1 | - | hợp lệ |
| redacted_debug | groq:openai/gpt-oss-120b | 1 | - | hợp lệ |
| redacted_debug | groq:qwen/qwen3.8-27b | 1 | - | hợp lệ |
| safe_review | cli_a:model-a | 1 | - | hợp lệ |
| safe_review | cli_b:model-b | 1 | - | hợp lệ |
| safe_review | groq:openai/gpt-oss-120b | 1 | - | hợp lệ |
| safe_review | groq:qwen/qwen3.8-27b | 1 | - | hợp lệ |
