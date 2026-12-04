import os
import unittest

from changeover.readers import load
from tests.helpers import BAD_STEPS, EV_HEADER, EVENTS, ST_HEADER, STEPS, TempFiles


class ReaderTests(TempFiles, unittest.TestCase):
    def ids(self, data):
        return sorted(f.id for f in data.findings)

    def test_read_both_files(self):
        d = load(EVENTS, STEPS)
        self.assertEqual(len(d.events), 40)
        self.assertEqual(len(d.steps), 321)
        self.assertEqual(d.findings, [])

    def test_optional_columns_absent(self):
        e = self.write("e.csv", "event_id,line,from_product,to_product,stop_at,first_good_at\n"
                                "E1,L,A,B,2026-03-02T08:00,2026-03-02T08:40\n")
        s = self.write("s.csv", "event_id,step_id,step_name,category,start,end\n"
                                "E1,S1,x,mount,2026-03-02T08:00,2026-03-02T08:10\n")
        d = load(e, s)
        self.assertEqual(d.findings, [])
        self.assertEqual(d.events[0].period, "")
        self.assertEqual(d.steps[0].movable, "")

    def test_co001_bad_date_missing_file_missing_column(self):
        e = self.write("e.csv", EV_HEADER + "E1,L,A,B,2026-03-02 08:00,2026-03-02T08:40,\n")
        s = self.write("s.csv", ST_HEADER)
        d = load(e, s)
        self.assertEqual(self.ids(d), ["CO001"])
        self.assertEqual(d.events, [])
        d = load(os.path.join(os.path.dirname(e), "none.csv"), s)
        self.assertEqual(self.ids(d), ["CO001"])
        s2 = self.write("s2.csv", "event_id,step_id\n")
        self.assertEqual(self.ids(load(e, s2)), ["CO001", "CO001"])

    def test_co002_duplicates(self):
        e = self.write("e.csv", EV_HEADER + "E1,L,A,B,2026-03-02T08:00,2026-03-02T08:40,\n"
                                "E1,L,A,B,2026-03-03T08:00,2026-03-03T08:40,\n")
        s = self.write("s.csv", ST_HEADER + "E1,S1,x,mount,2026-03-02T08:00,2026-03-02T08:10,\n"
                                "E1,S1,y,mount,2026-03-02T08:10,2026-03-02T08:20,\n")
        d = load(e, s)
        self.assertEqual(self.ids(d), ["CO002", "CO002"])
        self.assertEqual(len(d.events), 1)
        self.assertEqual(len(d.steps), 1)

    def test_co003_both_cases(self):
        e = self.write("e.csv", EV_HEADER + "E1,L,A,B,2026-03-02T08:00,2026-03-02T08:00,\n"
                                "E2,L,A,B,2026-03-02T08:00,2026-03-02T08:40,\n")
        s = self.write("s.csv", ST_HEADER + "E2,S1,x,mount,2026-03-02T08:10,2026-03-02T08:00,\n")
        d = load(e, s)
        self.assertEqual(self.ids(d), ["CO003", "CO003"])
        self.assertEqual([x.event_id for x in d.events], ["E2"])

    def test_co004_unknown_event(self):
        d = load(EVENTS, BAD_STEPS)
        self.assertEqual(self.ids(d), ["CO003", "CO004"])
        self.assertEqual([f.event_id for f in d.findings if f.id == "CO004"], ["CO-9999"])

    def test_seconds_and_bom(self):
        e = self.write("e.csv", "\ufeff" + EV_HEADER + "E1,L,A,B,2026-03-02T08:00:30,2026-03-02T08:40,\n")
        d = load(e, self.write("s.csv", ST_HEADER))
        self.assertEqual(d.findings, [])
        self.assertEqual(d.events[0].stop_at.second, 30)


if __name__ == "__main__":
    unittest.main()
