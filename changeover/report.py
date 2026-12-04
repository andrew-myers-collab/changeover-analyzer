"""Format rows as text, JSON, or CSV."""
import csv
import io
import json


def _cell(v):
    if v is None:
        return "-"
    if isinstance(v, float):
        return f"{v:.1f}"
    return str(v)


def table(columns, rows):
    """Aligned text table. Numbers are right aligned."""
    cells = [[_cell(r.get(c)) for c in columns] for r in rows]
    widths = [max([len(c)] + [len(row[i]) for row in cells])
              for i, c in enumerate(columns)]
    num = [all(isinstance(r.get(c), (int, float)) or r.get(c) in (None, "")
               for r in rows) for c in columns]

    def line(vals):
        return "  ".join(v.rjust(w) if n else v.ljust(w)
                         for v, w, n in zip(vals, widths, num)).rstrip()
    return "\n".join([line(columns)] + [line(r) for r in cells])


def findings_text(findings):
    return "\n".join(
        f"{f.id} {f.severity} {f.event_id or '-'} {f.step_id or '-'} {f.message}"
        for f in findings)


def render(command, columns, rows, findings, fmt, text_findings=(), footer=""):
    """Return the output string. text_findings is the part shown in text mode."""
    if fmt == "json":
        doc = {"command": command, "rows": rows,
               "findings": [f.as_dict() for f in findings]}
        return json.dumps(doc, indent=2, sort_keys=True)
    if fmt == "csv":
        buf = io.StringIO()
        w = csv.writer(buf, lineterminator="\n")
        w.writerow(columns)
        for r in rows:
            w.writerow([_cell(r.get(c)) if r.get(c) != "" else "" for c in columns])
        return buf.getvalue().rstrip("\n")
    parts = [table(columns, rows)]
    if footer:
        parts.append(footer)
    if text_findings:
        parts.append("findings:\n" + findings_text(text_findings))
    return "\n".join(parts)
