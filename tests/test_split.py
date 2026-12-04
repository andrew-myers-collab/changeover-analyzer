import unittest

from changeover.split import covered_seconds, event_times, mins, step_split
from tests.helpers import ev, st, worked


class SplitTests(unittest.TestCase):
    def test_worked_example(self):
        e, steps = worked()
        t = event_times(e, steps)
        self.assertEqual(mins(t.total), 40.0)
        self.assertEqual([mins(step_split(s, e)[0]) for s in steps], [10.0, 10.0, 10.0, 8.0])
        self.assertEqual(mins(step_split(steps[0], e)[1]), 10.0)
        self.assertEqual(mins(t.covered), 38.0)
        self.assertEqual(mins(t.unassigned), 2.0)
        self.assertEqual(mins(t.external), 10.0)
        self.assertEqual(mins(t.overlap), 0.0)

    def test_step_fully_external(self):
        e = ev()
        self.assertEqual(step_split(st("S", "prepare", "07:00", "07:30"), e), (0.0, 1800.0))
        self.assertEqual(step_split(st("S", "clean", "08:40", "08:50"), e), (0.0, 600.0))

    def test_step_spanning_whole_window(self):
        i, x = step_split(st("S", "other", "07:00", "09:00"), ev())
        self.assertEqual((mins(i), mins(x)), (40.0, 80.0))

    def test_overlap_of_parallel_steps(self):
        e = ev()
        steps = [st("A", "mount", "08:00", "08:20"), st("B", "adjust", "08:10", "08:30")]
        t = event_times(e, steps)
        self.assertEqual((mins(t.internal), mins(t.covered), mins(t.overlap)), (40.0, 30.0, 10.0))

    def test_union_of_three_intervals(self):
        steps = [st("A", "mount", "08:00", "08:10"), st("B", "mount", "08:05", "08:15"),
                 st("C", "mount", "08:12", "08:20")]
        self.assertEqual(mins(covered_seconds(steps, ev())), 20.0)
        steps = [st("A", "mount", "08:00", "08:10"), st("B", "mount", "08:30", "08:35"),
                 st("C", "mount", "08:02", "08:08")]
        self.assertEqual(mins(covered_seconds(steps, ev())), 15.0)

    def test_unassigned_never_negative(self):
        steps = [st("A", "mount", "07:00", "09:00")]
        t = event_times(ev(), steps)
        self.assertEqual(t.unassigned, 0.0)

    def test_seconds_in_times(self):
        e = ev(stop="08:00:00", good="08:10:30")
        s = st("S", "mount", "08:00:15", "08:05:45")
        self.assertEqual(step_split(s, e)[0], 330.0)
        self.assertEqual(event_times(e, [s]).total, 630.0)

    def test_zero_length_step(self):
        e = ev()
        s = st("S", "other", "08:10", "08:10")
        self.assertEqual(step_split(s, e), (0.0, 0.0))
        self.assertEqual(event_times(e, [s]).covered, 0.0)


if __name__ == "__main__":
    unittest.main()
