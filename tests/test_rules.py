import csv
import json
import sys
import unittest
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import report  # noqa: E402
from rules import business_days_between, due_date, needs_approval, next_business_day, request_id  # noqa: E402


def brute_force_due(submitted: date, target: int) -> date:
    day = next_business_day(submitted)
    added = 0
    while added < target:
        day += timedelta(days=1)
        if day.weekday() < 5:
            added += 1
    return day


class DueDateTests(unittest.TestCase):
    def test_closed_form_matches_day_by_day_count(self):
        start = date(2026, 1, 1)
        for offset in range(60):
            for target in range(0, 16):
                d = start + timedelta(days=offset)
                self.assertEqual(due_date(d, target), brute_force_due(d, target), (d, target))

    def test_known_examples(self):
        self.assertEqual(due_date(date(2026, 12, 18), 1), date(2026, 12, 21))  # Friday + 1 -> Monday
        self.assertEqual(due_date(date(2026, 12, 19), 0), date(2026, 12, 21))  # Saturday -> Monday
        self.assertEqual(due_date(date(2026, 12, 14), 5), date(2026, 12, 21))  # Monday + 5 -> Monday

    def test_negative_target_rejected(self):
        with self.assertRaises(ValueError):
            due_date(date(2026, 12, 14), -1)


class OtherRuleTests(unittest.TestCase):
    def test_business_days_between(self):
        self.assertEqual(business_days_between(date(2026, 12, 18), date(2026, 12, 21)), 1)
        self.assertEqual(business_days_between(date(2026, 12, 14), date(2026, 12, 14)), 0)
        self.assertEqual(business_days_between(date(2026, 12, 14), date(2026, 12, 21)), 5)

    def test_needs_approval(self):
        self.assertTrue(needs_approval(True, 0, 1000))
        self.assertTrue(needs_approval(False, 1000, 1000))
        self.assertFalse(needs_approval(False, 999.99, 1000))
        self.assertFalse(needs_approval(False, None, 1000))

    def test_request_id(self):
        self.assertEqual(request_id(42), "SR-00042")


class DataTests(unittest.TestCase):
    def setUp(self):
        self.rows = report.load(report.DEFAULT_INPUT)
        self.cats = report.categories()

    def test_sample_passes_validation(self):
        self.assertEqual(report.validate(self.rows, self.cats), [])

    def test_validation_catches_bad_due_date(self):
        bad = [dict(self.rows[0], DueDate="2000-01-01")]
        self.assertTrue(any("due date" in p for p in report.validate(bad, self.cats)))

    def test_validation_catches_duplicates(self):
        problems = report.validate([self.rows[0], self.rows[0]], self.cats)
        self.assertTrue(any("duplicate" in p for p in problems))

    def test_summary_totals_reconcile(self):
        s = report.summarise(self.rows, report.DEFAULT_AS_OF)
        self.assertEqual(sum(s["status_counts"].values()), len(self.rows))
        self.assertEqual(sum(c["requests"] for c in s["by_category"].values()), len(self.rows))
        self.assertEqual(sum(s["open_age"].values()), s["overall"]["open"])
        a = s["approvals"]
        self.assertEqual(a["approved"] + a["rejected"] + a["pending"], a["needed"])


class SchemaTests(unittest.TestCase):
    def setUp(self):
        self.schema = json.loads((ROOT / "sharepoint" / "list-schema.json").read_text(encoding="utf-8"))
        self.lists = {l["title"]: l for l in self.schema["lists"]}

    def test_lookup_target_is_created_first(self):
        order = [l["title"] for l in self.schema["lists"]]
        for l in self.schema["lists"]:
            for f in l["fields"]:
                if f["type"] == "Lookup":
                    self.assertLess(order.index(f["lookupList"]), order.index(l["title"]))

    def test_choice_defaults_are_valid(self):
        for l in self.schema["lists"]:
            for f in l["fields"]:
                if f["type"] == "Choice" and "default" in f:
                    self.assertIn(f["default"], f["choices"])

    def test_status_choices_match_rules(self):
        status = next(f for f in self.lists["ServiceRequests"]["fields"] if f["internalName"] == "Status")
        self.assertEqual(set(status["choices"]), set(report.OPEN_STATUSES + report.CLOSED_STATUSES))

    def test_seed_columns_match_schema(self):
        with open(ROOT / "sharepoint" / "categories.csv", newline="", encoding="utf-8") as f:
            header = next(csv.reader(f))
        names = [f["internalName"] for f in self.lists["RequestCategories"]["fields"]]
        self.assertEqual(header, names)

    def test_power_fx_and_flows_use_only_schema_columns(self):
        """Every ServiceRequests column named in the docs must exist in the schema."""
        fields = {f["internalName"] for f in self.lists["ServiceRequests"]["fields"]}
        display = {f["displayName"] for f in self.lists["ServiceRequests"]["fields"]}
        for path in (ROOT / "power-automate").glob("*.md"):
            text = path.read_text(encoding="utf-8")
            for token in __import__("re").findall(r"body/(\w+)", text):
                if token.startswith("_") or token in {"ID", "Created", "Modified", "Author", "Editor", "value"}:
                    continue
                self.assertIn(token, fields, f"{path.name}: unknown column {token}")
        self.assertTrue(display)


if __name__ == "__main__":
    unittest.main()
