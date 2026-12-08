"""Review synthetic gravity stormwater runs. This tool never edits source data."""
import argparse
import csv
import json
from collections import Counter
from decimal import Decimal, InvalidOperation
from pathlib import Path

DEMO = Path(__file__).resolve().parent / "synthetic_site.json"
TOL_FT = Decimal("0.02")  # Demo threshold, not a compliance standard.


def ident(value):
    return value.strip().upper() if isinstance(value, str) else ""


def number(value):
    try:
        result = Decimal(str(value))
        return result if result.is_finite() else None
    except InvalidOperation:
        return None


def evidence_key(row):
    return tuple(ident(row.get(k)) for k in ("pipe_id", "structure_id", "end"))


def collection(data, name):
    rows = data.get(name)
    if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
        raise ValueError(f"{name} must contain a list of objects")
    return rows


def review(data):
    """Return a PASS/HOLD row for each pipe; PASS only means these checks passed."""
    if not isinstance(data, dict):
        raise ValueError("The input must be a JSON object")
    pipes = collection(data, "pipes")
    if not pipes:
        raise ValueError("The input must include at least one pipe")
    counts = Counter(ident(row.get("pipe_id")) for row in pipes)
    index = {}
    for row in collection(data, "field_shots"):
        index.setdefault(evidence_key(row), []).append(row)
    results = []
    for row in pipes:
        pid = ident(row.get("pipe_id"))
        upstream, downstream = (ident(row.get(k)) for k in ("upstream_id", "downstream_id"))
        length, up, down = (number(row.get(k)) for k in
                            ("length_ft", "upstream_invert_ft", "downstream_invert_ft"))
        checks = []

        def hold(flag, note):
            checks.append((flag, note))

        if not pid:
            hold("MISSING_PIPE_ID", "Pipe ID is blank.")
        elif counts[pid] > 1:
            hold("DUPLICATE_PIPE_ID", f"{pid} appears more than once.")
        if not upstream or not downstream or upstream == downstream:
            hold("INVALID_ENDPOINTS", "Provide two distinct structure IDs.")
        if length is None or length <= 0:
            hold("INVALID_LENGTH", "Horizontal pipe length must be positive and finite.")
        if up is None or down is None:
            hold("INVALID_INVERT", "Both entered inverts must be finite elevations in feet.")
        slope = None
        if length is not None and length > 0 and up is not None and down is not None:
            slope = (up - down) / length * 100
            if slope < 0:
                hold("REVERSE_SLOPE", "The entered downstream invert is higher than upstream.")
            elif slope == 0:
                hold("ZERO_SLOPE", "The entered inverts are equal.")
        refs = []
        for end, sid, entered in (("UPSTREAM", upstream, up), ("DOWNSTREAM", downstream, down)):
            matches = index.get((pid, sid, end), [])
            if not matches:
                hold("MISSING_FIELD_EVIDENCE", f"{end} {sid}: no shot for {pid}.")
                continue
            if len(matches) != 1:
                hold("DUPLICATE_FIELD_EVIDENCE", f"{end} {sid}: multiple shots for {pid}.")
                continue
            shot = matches[0]
            ref, field_elev = ident(shot.get("shot_id")), number(shot.get("invert_ft"))
            if ref:
                refs.append(ref)
            note = shot.get("crew_note")
            if not ref or not isinstance(note, str) or not note.strip() or field_elev is None:
                hold("INCOMPLETE_FIELD_EVIDENCE", f"{end} {sid}: need shot ID, elevation and crew note.")
            if ident(shot.get("quality")) != "MEASURED":
                hold("UNVERIFIED_FIELD_SHOT", f"{end} {sid}: {ref or 'shot'} is not marked measured.")
            if entered is not None and field_elev is not None:
                if abs(entered - field_elev) > TOL_FT:
                    hold("INVERT_MISMATCH",
                         f"{end} {sid}: entered {entered} ft vs {ref or 'shot'} at {field_elev} ft.")
        results.append(dict(
            pipe_id=pid, upstream_id=upstream, downstream_id=downstream,
            status="HOLD" if checks else "PASS",
            slope_pct="" if slope is None else f"{slope:.3f}",
            evidence_shots="; ".join(refs),
            flags="; ".join(dict.fromkeys(flag for flag, _ in checks)),
            review_notes=" | ".join(note for _, note in checks) or
                         "Both inverts match their pipe-specific field shots within 0.02 ft.",
        ))
    return results


def spreadsheet_text(value):
    """Prevent input-derived text from being treated as a spreadsheet formula."""
    return "'" + value if value.lstrip().startswith(("=", "+", "-", "@")) else value


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", nargs="?", type=Path, default=DEMO)
    parser.add_argument("-o", "--output", type=Path, default=Path("out/qa_review_report.csv"))
    args = parser.parse_args(argv)
    if args.input.resolve() == args.output.resolve():
        parser.error("input and output must be different files")
    try:
        results = review(json.loads(args.input.read_text(encoding="utf-8")))
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("w", newline="", encoding="utf-8") as report:
            writer = csv.DictWriter(report, fieldnames=results[0].keys())
            writer.writeheader()
            writer.writerows(
                {key: value if key == "slope_pct" else spreadsheet_text(value)
                 for key, value in row.items()}
                for row in results
            )
    except (OSError, ValueError, ArithmeticError) as exc:
        parser.exit(2, f"QA error: {exc}\n")
    for row in results:
        slope_label = row["slope_pct"] + "%" if row["slope_pct"] else "N/A"
        print(f'{row["status"]:4} {row["pipe_id"]:8} {slope_label:>8}  {row["flags"]}')
    print(f"Report: {args.output}")
    return int(any(row["status"] == "HOLD" for row in results))


if __name__ == "__main__":
    raise SystemExit(main())
