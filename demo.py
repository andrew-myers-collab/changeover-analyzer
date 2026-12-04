"""Run pareto, candidates, and compare on the sample files. Print a 3-part report."""
import contextlib
import io
import json
from pathlib import Path

from changeover.cli import main
from changeover.report import table

HERE = Path(__file__).resolve().parent
FILES = ["--events", str(HERE / "samples" / "events.csv"),
         "--steps", str(HERE / "samples" / "steps.csv"), "--format", "json"]


def run(*args):
    """Run one changeover command and return its rows."""
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = main(list(args) + FILES)
    if code != 0:
        raise SystemExit(f"command {args[0]} failed with exit code {code}")
    return json.loads(buf.getvalue())["rows"]


def report():
    pairs = run("pareto")[:5]
    print("1. Top 5 product pairs by changeover loss")
    print(table(["key", "events", "loss_min", "mean_min", "share_%", "cum_%"], pairs))

    cands = run("candidates")
    total = sum(c["internal_min"] for c in cands)
    top = sorted(cands, key=lambda c: (-c["internal_min"], c["event_id"], c["step_id"]))[:8]
    print("\n2. Candidate steps to move outside the stop (largest 8 of "
          f"{len(cands)})")
    print(table(["event_id", "step_id", "step_name", "category", "internal_min", "rule_id"], top))
    print(f"total movable: {total:.1f} min in {len(cands)} steps")

    rows = run("compare", "--before", "before", "--after", "after")
    print("\n3. Before and after")
    print(table(["key", "n_before", "median_before", "n_after", "median_after",
                 "delta_min", "change_%", "low_n"], rows))
    o = rows[-1]
    print(f"overall: median {o['median_before']:.1f} -> {o['median_after']:.1f} min "
          f"({o['change_%']:+.1f} %)")


if __name__ == "__main__":
    report()
