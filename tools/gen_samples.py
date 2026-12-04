"""Write the synthetic sample files. The output is the same on every run."""
import csv
import random
from datetime import datetime, timedelta
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "samples"
FMT = "%Y-%m-%dT%H:%M"
START = datetime(2026, 1, 5)
CUT = datetime(2026, 3, 1)
LINES = ["LINE-1", "LINE-2"]
PAIRS = [("DEMO-A", "DEMO-B"), ("DEMO-B", "DEMO-C"), ("DEMO-C", "DEMO-A"),
         ("DEMO-C", "DEMO-D"), ("DEMO-D", "DEMO-A"), ("DEMO-D", "DEMO-B")]
MOUNT_EXTRA = {("DEMO-C", "DEMO-A"): 20, ("DEMO-D", "DEMO-B"): 5}
# name, category, (min, max) minutes
STEPS = [("Get tools and material", "prepare", (10, 14)),
         ("Move die cart", "transport", (6, 10)),
         ("Remove old die", "remove", (8, 12)),
         ("Clean station", "clean", (5, 8)),
         ("Mount new die", "mount", (10, 16)),
         ("Adjust settings", "adjust", (6, 10)),
         ("Run trial parts", "trial", (6, 10)),
         ("Inspect first part", "inspect", (3, 5))]


def build_event(n, rng):
    """Return (event row, step rows) for event number n (1 to 40)."""
    pair = PAIRS[(n - 1) % 6]
    line = rng.choice(LINES)
    day = START + timedelta(days=(n - 1) * 109 // 39)
    stop = day + timedelta(hours=rng.randint(6, 14), minutes=rng.choice([0, 15, 30, 45]))
    before = day < CUT
    dur = [rng.randint(lo, hi) for _, _, (lo, hi) in STEPS]
    short_adjust = rng.randint(3, 6)
    moved = rng.random() < 0.8
    if not before:
        dur[5] = short_adjust
    dur[4] += MOUNT_EXTRA.get(pair, 0)
    if n == 19:   # adjust plus trial is 55 % of a 100 minute changeover
        dur = [8, 5, 9, 5, 13, 30, 25, 5]
    plan = [[name, cat, d, ""] for (name, cat, _), d in zip(STEPS, dur)]
    if n == 7:    # 15 minute wait inside the stop
        plan.insert(3, ["Wait for maintenance", "wait", 15, ""])
    if n == 23:   # one step marked movable
        plan[[p[0] for p in plan].index("Clean station")][3] = "yes"
    rows, cursor = [], 0
    moved = moved and not before
    if moved:     # prepare and transport run before the stop
        lead = plan[0][2] + plan[1][2]
        rows.append((plan[0], -lead))
        rows.append((plan[1], -plan[1][2]))
        plan = plan[2:]
    for p in plan:
        rows.append((p, cursor))
        cursor += p[2]
        if n == 12 and p[1] == "mount":   # 6 minute gap no step covers
            cursor += 6
    eid = f"CO-{n:04d}"
    event = [eid, line, pair[0], pair[1], stop.strftime(FMT),
             (stop + timedelta(minutes=cursor)).strftime(FMT),
             "before" if before else "after"]
    steps = []
    for i, ((name, cat, d, mov), off) in enumerate(rows, start=1):
        a = stop + timedelta(minutes=off)
        steps.append([eid, f"S{i}", name, cat, a.strftime(FMT),
                      (a + timedelta(minutes=d)).strftime(FMT), mov])
    return event, steps


def write(path, header, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(header)
        w.writerows(rows)


def main():
    rng = random.Random(72)
    events, steps = [], []
    for n in range(1, 41):
        e, s = build_event(n, rng)
        events.append(e)
        steps.extend(s)
    OUT.mkdir(exist_ok=True)
    write(OUT / "events.csv", ["event_id", "line", "from_product", "to_product",
                               "stop_at", "first_good_at", "period"], events)
    sh = ["event_id", "step_id", "step_name", "category", "start", "end", "movable"]
    write(OUT / "steps.csv", sh, steps)
    first = [s for s in steps if s[0] in ("CO-0001", "CO-0002")]
    bad = first + [
        ["CO-0001", "S9", "End before start", "adjust", "2026-01-05T09:30", "2026-01-05T09:10", ""],
        ["CO-9999", "S1", "Unknown event", "prepare", "2026-01-05T09:00", "2026-01-05T09:10", ""]]
    write(OUT / "bad_steps.csv", sh, bad)


if __name__ == "__main__":
    main()
