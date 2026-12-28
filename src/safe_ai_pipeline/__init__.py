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
  models            xem cấu hình LLM API và kiểm model có trên API không

LLM API: mọi nhà cung cấp hỗ trợ chuẩn OpenAI Chat Completions. Đặt LLM_BASE_URL, LLM_API_KEY,
LLM_MODELS (ít nhất 2 model-id) trong .env (mẫu: .env.example) hoặc làm biến môi trường.
Chưa cấu hình thì demo/run/compare tự chạy bằng model giả (offline) và báo rõ; --mock để chủ động chạy offline.
Tùy chọn của từng lệnh: safe-ai-pipeline <lệnh> -h
Ví dụ:
  safe-ai-pipeline demo --mock
  safe-ai-pipeline run debug samples/requests/debug_discount_redacted.txt
"""


SETUP_HINT = "Để dùng LLM API: cp .env.example .env rồi điền LLM_BASE_URL, LLM_API_KEY, LLM_MODELS."


def config_problems(api, models: list[str]) -> list[str]:
    problems = api.check_models(models or ["model-id"])  # chưa có model vẫn kiểm LLM API mặc định
    if len(set(models)) < 2:
        problems.append("LLM_MODELS cần ít nhất 2 model-id khác nhau")
    return problems


def _is_mock(model: str) -> bool:
    return model.startswith("mock:")


def show_models(api, list_all: bool = False) -> int:
    """In cấu hình LLM API (không in key) và kiểm từng model có trong danh sách /models của API không."""
    models = api.default_models()
    source = api.models_source()
    print("Model: " + (", ".join(models) or "(chưa đặt LLM_MODELS)") + (f"  (lấy từ {source})" if source else ""))
    try:
        eps = api.endpoints()
        groups: dict[str, list[str]] = {"": []} | {name: [] for name in eps if name}
        for m in models:
            if not _is_mock(m):
                name, _, model_id = api.resolve(m)
                groups[name].append(model_id)
    except RuntimeError as e:
        print(f"Lỗi cấu hình: {e}")
        return 1
    for name, ids in groups.items():
        cfg = eps[name]
        title = "LLM API mặc định" if not name else f"Provider {name}"
        if not cfg.get("base_url"):
            print(f"{title}: chưa đặt {'LLM_BASE_URL' if not name else 'base_url'}")
            continue
        try:
            key_state = "có key" if api.resolve_key(cfg.get("api_key", "")) else "không dùng key"
        except RuntimeError as e:
            print(f"{title}: {cfg['base_url']}, lỗi key: {e}")
            continue
        print(f"{title}: {api.base_url(cfg)}, {key_state}")
        try:
            remote = api.list_models(cfg)
        except RuntimeError as e:
            print(f"  không lấy được danh sách model của API ({e})")
            continue
        for model_id in ids:
            print(f"  {model_id}: " + ("có trên API" if model_id in remote else "không thấy trong danh sách /models của API"))
        if list_all:
            print("  API có " + str(len(remote)) + " model: " + ", ".join(remote))
    problems = config_problems(api, models)
    for p in problems:
        print(f"Lỗi: {p}")
    if problems:
        print(SETUP_HINT)
    return 1 if problems else 0


def _models(value: str) -> list[str]:
    return [m.strip() for m in value.split(",") if m.strip()]


def _shown_path(path) -> str:
    try:
        rel = os.path.relpath(path)
    except ValueError:  # Windows: khác ổ đĩa với thư mục hiện tại
        return str(path)
    return str(path) if rel.startswith("..") else rel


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
    print(f"        {'model'.ljust(width)}  {'thời gian':>9}  {'JSON':<31}  {'QA':>5}  quyết định")
    for run in res["runs"]:
        v, q, m = run["validation"], run["qa"], run["model_info"]
        note = f" ({q['failures'][0]})" if q["failures"] else ""
        latency = f"{m['latency_ms'] / 1000:.1f}s"
        print(f"        {run['model'].ljust(width)}  {latency:>9}  {_json_cell(v):<31}  "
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
        p.add_argument("--models", type=_models, help="thay LLM_MODELS cho lần chạy này, ví dụ model-a,model-b")
        p.add_argument("--reports-dir", help="nơi ghi báo cáo; mặc định reports/ (với --mock là reports/mock/)")
    for p in (p_demo, p_run):
        p.add_argument("--max-retries", type=int, default=1, help="số lần gọi lại khi đầu ra sai schema (mặc định 1)")
    p_check = sub.add_parser("check", help="kiểm một tệp đầu ra theo JSON Schema")
    p_check.add_argument("file")
    sub.add_parser("prompts", help="liệt kê Prompt Library")
    p_models = sub.add_parser("models", help="xem cấu hình LLM API và kiểm model có trên API không")
    p_models.add_argument("--all", action="store_true", help="in mọi model-id mà API cung cấp")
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
        return show_models(api, args.all)
    if args.cmd == "check":
        vr = validate_output(pipeline.resolve(args.file).read_text(encoding="utf-8"))
        print("Hợp lệ theo schema." if vr.ok else "Không hợp lệ:\n" + "\n".join(f"  {e}" for e in vr.errors))
        return 0 if vr.ok else 1

    models = pipeline.MOCK_MODELS if args.mock else (args.models or api.default_models())
    problems = [] if args.mock else config_problems(api, models)
    if problems and not args.models:
        print(f"Chưa cấu hình LLM API ({'; '.join(problems)}).\n"
              f"Chạy bằng model giả (offline). {SETUP_HINT}", file=sys.stderr)
        models, problems = pipeline.MOCK_MODELS, []
    if problems:
        parser.error("chưa cấu hình được LLM API:\n  " + "\n  ".join(problems) + f"\n{SETUP_HINT} Hoặc chạy với --mock.")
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
