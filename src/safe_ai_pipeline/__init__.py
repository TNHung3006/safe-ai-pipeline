"""Entry point CLI cho Safe AI Coding Assistant Pipeline."""

import argparse
import os
import sys

USAGE = """safe-ai-pipeline <lệnh> [tùy chọn]

Lệnh:
  demo              chạy 4 tình huống mẫu (safe, redacted, blocked, review) và sinh báo cáo
  run TASK FILE     chạy một yêu cầu; TASK là generate, debug hoặc review
  compare           so sánh prompt v0.1 (before) với v1.0 (after) trên cùng đầu vào
  check FILE        kiểm một tệp đầu ra của model theo JSON Schema
  prompts           liệt kê Prompt Library
  models            liệt kê model mặc định và provider trong llm_config.toml

Model lấy từ llm_config.toml. Thêm --mock để chạy offline bằng model giả, không cần key.
Nếu chưa cấu hình LLM API (chưa có key), demo/run/compare tự chạy bằng model giả và báo rõ.
Tùy chọn của từng lệnh: safe-ai-pipeline <lệnh> -h
Ví dụ:
  safe-ai-pipeline demo --mock
  safe-ai-pipeline run debug samples/requests/debug_discount_redacted.txt
"""


def _models(value: str) -> list[str]:
    return [m.strip() for m in value.split(",") if m.strip()]


def _shown_path(path) -> str:
    try:
        return os.path.relpath(path)
    except ValueError:  # Windows: khác ổ đĩa với thư mục hiện tại
        return str(path)


def _json_cell(v: dict) -> str:
    if not v["ok"]:
        return f"lỗi {','.join(v['error_types'])}"
    if v["attempts"] > 1:
        return f"hợp lệ sau {v['attempts']} lần ({','.join(v['first_error_types'])})"
    return "hợp lệ"


def show_result(res: dict, source: str | None = None) -> None:
    """In kết quả một yêu cầu theo 8 bước của pipeline."""
    name = res["scenario"] or res["task"]
    print(f"\n{name}  (task {res['task']}{', ' + source if source else ''})")
    g = res["guard"]
    if not g["ok"]:
        print(f"  [1]   Input Guard  DỪNG: {g['reason']}. Không gọi model. Đã ghi audit.")
        return
    print(f"  [1]   Input Guard  OK, {g['token_count']}/{g['max_tokens']} token")
    red = res["redaction"]
    found = ", ".join(f"{f['kind']} x{f['count']}" for f in red["findings"])
    if red["status"] == "BLOCKED":
        print(f"  [2]   Redact       BLOCKED: {found}")
        print("        Dừng pipeline, không gọi model. Đã ghi audit.")
        return
    print(f"  [2]   Redact       {red['status']}" + (f": đã che {found}" if found else ", không có dữ liệu nhạy cảm"))
    print(f"  [3-4] Prompt       {res['prompt']['template_id']} v{res['prompt']['version']}")
    width = max(len(r["model"]) for r in res["runs"])
    print(f"  [5-7] Model, JSON Schema, QA")
    print(f"        {'model'.ljust(width)}  {'thời gian':>9}  {'JSON':<26}  {'QA':>5}  quyết định")
    for run in res["runs"]:
        v, q, m = run["validation"], run["qa"], run["model_info"]
        note = f" ({q['failures'][0]})" if q["failures"] else ""
        latency = f"{m['latency_ms'] / 1000:.1f}s"
        print(f"        {run['model'].ljust(width)}  {latency:>9}  {_json_cell(v):<26}  "
              f"{q['passed']:>2}/{q['total']:<2}  {q['decision']}{note}")
    print(f"  [8]   Audit        đã ghi {len(res['runs'])} bản ghi")


