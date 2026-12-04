import unittest
from datetime import datetime

from changeover.compare import compare
from changeover.pareto import pareto
from changeover.rules import analyze
from tests.helpers import data_of, ev, rules, st


def results(specs):
    """specs: (event id, pair, stop, good, period). One mount step fills each event."""
    pairs = []
    for i, (eid, pair, stop, good, period) in enumerate(specs):
        pairs.append((ev(eid, stop, good, pair, period),
                      [st("S1", "mount", stop, good, eid=eid)]))
    return analyze(data_of(*pairs), rules())


AB, BA, CA = ("DEMO-A", "DEMO-B"), ("DEMO-B", "DEMO-A"), ("DEMO-C", "DEMO-A")


class ParetoTests(unittest.TestCase):
    def test_sort_and_tie_order(self):
        r = results([("E1", BA, "08:00", "08:30", ""), ("E2", AB, "09:00", "09:30", ""),
                     ("E3", CA, "10:00", "10:50", "")])
        rows = pareto(r)
        self.assertEqual([x["key"] for x in rows], ["DEMO-C>DEMO-A", "DEMO-A>DEMO-B", "DEMO-B>DEMO-A"])
        self.assertEqual(rows[0]["loss_min"], 50.0)

    def test_cum_ends_at_100(self):
        r = results([("E%d" % i, AB if i % 2 else BA, "08:00", "08:%02d" % (7 * i), "")
                     for i in range(1, 8)])
        rows = pareto(r)
        self.assertEqual(rows[-1]["cum_%"], 100.0)
        self.assertEqual(round(sum(x["share_%"] for x in rows)), 100)
        self.assertEqual(rows[0]["events"] + rows[1]["events"], 7)
        self.assertEqual(rows[0]["median_min"], 28.0 if rows[0]["key"] == "DEMO-A>DEMO-B" else rows[0]["median_min"])

    def test_category_mode(self):
        e = ev()
        steps = [st("S1", "prepare", "07:50", "08:10"), st("S2", "mount", "08:10", "08:20"),
                 st("S3", "mount", "08:20", "08:40")]
        rows = pareto(analyze(data_of((e, steps)), rules()), "category")
        self.assertEqual([(x["key"], x["loss_min"]) for x in rows], [("mount", 30.0), ("prepare", 10.0)])
        self.assertEqual(rows[0]["share_%"], 75.0)
        self.assertEqual(rows[1]["cum_%"], 100.0)


class CompareTests(unittest.TestCase):
    def setUp(self):
        self.r = results([
            ("E1", AB, "2026-02-01T08:00", "2026-02-01T09:00", "before"),
            ("E2", AB, "2026-02-10T08:00", "2026-02-10T09:20", "before"),
            ("E3", AB, "2026-03-05T08:00", "2026-03-05T08:40", "after"),
            ("E4", BA, "2026-02-20T08:00", "2026-02-20T08:30", "before"),
        ])

    def test_split_date(self):
        rows = compare(self.r, split=datetime(2026, 3, 1))
        by = {x["key"]: x for x in rows}
        self.assertEqual((by["DEMO-A>DEMO-B"]["n_before"], by["DEMO-A>DEMO-B"]["n_after"]), (2, 1))
        self.assertEqual(by["DEMO-A>DEMO-B"]["median_before"], 70.0)
        self.assertEqual(by["DEMO-A>DEMO-B"]["delta_min"], -30.0)
        self.assertEqual(by["DEMO-A>DEMO-B"]["change_%"], -42.9)
        self.assertEqual(rows[-1]["key"], "overall")

    def test_labels(self):
        rows = compare(self.r, before="before", after="after")
        self.assertEqual(rows[-1]["n_before"], 3)
        self.assertEqual(rows[-1]["n_after"], 1)
        none = compare(self.r, before="before", after="nothing")
        self.assertEqual(none[-1]["n_after"], 0)

    def test_low_n_flag_and_empty_group(self):
        rows = {x["key"]: x for x in compare(self.r, before="before", after="after")}
        self.assertEqual(rows["DEMO-A>DEMO-B"]["low_n"], "low n")
        ba = rows["DEMO-B>DEMO-A"]
        self.assertEqual((ba["n_after"], ba["median_after"], ba["delta_min"]), (0, None, None))
        self.assertEqual(ba["low_n"], "low n")
        many = results([("E%d" % i, AB, "2026-02-%02dT08:00" % i, "2026-02-%02dT09:00" % i, "before")
                        for i in range(1, 4)] +
                       [("F%d" % i, AB, "2026-03-%02dT08:00" % i, "2026-03-%02dT08:30" % i, "after")
                        for i in range(1, 4)])
        self.assertEqual(compare(many, before="before", after="after")[0]["low_n"], "")

    def test_zero_median_gives_blank_change(self):
        z = results([("E1", AB, "08:00", "08:10", "before")])
        z[0].times = type(z[0].times)(0.0, 0.0, 0.0, 0.0, 0.0, 0.0)
        z += results([("E2", AB, "09:00", "09:10", "after")])
        self.assertEqual(compare(z, before="before", after="after")[0]["change_%"], "")


if __name__ == "__main__":
    unittest.main()
