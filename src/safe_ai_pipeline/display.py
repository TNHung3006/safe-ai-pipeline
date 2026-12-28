"""In tiến trình pipeline theo từng bước cho CLI."""

import os
import shutil
import sys
import textwrap
import time

STEP = {
    "guard": "[1] Input Guard",
    "redact": "[2] Classify & Redact",
    "builder": "[3] Prompt Builder",
    "library": "[4] Prompt Library",
    "models": "[5] Model Runner",
    "validation": "[6] JSON Schema",
    "qa": "[7] QA/QC Gate",
    "audit": "[8] Audit",
}
LABEL_W = 23
WIDTH = 100
DECISION_COLOR = {"ACCEPT": "32", "FIX": "33", "REJECT": "31"}
STATUS_COLOR = {"SAFE": "32", "REDACTED": "33", "BLOCKED": "31"}
ERROR_CLASS = {"NONE": "", "SYNTAX": "Syntax", "LOGIC": "Logic"}


def use_color(stream) -> bool:
    if os.environ.get("NO_COLOR") or not getattr(stream, "isatty", lambda: False)():
        return False
    if os.name == "nt":
        os.system("")  # bật mã màu ANSI trên console Windows
    return True


def _num(n: int) -> str:
    return f"{n:,}".replace(",", ".")


def shown_path(path) -> str:
    try:
        rel = os.path.relpath(path)
    except ValueError:  # Windows: khác ổ đĩa với thư mục hiện tại
        return str(path)
    return str(path) if rel.startswith("..") else rel


class StepPrinter:
    """Nhận sự kiện on_step(stage, data) từ pipeline và in ngay từng bước. pace > 0: dừng giữa các bước, gõ dần
    yêu cầu gốc (dùng khi trình bày)."""

    def __init__(self, pace: float = 0.0, stream=None):
        self.out = stream or sys.stdout
        self.pace = pace
        self.color = use_color(self.out)
        self.width = 0
        self.cols = max(60, shutil.get_terminal_size((120, 36)).columns)

    def c(self, text: str, code: str) -> str:
        return f"\033[{code}m{text}\033[0m" if self.color else text

    def line(self, text: str = "") -> None:
        print(text, file=self.out, flush=True)

    def pause(self, factor: float = 1.0) -> None:
        if self.pace:
            time.sleep(self.pace * factor)

    def step(self, key: str, text: str = "") -> None:
        self.line(self.c(STEP[key].ljust(LABEL_W), "1;36") + text)

    def sub(self, text: str) -> None:
        self.line((" " * 6 + text).rstrip())

    def header(self, title: str, subtitle: str = "") -> None:
        head = f"━━ {title}  {subtitle} "
        self.line()
        self.line(self.c(head + "━" * max(3, WIDTH - len(head)), "1"))

    def raw_input(self, text: str) -> None:
        self.line(self.c("Yêu cầu gốc:", "1"))
        delay = min(0.01, 2.5 / max(len(text), 1)) if self.pace else 0
        rows = []
        for row in text.splitlines() or [""]:
            indent = row[: len(row) - len(row.lstrip())]
            rows += textwrap.wrap(row, self.cols - 5, subsequent_indent=indent, drop_whitespace=False) or [""]
        for row in rows:
            self.out.write(self.c("  │ ", "2"))
            if delay:
                for ch in row:
                    self.out.write(ch)
                    self.out.flush()
                    time.sleep(delay)
            else:
                self.out.write(row)
            self.out.write("\n")
            self.out.flush()
        self.pause()

    def __call__(self, stage: str, data) -> None:
        getattr(self, "_" + stage)(data)
        if stage != "models_start":
            self.pause()

    def _guard(self, g: dict) -> None:
        if g["ok"]:
            self.step("guard", f"OK: {_num(g['token_count'])}/{_num(g['max_tokens'])} token")
        else:
            self.step("guard", self.c(f"DỪNG: {g['reason']}", "31") + ". Không gọi model.")

    def _redact(self, r: dict) -> None:
        status = self.c(r["status"], "1;" + STATUS_COLOR[r["status"]])
        found = ", ".join(f"{f['kind']} x{f['count']}" for f in r["findings"])
        if r["status"] == "SAFE":
            self.step("redact", f"{status}: không có dữ liệu nhạy cảm, gửi nguyên văn")
        elif r["status"] == "REDACTED":
            self.step("redact", f"{status}: đã che {found}")
            for row in r["sanitized_text"].splitlines():
                if "_REDACTED]" in row:
                    room = self.cols - 9
                    self.sub("→ " + (row if len(row) <= room else row[: room - 3] + "..."))
        else:
            self.step("redact", f"{status}: {found}")
            for reason in r["blocked_reasons"]:
                self.sub("- " + reason)
            self.sub(self.c("Dừng pipeline: không dựng prompt, không gọi model.", "1;31"))

    def _prompt(self, p: dict) -> None:
        extra = " + ".join(v for v in p["variables"] if v != "request")
        self.step("builder", f"Role / Context / Task + delimiter{', chèn ' + extra if extra else ''}: "
                             f"{_num(p['chars'])} ký tự")
        self.step("library", f"template {p['template_id']} v{p['version']}")

    def _models_start(self, models: list[str]) -> None:
        self.width = max(len(m) for m in models)
        self.step("models", f"gọi {len(models)} model song song, cùng một prompt ...")

    def _models(self, outs: list[dict]) -> None:
        for o in outs:
            took = f"{o['latency_ms'] / 1000:.1f}s"
            if o["error"]:
                note = self.c("lỗi: " + o["error"], "31")
            else:
                note = f"{_num(o['output_tokens'])} token ra" if o.get("output_tokens") else "trả lời"
            self.sub(f"{o['model'].ljust(self.width)}  {took:>6}  {note}")

    def _validation(self, rows: list) -> None:
        self.step("validation", "kiểm syntax, field bắt buộc, enum, độ dài")
        for model, v in rows:
            if v["ok"] and v["attempts"] == 1:
                note = self.c("hợp lệ", "32")
            elif v["ok"]:
                note = self.c(f"hợp lệ sau {v['attempts']} lần", "33") + f" (lần đầu: {', '.join(v['first_error_types'])})"
            else:
                note = self.c("không hợp lệ: " + ", ".join(v["error_types"]), "31") + f" sau {v['attempts']} lần"
            self.sub(f"{model.ljust(self.width)}  {note}")

    def _qa(self, rows: list) -> None:
        total = rows[0][1]["total"] if rows else 0
        self.step("qa", f"chạy code trên {total} ca kiểm thử chiết khấu")
        for model, q in rows:
            decision = self.c(q["decision"].ljust(6), "1;" + DECISION_COLOR[q["decision"]])
            why = q["failures"][0] if q["failures"] else ""
            if len(why) > 52:
                why = why[:49] + "..."
            self.sub(f"{model.ljust(self.width)}  {q['passed']:>2}/{q['total']:<2}  "
                     f"{ERROR_CLASS[q['error_class']]:<6}  {decision}  {why}")

    def _audit(self, a: dict) -> None:
        what = "sự kiện dừng" if a["stopped_at"] else "bản ghi"
        self.step("audit", f"đã ghi {a['records']} {what} vào {shown_path(a['path'])} (không lưu văn bản gốc)")