def show_summary(results: list[dict]) -> None:
    counts: dict[str, dict[str, int]] = {}
    for res in results:
        for run in res["runs"]:
            c = counts.setdefault(run["model"], {"ACCEPT": 0, "FIX": 0, "REJECT": 0})
            c[run["qa"]["decision"]] += 1
    if not counts:
        return
    print("\nTổng hợp (ACCEPT / FIX / REJECT):")
    for model, c in counts.items():
        print(f"  {model}: {c['ACCEPT']} / {c['FIX']} / {c['REJECT']}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="safe-ai-pipeline", usage=USAGE, add_help=True)
    parser.format_help = lambda: "usage: " + USAGE
    sub = parser.add_subparsers(dest="cmd", metavar="", prog="safe-ai-pipeline")
    p_demo = sub.add_parser("demo", help="chạy 4 tình huống mẫu và sinh báo cáo")
    p_run = sub.add_parser("run", help="chạy một yêu cầu")
    p_run.add_argument("task", choices=["generate", "debug", "review"], help="loại yêu cầu")
    p_run.add_argument("file", help="tệp văn bản chứa yêu cầu")
    p_run.add_argument("--version", help="version template, mặc định bản mới nhất")
    p_cmp = sub.add_parser("compare", help="so sánh prompt v0.1 và v1.0")
    for p in (p_demo, p_run, p_cmp):
        p.add_argument("--mock", action="store_true", help="dùng model giả, chạy offline, không cần key")
        p.add_argument("--models", type=_models, help="thay model mặc định, ví dụ groq:a,groq:b")
        p.add_argument("--reports-dir", help="nơi ghi báo cáo; mặc định reports/ (với --mock là reports/mock/)")
    for p in (p_demo, p_run):
        p.add_argument("--max-retries", type=int, default=1, help="số lần gọi lại khi đầu ra sai schema (mặc định 1)")
    p_check = sub.add_parser("check", help="kiểm một tệp đầu ra theo JSON Schema")
    p_check.add_argument("file")
    sub.add_parser("prompts", help="liệt kê Prompt Library")
    p_models = sub.add_parser("models", help="liệt kê model trong llm_config.toml")
    p_models.add_argument("--remote", metavar="PROVIDER", help="hỏi API của provider danh sách model-id")
    return parser


def main(argv: list[str] | None = None) -> int:
    from safe_ai_pipeline import pipeline, reports
    from safe_ai_pipeline.paths import REPORTS_DIR
    from safe_ai_pipeline.prompt import list_templates
    from safe_ai_pipeline.runner import api, is_mock
    from safe_ai_pipeline.validator import validate_output

    parser = build_parser()
    args = parser.parse_args(argv)
    if args.cmd is None:
        parser.print_usage()
        return 2

    if args.cmd == "prompts":
        for e in list_templates():
            print(f"{e['template_id']:<9} v{e['version']:<4} {e['stage']:<6} {e['file']:<20} {e['note']}")
        return 0
    if args.cmd == "models":
        if args.remote:
            providers = api.load_providers()
            if args.remote not in providers:
                parser.error(f"provider '{args.remote}' chưa khai báo trong {api.config_path().name}")
            for model_id in api.list_models(providers[args.remote]):
                print(f"{args.remote}:{model_id}")
            return 0
        print(f"Cấu hình: {api.config_path().name}")
        print("Model mặc định: " + (", ".join(api.default_models()) or "(chưa có)"))
        for name, cfg in api.load_providers().items():
            print(f"Provider {name}: {cfg.get('base_url')}")
        problems = api.check_models(api.default_models())
        for p in problems:
            print(f"Lỗi: {p}")
        return 1 if problems else 0
    if args.cmd == "check":
        vr = validate_output(pipeline.resolve(args.file).read_text(encoding="utf-8"))
        print("Hợp lệ theo schema." if vr.ok else "Không hợp lệ:\n" + "\n".join(f"  {e}" for e in vr.errors))
        return 0 if vr.ok else 1

    models = pipeline.MOCK_MODELS if args.mock else (args.models or api.default_models())
    if not args.mock and not args.models and (len(set(models)) < 2 or api.check_models(models)):
        reason = "; ".join(api.check_models(models)) or "chưa khai báo đủ 2 model"
        print(f"Chưa cấu hình LLM API ({reason}).\n"
              "Chạy bằng model giả (offline). Để dùng LLM API: tạo llm_config.toml từ llm_config.example.toml "
              "và đặt key trong .env.", file=sys.stderr)
        models = pipeline.MOCK_MODELS
    if len(set(models)) < 2:
        parser.error(f"cần ít nhất 2 model khác nhau; khai báo 'models' trong {api.config_path().name} "
                     "hoặc chạy với --mock")
    problems = api.check_models(models)
    if problems:
        parser.error("chưa cấu hình được LLM API:\n  " + "\n  ".join(problems)
                     + "\nTạo llm_config.toml từ llm_config.example.toml, đặt key trong .env, hoặc chạy với --mock.")
    reports_dir = args.reports_dir or str(REPORTS_DIR / "mock" if all(map(is_mock, models)) else REPORTS_DIR)
    print("Model: " + ", ".join(models))

    if args.cmd == "run":
        text = pipeline.resolve(args.file).read_text(encoding="utf-8")
        res = pipeline.run_request(args.task, text, models, version=args.version,
                                   reports_dir=reports_dir, max_retries=args.max_retries)
        show_result(res, args.file)
        print(f"\nAudit: {_shown_path(os.path.join(reports_dir, 'audit_log.jsonl'))}")
        return 0

    command = "safe-ai-pipeline " + " ".join(argv if argv is not None else sys.argv[1:])
    if args.cmd == "demo":
        results = pipeline.run_demo(models, reports_dir, args.max_retries)
        for res in results:
            show_result(res, res["input"])
        written = reports.write_demo_reports(results, models, reports_dir, command)
    else:
        results = pipeline.run_prompt_comparison(models, reports_dir)
        for res in results:
            show_result(res, res["input"])
        written = reports.write_prompt_reports(results, reports_dir, command)
    show_summary(results)
    print("\nBáo cáo:")
    for path in written:
        print(f"  {_shown_path(path)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
