"""Entry point CLI cho Safe AI Coding Assistant Pipeline."""

import argparse
import os
import sys


def _models(value: str) -> list[str]:
    return [m.strip() for m in value.split(",") if m.strip()]


def _print_result(res: dict) -> None:
    """In từng bước của pipeline, mỗi dòng một bước."""
    g = res["guard"]
    print(f"== {res['scenario'] or res['task']}\ttask={res['task']}")
    print(f"guard\t{'ok' if g['ok'] else 'stop'}\ttokens={g['token_count']}/{g['max_tokens']}"
          + (f"\t{g['reason']}" if g["reason"] else ""))
    if res["stopped_at"] == "guard":
        print("result\tstopped_at=guard\tmodel_calls=0")
        return
    red = res["redaction"]
    found = ",".join(f"{f['kind']}x{f['count']}" for f in red["findings"]) or "-"
    print(f"redact\t{red['status']}\t{found}")
    if res["stopped_at"] == "redact":
        print("result\tstopped_at=redact\tmodel_calls=0")
        return
    print(f"prompt\t{res['prompt']['template_id']} v{res['prompt']['version']}")
    for run in res["runs"]:
        v, q, m = run["validation"], run["qa"], run["model_info"]
        first = ",".join(v["first_error_types"]) or "-"
        print(f"model\t{run['model']}\t{m['latency_ms'] / 1000:.1f}s\tjson={'ok' if v['ok'] else 'fail'}"
              f"\tattempts={v['attempts']}\tfirst_errors={first}\tqa={q['passed']}/{q['total']}\t{q['decision']}")


def main(argv: list[str] | None = None) -> int:
    from safe_ai_pipeline import pipeline, reports
    from safe_ai_pipeline.paths import REPORTS_DIR
    from safe_ai_pipeline.prompt import list_templates
    from safe_ai_pipeline.validator import validate_output

    parser = argparse.ArgumentParser(prog="safe-ai-pipeline", description="Safe AI Coding Assistant Pipeline")
    sub = parser.add_subparsers(dest="cmd", required=True)
    models_help = "danh sách model, cách nhau bởi dấu phẩy, ví dụ cli_a:model-a,cli_b:model-b"

    p_demo = sub.add_parser("demo", help="chạy các tình huống safe / redacted / blocked và sinh reports/")
    p_run = sub.add_parser("run", help="chạy một yêu cầu")
    p_run.add_argument("--task", required=True, choices=["generate", "debug", "review"])
    p_run.add_argument("--input", required=True, help="tệp văn bản chứa yêu cầu")
    p_run.add_argument("--version", help="version template, mặc định bản mới nhất")
    p_cmp = sub.add_parser("compare-prompts", help="so sánh các version template (before/after)")
    for p in (p_demo, p_run, p_cmp):
        p.add_argument("--models", type=_models, default=pipeline.DEFAULT_MODELS, help=models_help)
        p.add_argument("--reports-dir", default=None,
                       help="mặc định reports/; nếu mọi model đều là mock thì reports/mock/ để không ghi đè bằng chứng thật")
    for p in (p_demo, p_run):
        p.add_argument("--max-retries", type=int, default=1)
    p_val = sub.add_parser("validate", help="kiểm một tệp đầu ra theo JSON Schema")
    p_val.add_argument("file")
    sub.add_parser("templates", help="liệt kê Prompt Library")
    p_api = sub.add_parser("api-models", help="liệt kê model của một provider trong llm_config.toml")
    p_api.add_argument("provider")

    args = parser.parse_args(argv)
    command = "safe-ai-pipeline " + " ".join(argv if argv is not None else sys.argv[1:])

    if args.cmd == "templates":
        for e in list_templates():
            print(f"{e['template_id']}\tv{e['version']}\t{e['stage']}\t{e['file']}")
        return 0
    if args.cmd == "api-models":
        from safe_ai_pipeline.runner import api

        providers = api.load_providers()
        if args.provider not in providers:
            parser.error(f"provider {args.provider!r} not in {api.config_path().name}")
        for model_id in api.list_models(providers[args.provider]):
            print(f"{args.provider}:{model_id}")
        return 0
    if args.cmd == "validate":
        vr = validate_output(pipeline.resolve(args.file).read_text(encoding="utf-8"))
        print("ok" if vr.ok else "\n".join(vr.errors))
        return 0 if vr.ok else 1
    if len(set(args.models)) < 2:
        parser.error("--models needs at least 2 different models")
    if args.reports_dir is None:
        all_mock = all(m.startswith("mock:") for m in args.models)
        args.reports_dir = str(REPORTS_DIR / "mock" if all_mock else REPORTS_DIR)
    if args.cmd == "run":
        text = pipeline.resolve(args.input).read_text(encoding="utf-8")
        res = pipeline.run_request(args.task, text, args.models, version=args.version,
                                   reports_dir=args.reports_dir, max_retries=args.max_retries)
        _print_result(res)
        return 0
    if args.cmd == "demo":
        results = pipeline.run_demo(args.models, args.reports_dir, args.max_retries)
        for res in results:
            _print_result(res)
        written = reports.write_demo_reports(results, args.models, args.reports_dir, command)
    else:
        results = pipeline.run_prompt_comparison(args.models, args.reports_dir)
        for res in results:
            _print_result(res)
        written = reports.write_prompt_reports(results, args.reports_dir, command)
    for path in written:
        try:
            shown = os.path.relpath(path)
        except ValueError:  # Windows: reports-dir nằm khác ổ đĩa với thư mục hiện tại
            shown = str(path)
        print(f"report\t{shown}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
