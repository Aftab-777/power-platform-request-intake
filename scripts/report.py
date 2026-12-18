"""Build the service-desk KPI summary from a ServiceRequests list export.

Reads data/sample_service_requests.csv (or a real export with the same columns, see
docs/BUILD_GUIDE.md), validates it, and writes:
  - reports/kpi_summary.md   manager-ready summary
  - preview/data.js          data for the clickable web preview

Usage: python scripts/report.py [path/to/export.csv] [--as-of YYYY-MM-DD]
"""
from __future__ import annotations

import argparse
import csv
import json
import statistics
from collections import Counter, defaultdict
from datetime import date, datetime
from pathlib import Path

from rules import CLOSED_STATUSES, OPEN_STATUSES, business_days_between, due_date, is_overdue, request_id

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_INPUT = ROOT / "data" / "sample_service_requests.csv"
DEFAULT_AS_OF = date(2026, 12, 15)
REQUIRED = ["ID", "RequestID", "Title", "Category", "Priority", "Status", "Created", "DueDate",
            "NeedsApproval", "ApprovalOutcome", "ApprovedOn", "ResolvedOn"]


def parse_dt(value: str) -> datetime | None:
    return datetime.fromisoformat(value) if value else None


def load(path: Path) -> list[dict]:
    with open(path, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    if rows:
        missing = [c for c in REQUIRED if c not in rows[0]]
        if missing:
            raise ValueError(f"Export is missing columns: {', '.join(missing)}")
    return rows


def categories() -> dict[str, dict]:
    with open(ROOT / "sharepoint" / "categories.csv", newline="", encoding="utf-8") as f:
        return {row["Title"]: row for row in csv.DictReader(f)}


def validate(rows: list[dict], cats: dict[str, dict]) -> list[str]:
    """Return a list of data-quality problems. An empty list means the export passed."""
    problems = []
    seen = set()
    for r in rows:
        rid = r["RequestID"]
        if rid in seen:
            problems.append(f"{rid}: duplicate request ID")
        seen.add(rid)
        if rid != request_id(int(r["ID"])):
            problems.append(f"{rid}: request ID does not match item ID {r['ID']}")
        if r["Category"] not in cats:
            problems.append(f"{rid}: unknown category {r['Category']!r}")
            continue
        if r["Status"] not in OPEN_STATUSES + CLOSED_STATUSES:
            problems.append(f"{rid}: unknown status {r['Status']!r}")
        created = parse_dt(r["Created"])
        expected_due = due_date(created.date(), int(cats[r["Category"]]["TargetDays"]))
        if r["DueDate"] != expected_due.isoformat():
            problems.append(f"{rid}: due date {r['DueDate']} should be {expected_due}")
        resolved = parse_dt(r["ResolvedOn"])
        if (r["Status"] == "Resolved") != bool(resolved):
            problems.append(f"{rid}: ResolvedOn must be set only for resolved requests")
        if resolved and resolved < created:
            problems.append(f"{rid}: resolved before it was created")
        if r["NeedsApproval"] == "No" and r["ApprovalOutcome"] != "Not Required":
            problems.append(f"{rid}: approval outcome recorded on a request that needs no approval")
        if r["Status"] == "Rejected" and r["ApprovalOutcome"] != "Reject":
            problems.append(f"{rid}: rejected status without a rejection decision")
    return problems


def summarise(rows: list[dict], as_of: date) -> dict:
    cats = categories()
    by_cat = defaultdict(list)
    for r in rows:
        by_cat[r["Category"]].append(r)

    def resolution_stats(items: list[dict]) -> dict:
        resolved = [r for r in items if r["Status"] == "Resolved"]
        days = [business_days_between(parse_dt(r["Created"]).date(), parse_dt(r["ResolvedOn"]).date()) for r in resolved]
        on_time = [r for r in resolved if parse_dt(r["ResolvedOn"]).date() <= date.fromisoformat(r["DueDate"])]
        open_items = [r for r in items if r["Status"] in OPEN_STATUSES]
        overdue = [r for r in open_items if is_overdue(r["Status"], date.fromisoformat(r["DueDate"]), as_of)]
        return {
            "requests": len(items),
            "resolved": len(resolved),
            "open": len(open_items),
            "overdue": len(overdue),
            "on_time_pct": round(100 * len(on_time) / len(resolved), 1) if resolved else None,
            "median_days": statistics.median(days) if days else None,
        }

    decided = [r for r in rows if r["ApprovalOutcome"] in ("Approve", "Reject")]
    approval_days = [business_days_between(parse_dt(r["Created"]).date(), parse_dt(r["ApprovedOn"]).date()) for r in decided]
    open_rows = [r for r in rows if r["Status"] in OPEN_STATUSES]
    ages = Counter()
    for r in open_rows:
        age = business_days_between(parse_dt(r["Created"]).date(), as_of)
        ages["0-2" if age <= 2 else "3-5" if age <= 5 else "6-10" if age <= 10 else "11+"] += 1

    months = Counter(r["Created"][:7] for r in rows)
    return {
        "as_of": as_of.isoformat(),
        "overall": resolution_stats(rows),
        "status_counts": dict(Counter(r["Status"] for r in rows)),
        "approvals": {
            "needed": sum(r["NeedsApproval"] == "Yes" for r in rows),
            "decided": len(decided),
            "approved": sum(r["ApprovalOutcome"] == "Approve" for r in decided),
            "rejected": sum(r["ApprovalOutcome"] == "Reject" for r in decided),
            "pending": sum(r["ApprovalOutcome"] == "Pending" for r in rows),
            "median_days": statistics.median(approval_days) if approval_days else None,
        },
        "open_age": {k: ages.get(k, 0) for k in ("0-2", "3-5", "6-10", "11+")},
        "by_month": dict(sorted(months.items())),
        "by_category": {name: {"target_days": int(cats[name]["TargetDays"]), **resolution_stats(by_cat[name])}
                        for name in cats if by_cat[name]},
    }


def fmt(value, suffix="") -> str:
    return "n/a" if value is None else f"{value:g}{suffix}"


def write_markdown(s: dict, path: Path, source: str) -> None:
    o, a = s["overall"], s["approvals"]
    lines = [
        "# Service request KPI summary",
        "",
        f"Snapshot date: **{s['as_of']}** · Source: `{source}` (synthetic sample data) · Generated by `scripts/report.py`",
        "",
        "## Headline measures",
        "",
        "| Measure | Result |",
        "|---|---:|",
        f"| Requests submitted | {o['requests']} |",
        f"| Resolved | {o['resolved']} |",
        f"| Open | {o['open']} |",
        f"| Open and past due date | {o['overdue']} |",
        f"| Resolved on or before due date | {fmt(o['on_time_pct'], '%')} |",
        f"| Median business days to resolve | {fmt(o['median_days'])} |",
        f"| Requests that needed approval | {a['needed']} |",
        f"| Approved / rejected / pending | {a['approved']} / {a['rejected']} / {a['pending']} |",
        f"| Median business days to an approval decision | {fmt(a['median_days'])} |",
        "",
        "## By category",
        "",
        "| Category | Target days | Requests | Resolved | On time | Median days | Open | Overdue |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for name, c in s["by_category"].items():
        lines.append(f"| {name} | {c['target_days']} | {c['requests']} | {c['resolved']} | {fmt(c['on_time_pct'], '%')} "
                     f"| {fmt(c['median_days'])} | {c['open']} | {c['overdue']} |")
    lines += [
        "",
        "## Open request age (business days since submission)",
        "",
        "| Age | Requests |",
        "|---|---:|",
        *[f"| {k} | {v} |" for k, v in s["open_age"].items()],
        "",
        "## Notes",
        "",
        "- Business days count Monday to Friday only. Statutory holidays are not excluded, matching the flow.",
        "- On-time compares the resolved date with the due date set when the request was created; approval time counts against the target.",
        "- Rejected and cancelled requests are excluded from resolution measures.",
        "- The data is fictional and exists to demonstrate the reporting; it says nothing about a real organization.",
        "",
    ]
    path.write_text("\n".join(lines), encoding="utf-8")


def write_preview_data(rows: list[dict], s: dict, path: Path) -> None:
    cats = categories()
    payload = {
        "summary": s,
        "categories": [{"name": n, "targetDays": int(c["TargetDays"]), "requiresApproval": c["RequiresApproval"] == "TRUE",
                        "threshold": float(c["ApprovalThreshold"])} for n, c in cats.items()],
        "requests": rows,
    }
    path.write_text("// Generated by scripts/report.py. Do not edit by hand.\nwindow.REQUEST_DATA = "
                    + json.dumps(payload, indent=1) + ";\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("input", nargs="?", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--as-of", type=date.fromisoformat, default=DEFAULT_AS_OF)
    args = parser.parse_args()

    rows = load(args.input)
    problems = validate(rows, categories())
    if problems:
        print("Data-quality checks failed:")
        print("\n".join(f"  - {p}" for p in problems))
        return 1
    s = summarise(rows, args.as_of)
    try:
        source = args.input.resolve().relative_to(ROOT).as_posix()
    except ValueError:
        source = args.input.name
    write_markdown(s, ROOT / "reports" / "kpi_summary.md", source)
    write_preview_data(rows, s, ROOT / "preview" / "data.js")
    print(f"{len(rows)} requests passed {len(REQUIRED)} column checks and all row checks.")
    print("Wrote reports/kpi_summary.md and preview/data.js")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
