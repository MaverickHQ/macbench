"""Explicit, separately approved portions of the saved repeat 3 study."""
import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools.abcbench import bench as abc
from tools.abcbench.status import levels, snapshot
from tools.restart_three import ready, explain
from macbench.study import require
from macbench.study.records import campaign, read, write, row, now


class Segment(abc.Bench):
    def __init__(self, part):
        super().__init__(3, 99, None, "matched-no-header")
        require(read(self.root/"plan.json")["plan"] == self.plan and self.a_repeat == 3,
                "Saved repeat 3 plan required")
        self.part = part

    def pending(self, model, stage="A", context=32768):
        plan = abc.lite(model, 3, context, stage, self.profile)
        folder = campaign(plan)
        abc.clean(folder)
        tasks = abc.remaining(folder, plan)
        return [t["slot"] for t in plan["tasks"]
                if t in tasks or row(folder, t)["status"] == "awaiting_grade"]

    def capacity(self, model):
        records = {}
        with self.capacity_clock(model):
            for n in abc.LEVELS:
                data = self.level(model, n, self.root/"B"/model/str(n))
                records[str(n)] = data
                if data["status"] != "passed":
                    self.progress("boundary", f"B {model} · {n} · {data['status']}")
                    break
        return abc.selected(records, self.limit)

    def choices(self):
        path = self.root/"choices.json"
        saved = read(path) if path.exists() else {}
        for model, context in saved.items():
            require(model in abc.MODELS and context == abc.selected(levels(self.root, model), self.limit),
                    "Capacity evidence mismatch")
        return saved

    def jobs(self):
        choices = self.choices()
        for model in abc.MODELS:
            slots = self.pending(model)
            if slots:
                yield "A", model, " ".join(slots)
        for model in abc.MODELS:
            if model not in choices:
                yield "B", model, "capacity"
        for model in abc.MODELS:
            n = choices.get(model)
            if n and self.pending(model, "C", n):
                yield "C", model, str(n)

    def preview(self):
        jobs = list(self.jobs())
        selected = [j for j in jobs if self.part in j[:2]]
        require(selected, "No eligible work for this selection")
        if self.part in ("B", "C"):
            require(jobs[0][0] == self.part, "Finish earlier phases first")
        for stage, model, detail in selected:
            print(f"Selected · {stage} {model} · {detail}")
            if stage == "B" and self.part == model:
                print(f"Then C {model} only if qualified")
        print("Full study settings and preflight apply. Execution stops after this selection.")

    def preflight(self):
        super().preflight()
        self.preview()

    def phases(self):
        write(self.root/("segment-"+abc.secrets.token_hex(6)+".json"),
              dict(at=now(), selection=self.part, plan=abc.digest(self.plan),
                   launcher=abc.sha(Path(__file__))))
        choices = self.choices()
        for stage in ("A", "B", "C"):
            for model in abc.MODELS:
                if self.part not in (model, stage):
                    continue
                if stage == "A" and self.pending(model):
                    self.coding(stage, model, 32768)
                    require(not self.pending(model), "Unfinished A work")
                elif stage == "B" and model not in choices:
                    choices[model] = self.capacity(model)
                    write(self.root/"choices.json", choices)
                elif stage == "C" and choices.get(model):
                    n = choices[model]
                    if self.pending(model, stage, n):
                        self.coding(stage, model, n)

    def progress(self, status, detail):
        if status == "finished" and list(self.jobs()):
            status, detail = "paused", f"{self.part} ended · separate launch required"
        super().progress(status, detail)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("part", choices=abc.MODELS + ("A", "B", "C"))
    parser.add_argument("--preview", action="store_true")
    args = parser.parse_args()
    segment = Segment(args.part)
    segment.preview()
    if args.preview:
        return
    require(sys.stdin.isatty() and sys.stdout.isatty(), "Start from Mac Terminal")
    ready()
    try:
        segment.start()
    finally:
        snapshot(3)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit("STOP · inspect cleanup receipts")
    except Exception as exc:
        reason = str(exc) if isinstance(exc, (ValueError, RuntimeError, OSError)) else type(exc).__name__
        if reason == "Host guard":
            reason += " · " + explain(exc)
        print("HOLD ·", reason[:280], file=sys.stderr)
        sys.exit(3)
