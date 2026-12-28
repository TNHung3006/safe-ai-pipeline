"""Entry point CLI cho Safe AI Coding Assistant Pipeline."""

import argparse
import os
import sys

USAGE = """safe-ai-pipeline <lệnh> [tùy chọn]

Lệnh:
  demo              chạy 10 yêu cầu mẫu S4 (samples/s4_samples.json) qua pipeline, in từng bước, sinh báo cáo
  run S4-xx         chạy một yêu cầu mẫu, ví dụ run S4-04
  run TASK [FILE]   chạy một yêu cầu của bạn; TASK là generate, debug hoặc review; không có FILE thì nhập trực tiếp
  compare           so sánh prompt v0.1 (before) với v1.0 (after) trên cùng các yêu cầu mẫu
  check FILE        kiểm một tệp đầu ra của model theo JSON Schema
  prompts           liệt kê Prompt Library
  models            xem cấu hình LLM API và kiểm model có trên API không

LLM API: mọi nhà cung cấp hỗ trợ chuẩn OpenAI Chat Completions. Đặt LLM_BASE_URL, LLM_API_KEY,
LLM_MODELS (ít nhất 2 model-id) trong .env (mẫu: .env.example) hoặc làm biến môi trường.
Chưa cấu hình thì demo/run/compare tự chạy bằng model giả (offline) và báo rõ; --mock để chủ động chạy offline.
Tùy chọn của từng lệnh: safe-ai-pipeline <lệnh> -h
Ví dụ:
  safe-ai-pipeline demo --mock
  safe-ai-pipeline demo --samples S4-01,S4-04,S4-08 --pace 1
  safe-ai-pipeline run S4-04
  safe-ai-pipeline run debug yeu_cau.txt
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


def _non_negative(cast):
    def parse(value: str):
        try:
            number = cast(value)
        except ValueError:
            raise argparse.ArgumentTypeError(f"'{value}' không phải số") from None
        if number < 0:
            raise argparse.ArgumentTypeError("không được âm")
        return number
    return parse


def read_file(parser, pipeline, name: str) -> str:
    try:
        return pipeline.resolve(name).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as e:
        parser.error(f"không đọc được tệp {name}: {getattr(e, 'strerror', None) or e}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="safe-ai-pipeline", usage=USAGE, add_help=True)
    parser.format_help = lambda: "usage: " + USAGE
    sub = parser.add_subparsers(dest="cmd", metavar="", prog="safe-ai-pipeline")
    p_demo = sub.add_parser("demo", help="chạy 10 yêu cầu mẫu S4 qua pipeline và sinh báo cáo")
    p_run = sub.add_parser("run", help="chạy một yêu cầu: mẫu S4-xx, hoặc TASK kèm tệp hay nhập trực tiếp")
    p_run.add_argument("target", metavar="S4-xx|TASK", help="mã mẫu (S4-01 ... S4-10) hoặc generate, debug, review")
    p_run.add_argument("file", nargs="?", help="tệp chứa yêu cầu; bỏ trống hoặc '-' để nhập trực tiếp")
    p_run.add_argument("--version", help="version template, mặc định bản mới nhất")
    p_cmp = sub.add_parser("compare", help="so sánh prompt v0.1 và v1.0")
    for p in (p_demo, p_run, p_cmp):
        p.add_argument("--mock", action="store_true", help="dùng model giả, chạy offline, không cần key")
        p.add_argument("--models", type=_models, help="thay LLM_MODELS cho lần chạy này, ví dụ model-a,model-b")
        p.add_argument("--reports-dir", help="nơi ghi báo cáo; mặc định reports/ (với --mock là reports/mock/)")
    for p in (p_demo, p_run):
        p.add_argument("--max-retries", type=_non_negative(int), default=1,
                       help="số lần gọi lại khi đầu ra sai schema (mặc định 1)")
        p.add_argument("--pace", type=_non_negative(float), default=0.0, metavar="GIÂY",
                       help="dừng giữa các bước và gõ dần yêu cầu gốc, dùng khi trình bày (mặc định 0)")
    p_demo.add_argument("--samples", type=_models, metavar="S4-xx,...", help="chỉ chạy các mẫu này")
    p_check = sub.add_parser("check", help="kiểm một tệp đầu ra theo JSON Schema")
    p_check.add_argument("file")
    sub.add_parser("prompts", help="liệt kê Prompt Library")
    p_models = sub.add_parser("models", help="xem cấu hình LLM API và kiểm model có trên API không")
    p_models.add_argument("--all", action="store_true", help="in mọi model-id mà API cung cấp")
    return parser


def read_request(parser, args, pipeline) -> tuple[str, str, str, str | None]:
    """Trả (task, text, tiêu đề, mức mong đợi) cho lệnh run."""
    sample = pipeline.find_sample(args.target)
    if sample:
        if args.file:
            parser.error("chạy mẫu S4 thì không cần FILE")
        return sample["task"], sample["input"], f"{sample['id']}  task {sample['task']}", sample["expected_status"]
    if args.target not in ("generate", "debug", "review"):
        parser.error(f"'{args.target}' không phải mã mẫu (S4-01 ... S4-10) hay task (generate, debug, review)")
    if args.file and args.file != "-":
        return args.target, read_file(parser, pipeline, args.file), f"{args.target}  {args.file}", None
    if sys.stdin.isatty():
        end = "Ctrl-Z rồi Enter" if os.name == "nt" else "Ctrl-D"
        print(f"Nhập yêu cầu (kết thúc bằng {end}):", file=sys.stderr)
    text = sys.stdin.read()
    if not text.strip():
        parser.error("yêu cầu rỗng")
    return args.target, text, f"{args.target}  nhập trực tiếp", None


def main(argv: list[str] | None = None) -> int:
    from safe_ai_pipeline import display, pipeline, reports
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
        vr = validate_output(read_file(parser, pipeline, args.file))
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
    printer = display.StepPrinter(pace=getattr(args, "pace", 0.0))
    printer.line(printer.c("Model: ", "1") + ", ".join(models))

    if args.cmd == "run":
        task, text, title, expected = read_request(parser, args, pipeline)
        printer.header(title, f"mong đợi {expected}" if expected else "")
        printer.raw_input(text)
        pipeline.run_request(task, text, models, scenario=args.target if expected else None, version=args.version,
                             reports_dir=reports_dir, max_retries=args.max_retries, on_step=printer)
        return 0

    command = "safe-ai-pipeline " + " ".join(argv if argv is not None else sys.argv[1:])
    if args.cmd == "demo":
        def on_sample(sample: dict):
            printer.header(sample["id"], f"task {sample['task']} · mong đợi {sample['expected_status']} · "
                                         f"{sample['description']}")
            printer.raw_input(sample["input"])
            return printer

        printer.line(f"Chạy các yêu cầu mẫu S4 trong {display.shown_path(pipeline.SAMPLES_FILE)} qua 8 bước của pipeline.")
        results = pipeline.run_demo(models, reports_dir, args.max_retries, only=args.samples, on_sample=on_sample)
        if not results:
            parser.error("không có mẫu nào khớp --samples")
        written = reports.write_demo_reports(results, models, reports_dir, command)
        display.summary(results, models, printer)
    else:
        results = pipeline.run_prompt_comparison(models, reports_dir)
        for res in results:
            display.compact(res, printer)
        written = reports.write_prompt_reports(results, reports_dir, command)
    printer.line()
    printer.line(printer.c("Báo cáo:", "1"))
    for path in written:
        printer.line(f"  {display.shown_path(path)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
