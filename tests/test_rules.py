import json
import unittest
from dataclasses import replace
from datetime import timedelta

from changeover.rules import analyze, data_findings, load_rules, rule_findings
from tests.helpers import TempFiles, data_of, ev, rules, st, worked


def found(pairs, r=None, kind="rule", skip=("CO013", "CO014")):
    """Return sorted (finding id, step id) pairs. The gap and share rules are skipped by default."""
    r = r or rules()
    data = data_of(*pairs)
    out = data_findings(data, r) if kind == "data" else rule_findings(analyze(data, r), r)
    return sorted((f.id, f.step_id) for f in out if f.id not in skip)


def only_ids(pairs, r=None):
    return [i for i, _ in found(pairs, r, skip=())]


class RuleTests(TempFiles, unittest.TestCase):
    def test_co010_default_categories(self):
        steps = [st("S1", "prepare", "07:50", "08:10"), st("S2", "transport", "08:10", "08:20"),
                 st("S3", "mount", "08:20", "08:30"), st("S4", "prepare", "07:00", "07:30")]
        self.assertEqual(found([(ev(), steps)]), [("CO010", "S1"), ("CO010", "S2")])

    def test_rules_file_changes_categories(self):
        path = self.write("r.json", json.dumps({"external_categories": ["clean"]}))
        r, errs = load_rules(path)
        self.assertEqual(errs, [])
        steps = [st("S1", "prepare", "08:00", "08:10"), st("S2", "clean", "08:10", "08:20")]
        self.assertEqual(found([(ev(), steps)], r), [("CO010", "S2")])
        self.assertEqual(r["window_pad_h"], 4)
        bad = load_rules(self.write("b.json", '{"gap_warn_min":"x"}'))[1]
        self.assertEqual([f.id for f in bad], ["CO001"])

    def test_co011_and_movable_no(self):
        steps = [st("S1", "prepare", "08:00", "08:10", movable="no"),
                 st("S2", "mount", "08:10", "08:20", movable="yes"),
                 st("S3", "prepare", "08:20", "08:30", movable="yes"),
                 st("S4", "remove", "07:00", "07:10", movable="yes")]
        self.assertEqual(found([(ev(), steps)]), [("CO010", "S3"), ("CO011", "S2")])

    def test_co012_wait(self):
        steps = [st("S1", "wait", "08:00", "08:15"), st("S2", "wait", "07:00", "07:30")]
        self.assertEqual(found([(ev(), steps)]), [("CO012", "S1")])

    def test_co013_threshold_and_above(self):
        def adjust(minutes):   # one adjust step in a 40 minute changeover
            end = f"08:{minutes:02d}"
            return only_ids([(ev(), [st("S1", "adjust", "08:00", end)])])
        self.assertNotIn("CO013", adjust(16))      # exactly 40 percent
        self.assertIn("CO013", adjust(17))
        steps = [st("S1", "adjust", "08:00", "08:09"), st("S2", "trial", "08:09", "08:18")]
        self.assertIn("CO013", only_ids([(ev(), steps)]))   # adjust plus trial, 45 percent
        self.assertNotIn("CO013", only_ids([(ev(), steps)], rules(adjust_share_pct=50)))

    def test_co014_at_2_0_and_2_1(self):
        def gap(seconds):   # one step that leaves a gap of the given length
            s = st("S", "mount", "08:00", "08:10")
            s = replace(s, end=s.end - timedelta(seconds=seconds))
            return only_ids([(ev(good="08:10"), [s])])
        self.assertNotIn("CO014", gap(120))
        self.assertIn("CO014", gap(126))
        e, steps = worked()
        self.assertNotIn("CO014", only_ids([(e, steps)]))
        self.assertIn("CO014", only_ids([(e, steps)], rules(gap_warn_min=1.9)))

    def test_co005_no_steps(self):
        self.assertEqual(found([(ev(), [])], kind="data"), [("CO005", "")])

    def test_co006_pad_and_co007(self):
        steps = [st("S1", "mount", "03:00", "03:59"), st("S2", "mount", "03:00", "04:01"),
                 st("S3", "mount", "12:40", "13:00"), st("S4", "mount", "12:39", "13:00"),
                 st("S5", "magic", "08:00", "08:10")]
        pairs = [(ev(), steps)]
        self.assertEqual(found(pairs, kind="data"),
                         [("CO006", "S1"), ("CO006", "S3"), ("CO007", "S5")])
        self.assertEqual(found(pairs, rules(window_pad_h=5), kind="data"), [("CO007", "S5")])

    def test_unknown_category_counts_as_other(self):
        self.assertEqual(st("S", "magic", "08:00", "08:10").cat, "other")


if __name__ == "__main__":
    unittest.main()
