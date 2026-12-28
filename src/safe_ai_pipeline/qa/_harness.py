"""Chạy trong subprocess riêng: nạp code của model, gọi calculate_discount với từng ca, in JSON."""

import json
import sys


def main() -> None:
    code_path, cases_path = sys.argv[1], sys.argv[2]
    namespace: dict = {"__name__": "model_code"}
    exec(compile(open(code_path, encoding="utf-8").read(), "model_code.py", "exec"), namespace)
    fn = namespace.get("calculate_discount")
    if not callable(fn):
        print(json.dumps({"fatal": "calculate_discount is not defined"}))
        return
    results = []
    for name, value, date in json.load(open(cases_path, encoding="utf-8")):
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