def summary(results: list[dict], models: list[str], printer: StepPrinter) -> None:
    """Bảng cuối: mỗi mẫu một dòng, mỗi model một cột quyết định; rồi tổng ACCEPT / FIX / REJECT theo model."""
    c, line = printer.c, printer.line
    names = [m.split("/")[-1] for m in models]
    cols = [max(len(n), 7) for n in names]
    line()
    line(c(f"Tổng hợp {len(results)} yêu cầu", "1"))
    line("  " + f"{'mẫu':<10}{'task':<10}{'mong đợi':<10}{'redact':<10}" + "  ".join(n.ljust(w) for n, w in zip(names, cols)))
    counts = {m: {"ACCEPT": 0, "FIX": 0, "REJECT": 0} for m in models}
    for res in results:
        status = res.get("redaction", {}).get("status", "-")
        head = (f"  {(res['scenario'] or res['task']):<10}{res['task']:<10}{res.get('expected_status', '-'):<10}"
                + c(f"{status:<10}", STATUS_COLOR.get(status, "0")))
        if not res["runs"]:
            line(head + f"dừng ở bước {'1' if res['stopped_at'] == 'guard' else '2'}, không gọi model")
            continue
        by_model = {run["model"]: run["qa"]["decision"] for run in res["runs"]}
        cells = []
        for m, w in zip(models, cols):
            d = by_model.get(m, "-")
            if d in counts.get(m, {}):
                counts[m][d] += 1
            cells.append(c(d.ljust(w), DECISION_COLOR.get(d, "0")))
        line(head + "  ".join(cells))
    line()
    line(c("ACCEPT / FIX / REJECT theo model:", "1"))
    for m in models:
        k = counts[m]
        line(f"  {m.ljust(max(map(len, models)))}  {k['ACCEPT']} / {k['FIX']} / {k['REJECT']}")


def compact(res: dict, printer: StepPrinter) -> None:
    """Một dòng mỗi model, dùng cho lệnh compare (nhiều lượt chạy)."""
    if not res["runs"]:
        printer.line(f"{res['scenario']}: dừng ở {res['stopped_at']}")
        return
    width = max(len(r["model"]) for r in res["runs"])
    printer.line(printer.c(f"{res['scenario']}  (task {res['task']})", "1"))
    for run in res["runs"]:
        v, q = run["validation"], run["qa"]
        json_note = "JSON hợp lệ" if v["ok"] else "JSON lỗi " + ", ".join(v["error_types"])
        decision = printer.c(q["decision"], DECISION_COLOR[q["decision"]])
        printer.line(f"  {run['model'].ljust(width)}  {json_note:<28}  {q['passed']:>2}/{q['total']:<2}  {decision}")
