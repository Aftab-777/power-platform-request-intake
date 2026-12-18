"""Generate a reproducible synthetic export of the ServiceRequests list.

All people, locations and requests are fictional. The generator applies the same
rules as the Power Automate flow (due dates, approval routing, request IDs), so the
sample behaves like data the real solution would produce.

Usage: python scripts/generate_sample_data.py
"""
from __future__ import annotations

import csv
import random
from datetime import date, datetime, time, timedelta
from pathlib import Path

from rules import due_date, needs_approval, next_business_day, request_id

ROOT = Path(__file__).resolve().parent.parent
SNAPSHOT = date(2026, 12, 15)
START = date(2026, 10, 1)
END = date(2026, 12, 14)
COUNT = 84
SEED = 20261215

REQUESTERS = [
    ("Maya Thompson", "Finance"), ("Daniel Okafor", "Operations"), ("Priya Nair", "Human Resources"),
    ("Liam Chen", "Customer Service"), ("Sofia Martinez", "Communications"), ("Noah Belanger", "Operations"),
    ("Grace Kim", "Finance"), ("Owen Running Bird", "Planning"), ("Hannah Weiss", "Customer Service"),
    ("Arjun Mehta", "Planning"),
]
ASSIGNEES = {
    "it.servicedesk@contoso.example": ["Ravi Sandhu", "Emily Tran"],
    "facilities@contoso.example": ["Marco Rossi", "Jenna Clarke"],
    "safety@contoso.example": ["Fatima Yusuf"],
}
LOCATIONS = ["Head Office, Floor 2", "Head Office, Floor 3", "Head Office, Floor 4",
             "South Service Centre", "North Service Centre", "Warehouse"]
TITLES = {
    "IT Access and Accounts": ["New hire account setup", "Access to shared finance folder", "Reset MFA device",
                               "Add user to Teams channel", "Reporting database read access"],
    "Hardware and Equipment": ["Replace failing laptop battery", "Second monitor for workstation",
                               "Headset for call queue", "Docking station not detecting display", "New laptop for analyst"],
    "Software Purchase": ["Visio licence", "Adobe Acrobat Pro licence", "Survey tool subscription", "Power BI Pro licence"],
    "Facilities Maintenance": ["Office too cold near windows", "Flickering lights in meeting room", "Broken desk chair",
                               "Leaking tap in kitchen", "Door badge reader not working"],
    "Room and Event Setup": ["All-staff meeting room setup", "Training room projector setup", "Client workshop catering layout"],
    "Health and Safety": ["Wet floor near entrance", "First aid kit restock", "Blocked fire exit", "Ergonomic assessment"],
}
COSTS = {
    "IT Access and Accounts": (0, 0), "Hardware and Equipment": (40, 2200), "Software Purchase": (150, 900),
    "Facilities Maintenance": (0, 3200), "Room and Event Setup": (0, 2600), "Health and Safety": (0, 400),
}
PRIORITY_WEIGHTS = {"Low": 2, "Normal": 6, "High": 2, "Urgent": 1}

FIELDS = ["ID", "RequestID", "Title", "Category", "Priority", "Status", "Location", "EstimatedCost",
          "RequestedBy", "Department", "AssignedTo", "Created", "DueDate", "NeedsApproval",
          "ApprovalOutcome", "ApprovedOn", "ResolvedOn"]


def load_categories() -> dict[str, dict]:
    with open(ROOT / "sharepoint" / "categories.csv", newline="", encoding="utf-8") as f:
        return {row["Title"]: row for row in csv.DictReader(f)}


def add_business_days(day: date, n: int) -> date:
    return due_date(day, n)


def work_time(rng: random.Random, day: date) -> datetime:
    return datetime.combine(day, time(rng.randint(8, 16), rng.choice([0, 10, 20, 30, 40, 50])))


