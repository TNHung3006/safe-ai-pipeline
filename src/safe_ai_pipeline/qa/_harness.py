"""Chạy trong subprocess riêng: nạp code của model, gọi calculate_discount với từng ca, in JSON."""

import json
import sys

# Lớp chặn thứ hai, phòng khi code lọt qua kiểm tĩnh: không tạo tiến trình con, không ghi tệp,
# giới hạn bộ nhớ và thời gian CPU. Chỉ có trên Linux/macOS; Windows không có module resource.
LIMITS = (("RLIMIT_NPROC", 0), ("RLIMIT_FSIZE", 0), ("RLIMIT_AS", 1 << 30), ("RLIMIT_CPU", 15))


def limit_resources() -> None:
    try:
        import resource
    except ImportError:
        return
    for name, value in LIMITS:
        if hasattr(resource, name):
            try:
                resource.setrlimit(getattr(resource, name), (value, value))
            except (ValueError, OSError):
                pass


def main() -> None:
    code_path, cases_path = sys.argv[1], sys.argv[2]
    code = open(code_path, encoding="utf-8").read()
    cases = json.load(open(cases_path, encoding="utf-8"))
    limit_resources()
    namespace: dict = {"__name__": "model_code"}
    exec(compile(code, "model_code.py", "exec"), namespace)
    fn = namespace.get("calculate_discount")
    if not callable(fn):
        print(json.dumps({"fatal": "calculate_discount is not defined"}))
        return
    results = []
    for name, value, date in cases:
        try:
            got = fn(value, date)
            got = got if isinstance(got, (int, float)) and not isinstance(got, bool) else repr(got)[:40]
        except ValueError:
            got = "ValueError"
        except Exception as e:  # noqa: BLE001
            got = f"{type(e).__name__}"
        results.append({"name": name, "got": got})
    print(json.dumps({"results": results}))


if __name__ == "__main__":
    main()
