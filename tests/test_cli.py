import contextlib
import io
import json
import unittest

from changeover.cli import main
from changeover.pareto import pareto
from changeover.readers import load
from changeover.rules import DEFAULTS, analyze, data_findings, rule_findings
from tests.helpers import BAD_STEPS, EVENTS, STEPS, TempFiles, data_of, ev, st, worked


def run(*args):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = main(list(args))
        except SystemExit as e:
            code = e.code
    return code, out.getvalue(), err.getvalue()


FILES = ["--events", EVENTS, "--steps", STEPS]


class CliTests(TempFiles, unittest.TestCase):
    def test_exit_0_on_samples(self):
        for cmd in (["check"], ["summary"], ["candidates"], ["pareto"],
                    ["pareto", "--by", "category"],
                    ["compare", "--before", "before", "--after", "after"],
                    ["compare", "--split", "2026-03-01"]):
            code, out, _ = run(*cmd, *FILES)
            self.assertEqual(code, 0, cmd)
            self.assertTrue(out.strip())

    def test_exit_2_on_bad_steps(self):
        code, out, err = run("summary", "--events", EVENTS, "--steps", BAD_STEPS)
        self.assertEqual(code, 2)
        self.assertIn("CO003", err)
        self.assertIn("CO004", err)
        code, out, _ = run("check", "--events", EVENTS, "--steps", BAD_STEPS)
        self.assertEqual(code, 2)
        self.assertIn("CO004", out)

    def test_check_strict_and_warnings(self):
        e = self.write("e.csv", "event_id,line,from_product,to_product,stop_at,first_good_at\n"
                                "E1,L,A,B,2026-03-02T08:00,2026-03-02T08:40\n")
        s = self.write("s.csv", "event_id,step_id,step_name,category,start,end\n")
        self.assertEqual(run("check", "--events", e, "--steps", s)[0], 0)
        self.assertEqual(run("check", "--strict", "--events", e, "--steps", s)[0], 1)
        self.assertEqual(run("summary", "--events", e, "--steps", s)[0], 0)

    def test_json_parses_with_sorted_keys(self):
        code, out, _ = run("pareto", *FILES, "--format", "json")
        self.assertEqual(code, 0)
        doc = json.loads(out)
        self.assertEqual(sorted(doc), ["command", "findings", "rows"])
        self.assertEqual(doc["command"], "pareto")
        self.assertEqual(out.rstrip(), json.dumps(doc, indent=2, sort_keys=True))
        code, out, _ = run("summary", *FILES, "--format", "json")
        keys = list(json.loads(out)["findings"][0])
        self.assertEqual(keys, sorted(keys))
        self.assertEqual(set(keys), {"id", "severity", "event_id", "step_id", "message"})

    def test_csv_header_row(self):
        code, out, _ = run("candidates", *FILES, "--format", "csv")
        lines = out.splitlines()
        self.assertEqual(lines[0], "event_id,step_id,step_name,category,internal_min,rule_id")
        self.assertEqual(len(lines[0].split(",")), len(lines[1].split(",")))

    def test_summary_columns_totals_and_line_filter(self):
        code, out, _ = run("summary", *FILES, "--line", "LINE-1")
        first = out.splitlines()[0].split()
        self.assertEqual(first, ["event_id", "line", "from>to", "total", "internal",
                                 "external", "unassigned", "movable", "projected"])
        self.assertNotIn("LINE-2", out.split("findings:")[0])
        self.assertIn("TOTAL", out)

    def test_candidates_min_minutes(self):
        _, a, _ = run("candidates", *FILES, "--format", "csv")
        _, b, _ = run("candidates", *FILES, "--format", "csv", "--min-minutes", "13")
        self.assertLess(len(b.splitlines()), len(a.splitlines()))

    def test_compare_needs_arguments(self):
        self.assertEqual(run("compare", *FILES)[0], 2)
        self.assertEqual(run("compare", "--split", "bad", *FILES)[0], 2)

    def test_missing_rules_file_exit_2(self):
        self.assertEqual(run("summary", *FILES, "--rules", "no-such-rules.json")[0], 2)


class ExpectedSampleTests(unittest.TestCase):
    def test_worked_example(self):
        e, steps = worked()
        r = analyze(data_of((e, steps)), dict(DEFAULTS))[0]
        self.assertEqual(round(r.times.total / 60, 1), 40.0)
        self.assertEqual(round(r.times.covered / 60, 1), 38.0)
        self.assertEqual(round(r.times.unassigned / 60, 1), 2.0)
        self.assertEqual(round(r.movable, 1), 10.0)
        self.assertEqual(round(r.projected, 1), 30.0)
        self.assertEqual([(c.step.step_id, c.rule_id) for c in r.candidates], [("S1", "CO010")])

    def test_samples_expected(self):
        data = load(EVENTS, STEPS)
        self.assertEqual(data.findings, [])
        rules = dict(DEFAULTS)
        results = analyze(data, rules)
        self.assertEqual(data_findings(data, rules), [])
        planted = {}
        for f in rule_findings(results, rules):
            if f.id != "CO010":      # CO010 is the normal candidate rule
                planted.setdefault(f.event_id, []).append((f.id, f.step_id))
        self.assertEqual(planted, {"CO-0007": [("CO012", "S4")], "CO-0012": [("CO014", "")],
                                   "CO-0019": [("CO013", "")], "CO-0023": [("CO011", "S4")]})
        top = [r["key"] for r in pareto(results)[:3]]
        self.assertEqual(top, ["DEMO-C>DEMO-A", "DEMO-A>DEMO-B", "DEMO-B>DEMO-C"])
        self.assertEqual(len(results), 40)


if __name__ == "__main__":
    unittest.main()
