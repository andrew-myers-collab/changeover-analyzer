"""Command line entry: python -m changeover COMMAND --events FILE --steps FILE."""
import argparse
import sys

from .compare import compare, parse_split
from .pareto import pareto
from .readers import load
from .report import findings_text, render
from .rules import (analyze, data_findings, load_rules, rule_findings,
                    sort_findings)
from .split import mins

FATAL = {"CO001", "CO002", "CO003", "CO004"}
SUMMARY_COLS = ["event_id", "line", "from>to", "total", "internal", "external",
                "unassigned", "movable", "projected"]
CAND_COLS = ["event_id", "step_id", "step_name", "category", "internal_min", "rule_id"]
PARETO_COLS = ["key", "events", "loss_min", "mean_min", "median_min", "share_%", "cum_%"]
COMPARE_COLS = ["key", "n_before", "median_before", "n_after", "median_after",
                "delta_min", "change_%", "low_n"]
CHECK_COLS = ["id", "severity", "event_id", "step_id", "message"]


def _parser():
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--events", required=True, metavar="FILE")
    common.add_argument("--steps", required=True, metavar="FILE")
    common.add_argument("--format", choices=["text", "json", "csv"], default="text")
    common.add_argument("--rules", metavar="RULES.json")
    p = argparse.ArgumentParser(prog="changeover",
                                description="Split changeover time into internal and external time.")
    sub = p.add_subparsers(dest="command", required=True)
    c = sub.add_parser("check", parents=[common], help="print data findings")
    c.add_argument("--strict", action="store_true", help="exit 1 on a warning")
    s = sub.add_parser("summary", parents=[common], help="one row per event")
    s.add_argument("--line")
    k = sub.add_parser("candidates", parents=[common], help="steps to move outside the stop")
    k.add_argument("--min-minutes", type=float, default=1.0)
    pa = sub.add_parser("pareto", parents=[common], help="loss ranking")
    pa.add_argument("--by", choices=["pair", "category"], default="pair")
    cm = sub.add_parser("compare", parents=[common], help="before and after")
    cm.add_argument("--split", metavar="YYYY-MM-DD")
    cm.add_argument("--before", metavar="LABEL")
    cm.add_argument("--after", metavar="LABEL")
    return p


def _totals(rows):
    t = {"event_id": "TOTAL", "line": "", "from>to": ""}
    for c in SUMMARY_COLS[3:]:
        t[c] = round(sum(r[c] for r in rows), 1)
    return t


def main(argv=None):
    parser = _parser()
    args = parser.parse_args(argv)
    if args.command == "compare":
        if args.split:
            try:
                split = parse_split(args.split)
            except ValueError:
                parser.error("--split needs the form YYYY-MM-DD")
            if args.before or args.after:
                parser.error("use --split or --before with --after, not both")
        elif args.before and args.after:
            split = None
        else:
            parser.error("compare needs --split or both --before and --after")
    rules, rule_errs = load_rules(args.rules)
    data = load(args.events, args.steps)
    base = data.findings + rule_errs
    if args.command == "check":
        found = sort_findings(base + data_findings(data, rules))
        rows = [f.as_dict() for f in found]
        print(render("check", CHECK_COLS, rows, found, args.format,
                     text_findings=()) if args.format != "text"
              else (findings_text(found) or "no findings"))
        if any(f.severity == "error" for f in found):
            return 2
        return 1 if args.strict and found else 0
    if any(f.id in FATAL for f in base):
        print(findings_text(sort_findings(base)), file=sys.stderr)
        return 2
    results = analyze(data, rules)
    found = sort_findings(base + data_findings(data, rules) + rule_findings(results, rules))
    shown = ()
    footer = ""
    if args.command == "summary":
        if args.line:
            results = [r for r in results if r.event.line == args.line]
        rows = [{"event_id": r.event.event_id, "line": r.event.line,
                 "from>to": r.event.pair, "total": round(mins(r.times.total), 1),
                 "internal": round(mins(r.times.internal), 1),
                 "external": round(mins(r.times.external), 1),
                 "unassigned": round(mins(r.times.unassigned), 1),
                 "movable": round(r.movable, 1),
                 "projected": round(r.projected, 1)} for r in results]
        rows.append(_totals(rows))
        cov = sum(mins(r.times.covered) for r in results)
        ovl = sum(mins(r.times.overlap) for r in results)
        footer = (f"internal sum {rows[-1]['internal']:.1f} min = covered {cov:.1f} "
                  f"+ overlap {ovl:.1f} (parallel work)")
        ids = {r.event.event_id for r in results}
        found = [f for f in found if not f.event_id or f.event_id in ids]
        shown = [f for f in found if f.id not in ("CO010", "CO011")]
        cols = SUMMARY_COLS
    elif args.command == "candidates":
        rows = [{"event_id": r.event.event_id, "step_id": c.step.step_id,
                 "step_name": c.step.step_name, "category": c.step.cat,
                 "internal_min": round(c.internal_min, 1), "rule_id": c.rule_id}
                for r in results for c in r.candidates
                if c.internal_min >= args.min_minutes]
        cols = CAND_COLS
    elif args.command == "pareto":
        rows, cols = pareto(results, args.by), PARETO_COLS
    else:
        rows, cols = compare(results, split, args.before, args.after), COMPARE_COLS
    print(render(args.command, cols, rows, found, args.format,
                 text_findings=shown, footer=footer))
    return 0
