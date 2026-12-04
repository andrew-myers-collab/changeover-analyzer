# changeover-analyzer

[![ci](https://github.com/andrew-myers-collab/changeover-analyzer/actions/workflows/ci.yml/badge.svg)](https://github.com/andrew-myers-collab/changeover-analyzer/actions/workflows/ci.yml)

A changeover is often logged as one total number, so nobody can see which steps run while the line is stopped, which of them could run before the stop, and which product pairs cost the most. This tool reads an event log and a step log. It splits every step into internal time (line stopped) and external time (line running), lists internal steps that are candidates to move outside the stop, ranks the loss per product pair as a Pareto list, and compares a "before" period with an "after" period. Python 3.12 or newer, standard library only.

## Quick start

```
python demo.py
python -m changeover summary --events samples/events.csv --steps samples/steps.csv
python -m unittest discover -s tests -t .
```

Commands (all take `--events FILE --steps FILE [--format text|json|csv] [--rules RULES.json]`):

| Command | What it prints |
| --- | --- |
| `check [--strict]` | Data findings CO001 to CO009. Exit 2 on an error; with `--strict` exit 1 on a warning. |
| `summary [--line L]` | One row per event: total, internal, external, unassigned, movable, projected. Then a TOTAL row. |
| `candidates [--min-minutes 1.0]` | One row per internal step that is a candidate to move outside the stop. |
| `pareto [--by pair\|category]` | Loss ranking with share and cumulative share. |
| `compare (--split YYYY-MM-DD \| --before LABEL --after LABEL)` | Median per pair and overall, before and after. |

Exit codes: 0 done; 1 only for `check --strict` with a warning; 2 input error (bad file, or a CO001 to CO004 error). Data warnings never change the exit code of a report command.

## Input files

`events.csv`: `event_id` (unique), `line`, `from_product`, `to_product`, `stop_at` (last good part of the old product), `first_good_at` (first good part of the new product), `period` (optional label).

`steps.csv`: `event_id`, `step_id` (unique in the event), `step_name`, `category`, `start`, `end`, `movable` (optional: `yes`, `no`, or empty).

Date-time format: `YYYY-MM-DDTHH:MM[:SS]`, local time, no time zone. Categories: `prepare`, `transport`, `remove`, `mount`, `adjust`, `trial`, `clean`, `inspect`, `wait`, `other`.

```
event_id,line,from_product,to_product,stop_at,first_good_at,period
CO-0001,LINE-1,DEMO-A,DEMO-B,2026-03-02T08:00,2026-03-02T08:40,before
event_id,step_id,step_name,category,start,end,movable
CO-0001,S1,Get die cart,prepare,2026-03-02T07:50,2026-03-02T08:10,
```

Rules file (JSON, all keys optional): `{"external_categories":["prepare","transport"],"adjust_share_pct":40,"gap_warn_min":2.0,"window_pad_h":4}`.

## How time is split

1. The stop window is W = [stop_at, first_good_at). Changeover time C = first_good_at - stop_at.
2. Step internal = length of [start, end) inside W. External = step length - internal.
3. Covered = length of the union of all step intervals inside W. Unassigned = C - covered, never below 0.
4. If steps overlap in time (parallel work), the internal sum is larger than covered. Overlap = internal sum - covered. The `summary` footer shows both.
5. Movable = sum of internal minutes of candidate steps (CO010, CO011). Projected = C - movable, minimum 0. Projected is arithmetic, not a forecast.

Worked example (a test checks it): stop 08:00, first good part 08:40.

```
07:50      08:00      08:10      08:20      08:30   08:32      08:40
  |  S1 prepare (10 ext | 10 int)  |
                        |   S2 remove 10   |
                                   |   S3 mount 10   |
                                                      |  S4 trial 8 |
          [------------------------ stop window, C = 40 ------------------------)
```

C 40.0; internal S1 10.0, S2 10.0, S3 10.0, S4 8.0; external S1 10.0; covered 38.0; unassigned 2.0; movable 10.0 (CO010 on S1); projected 30.0.

## Findings

| ID | Severity | Meaning |
| --- | --- | --- |
| CO001 | error | Missing file, missing column, unparseable date-time, empty key, or bad `movable` value |
| CO002 | error | Duplicate `event_id`, or duplicate `step_id` in one event |
| CO003 | error | `first_good_at <= stop_at`, or a step with `end < start` |
| CO004 | error | A step names an unknown event |
| CO005 | warning | Event with no steps |
| CO006 | warning | Step fully outside [stop_at - pad, first_good_at + pad] |
| CO007 | warning | Unknown category (used as `other`) |
| CO010 | info | Internal step in an external category (default `prepare`, `transport`): move outside the stop |
| CO011 | info | Internal step with `movable = yes` |
| CO012 | warning | `wait` step with internal time: waiting inside the stop |
| CO013 | info | `adjust` + `trial` internal minutes above `adjust_share_pct` percent of C |
| CO014 | warning | Unassigned time above `gap_warn_min` |

CO008 and CO009 are reserved and not used. A step with `movable = no` does not fire CO010. A step gets one candidate finding: CO010 is tested before CO011. `check` prints CO001 to CO009; CO010 to CO014 appear in `summary` (text, except CO010 and CO011), in `candidates`, and in the `findings` list of every JSON output.

## Pareto and compare

`pareto` key is `from>to` (loss = changeover minutes C) or a category (loss = internal minutes). Rows sort by loss descending, then key. `compare` puts events into "before" and "after" by `--split` (`stop_at` before the date is "before") or by the `period` label. Delta = median after - median before. Change % is blank when the before median is 0. A group with no events shows `-`. The flag `low n` shows when either group has fewer than 3 events.

## Sample output

`python demo.py` (real output):

```
1. Top 5 product pairs by changeover loss
key            events  loss_min  mean_min  share_%  cum_%
DEMO-C>DEMO-A       7     569.0      81.3     21.6   21.6
DEMO-A>DEMO-B       7     466.0      66.6     17.7   39.4
DEMO-B>DEMO-C       7     420.0      60.0     16.0   55.3
DEMO-D>DEMO-B       6     420.0      70.0     16.0   71.3
DEMO-C>DEMO-D       7     392.0      56.0     14.9   86.2

2. Candidate steps to move outside the stop (largest 8 of 51)
event_id  step_id  step_name               category  internal_min  rule_id
CO-0001   S1       Get tools and material  prepare           14.0  CO010
CO-0011   S1       Get tools and material  prepare           14.0  CO010
CO-0012   S1       Get tools and material  prepare           14.0  CO010
CO-0002   S1       Get tools and material  prepare           13.0  CO010
CO-0005   S1       Get tools and material  prepare           13.0  CO010
CO-0007   S1       Get tools and material  prepare           13.0  CO010
CO-0008   S1       Get tools and material  prepare           13.0  CO010
CO-0014   S1       Get tools and material  prepare           13.0  CO010
total movable: 496.0 min in 51 steps

3. Before and after
key            n_before  median_before  n_after  median_after  delta_min  change_%  low_n
DEMO-A>DEMO-B         4           79.5        3          49.0      -30.5     -38.4
DEMO-B>DEMO-C         4           71.5        3          44.0      -27.5     -38.5
DEMO-C>DEMO-A         3           92.0        4          73.0      -19.0     -20.7
DEMO-C>DEMO-D         3           67.0        4          48.0      -19.0     -28.4
DEMO-D>DEMO-A         3           68.0        3          50.0      -18.0     -26.5
DEMO-D>DEMO-B         3           79.0        3          67.0      -12.0     -15.2
overall: median 72.0 -> 50.0 min (-30.6 %)
```

`python -m changeover summary ...` ends with the planted findings:

```
CO012 warning CO-0007 S4 waiting inside the stop
CO014 warning CO-0012 - unassigned time 6.0 min
CO013 info CO-0019 - adjustment loss high
```

## Sample data

`python tools/gen_samples.py` writes `samples/events.csv`, `samples/steps.csv` and `samples/bad_steps.csv` (seed 72, same output every run). 40 events on `LINE-1` and `LINE-2`, products `DEMO-A` to `DEMO-D` (six ordered pairs), 2026-01-05 to 2026-04-24. `period` is `before` for `stop_at` before 2026-03-01. In "after" events most `prepare` and `transport` steps run before the stop and `adjust` is shorter. Planted cases, checked by `test_samples_expected`:

| Event | Finding |
| --- | --- |
| CO-0007 | CO012 (15-minute `wait` step S4) |
| CO-0012 | CO014 (6-minute gap) |
| CO-0019 | CO013 (adjust + trial is 55 % of C) |
| CO-0023 | CO011 (`clean` step S4 with `movable = yes`) |

`check` finds no data finding on `events.csv` + `steps.csv`. The rule finding CO010 is expected on every `prepare` or `transport` step that still runs inside the stop (51 steps); no other finding appears. Top three Pareto pairs: `DEMO-C>DEMO-A`, `DEMO-A>DEMO-B`, `DEMO-B>DEMO-C`. `bad_steps.csv` gives CO003 (step S9 ends before it starts) and CO004 (unknown event `CO-9999`); the report commands exit 2.

## Design notes

- The stop window is the source of truth. The two timestamps `stop_at` and `first_good_at` are easy to log and define C without argument. A step is internal only for the part inside W, so a step that starts before the stop is split, not guessed.
- Parallel work is not hidden. Internal minutes are summed per step, and covered time is the union. The difference is shown as overlap, so a crew that works in parallel does not make unassigned time negative.
- Medians, not means, in `compare`. Changeover times have few events per pair and a long tail; one bad event moves a mean a lot. `pareto` shows mean and median side by side.
- Times are floats in seconds inside the code and rounded to 1 decimal minute only in the output.

## Limits

Out of scope: time zones and daylight-saving changes (local times only, no time zone is accepted); live machine or MES data; video or stopwatch capture; operator names and per-operator analysis; parallel crew balancing; changeover sequence optimization; cost in money; charts; significance tests; a recommended standard work document. A candidate step is a rule match, not a decision. Movable minutes add up per step, so parallel candidate steps count twice.

## References

- Shingo, S., "A Revolution in Manufacturing: The SMED System", Productivity Press, 1985 (English edition). Source of the internal and external setup terms.
- ISO 22400-2:2014 with Amd 1:2017, context for setup time (no newer edition found at the time of writing; not confirmed on iso.org). The tool does not calculate its KPIs.
- ISO 8601-1:2019, date and time format of the input.

All data is synthetic.