def time_after(rng: random.Random, day: date, earliest: datetime) -> datetime:
    """A working-hours timestamp on day that is never before earliest."""
    stamp = work_time(rng, day)
    if stamp <= earliest:
        stamp = earliest + timedelta(minutes=rng.choice([30, 60, 90, 120]))
    return stamp


def generate() -> list[dict]:
    rng = random.Random(SEED)
    categories = load_categories()
    names = list(categories)
    weights = [3, 4, 1.5, 4, 1.5, 1]
    span = (END - START).days
    rows = []
    for i in range(1, COUNT + 1):
        submitted = START + timedelta(days=rng.randint(0, span))
        if submitted.weekday() >= 5 and rng.random() < 0.8:  # most requests arrive on weekdays
            submitted = next_business_day(submitted)
        created = work_time(rng, submitted)
        cat_name = rng.choices(names, weights)[0]
        cat = categories[cat_name]
        low, high = COSTS[cat_name]
        cost = 0 if high == 0 or (low == 0 and rng.random() < 0.35) else round(rng.uniform(low, high) / 5) * 5
        requester, dept = rng.choice(REQUESTERS)
        due = due_date(submitted, int(cat["TargetDays"]))
        approval = needs_approval(cat["RequiresApproval"] == "TRUE", cost, float(cat["ApprovalThreshold"]))

        row = {
            "ID": i, "RequestID": request_id(i), "Title": rng.choice(TITLES[cat_name]), "Category": cat_name,
            "Priority": "Urgent" if cat_name == "Health and Safety" and rng.random() < 0.5
            else rng.choices(list(PRIORITY_WEIGHTS), list(PRIORITY_WEIGHTS.values()))[0],
            "Location": rng.choice(LOCATIONS), "EstimatedCost": f"{cost:.2f}", "RequestedBy": requester,
            "Department": dept, "AssignedTo": "", "Created": created.isoformat(timespec="minutes"),
            "DueDate": due.isoformat(), "NeedsApproval": "Yes" if approval else "No",
            "ApprovalOutcome": "Not Required", "ApprovedOn": "", "ResolvedOn": "", "Status": "Submitted",
        }
        age = (SNAPSHOT - submitted).days
        work_start = submitted
        if approval:
            decided = add_business_days(submitted, rng.choice([0, 1, 1, 2, 2, 3, 5]))
            if decided >= SNAPSHOT or (age < 4 and rng.random() < 0.6):
                row.update(Status="Pending Approval", ApprovalOutcome="Pending")
                rows.append(row)
                continue
            approved_at = time_after(rng, decided, created)
            row["ApprovedOn"] = approved_at.isoformat(timespec="minutes")
            if rng.random() < 0.12:
                row.update(Status="Rejected", ApprovalOutcome="Reject")
                rows.append(row)
                continue
            row["ApprovalOutcome"] = "Approve"
            work_start = decided
        else:
            approved_at = created

        if rng.random() < 0.04:
            row["Status"] = "Cancelled"
            rows.append(row)
            continue
        row["AssignedTo"] = rng.choice(ASSIGNEES[cat["OwnerEmail"]])
        target = int(cat["TargetDays"])
        # Most work lands near the target; a tail runs late.
        effort = max(0, round(rng.lognormvariate(0, 0.6) * target * 0.8))
        if rng.random() < 0.2:
            effort += rng.randint(2, 12)
        resolved = add_business_days(work_start, effort)
        stalled = rng.random() < 0.08  # waiting on parts, vendors or the requester
        if resolved >= SNAPSHOT or stalled:
            row["Status"] = "In Progress" if rng.random() < 0.7 else "Assigned"
        else:
            row["Status"] = "Resolved"
            row["ResolvedOn"] = time_after(rng, resolved, approved_at).isoformat(timespec="minutes")
        rows.append(row)
    return rows


def main() -> None:
    rows = generate()
    out = ROOT / "data" / "sample_service_requests.csv"
    with open(out, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    print(f"Wrote {len(rows)} requests to {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
