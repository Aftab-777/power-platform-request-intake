# Service Request Intake on Power Platform

An independent portfolio project by **Aftab Ahmed** that replaces email-based IT, facilities and safety requests with a Microsoft Power Platform solution: a SharePoint data model, a Power Apps canvas app, three Power Automate flows with approvals, and operational reporting.

**SharePoint lists · Power Apps (Power Fx) · Power Automate approvals · Python reporting · 84 fictional requests**

[![Validate and publish preview](https://github.com/Aftab-777/power-platform-request-intake/actions/workflows/validate.yml/badge.svg)](https://github.com/Aftab-777/power-platform-request-intake/actions/workflows/validate.yml)

![New request screen with approval hint](docs/screenshots/new-request.jpg)

*Screenshot of the web preview (HTML and JavaScript), not of Power Apps.*

## Explore

- [Try the clickable preview](https://aftab-777.github.io/power-platform-request-intake/): switch between the requester, service desk and manager views. No login required.
- [Solution design](docs/DESIGN.md): problem, users, architecture, data model, status lifecycle, decisions and security.
- [Canvas app formulas](canvas-app/POWER_FX.md): every screen, control and Power Fx formula.
- Flows: [route and approve](power-automate/01-route-and-approve.md) · [status emails](power-automate/02-notify-status-change.md) · [daily overdue digest](power-automate/03-daily-overdue-digest.md)
- [Project walkthrough](docs/PROJECT_WALKTHROUGH.md): plain-language explanation, validation status and demo steps.
- [Build guide](docs/BUILD_GUIDE.md) · [Test plan](docs/TEST_PLAN.md) · [KPI summary](reports/kpi_summary.md)

The web preview mirrors the canvas app's screens and rules so the solution can be explored without a Microsoft 365 account. The screenshots show that preview. The SharePoint setup script passes a PowerShell syntax check, and the business rules, data and schema are covered by automated tests, but the app and flows have **not yet been built and run in a Microsoft 365 tenant**; the [build guide](docs/BUILD_GUIDE.md) and [test plan](docs/TEST_PLAN.md) describe how.

## What it does

1. **Submit:** staff pick a category, describe the problem and give an estimated cost. Before they submit, the app tells them the target time and whether a manager must approve.
2. **Route:** a flow stamps a reference number (`SR-00042`) and a due date in business days, then decides whether approval is needed from rules stored in a category list.
3. **Approve:** approvers decide from Outlook or Teams. The outcome, comments and time are written back to the request.
4. **Work:** category owners see their queue sorted by due date, claim requests and resolve them with notes. Requesters are emailed at each step.
5. **Follow up:** owners get one email each weekday listing their overdue requests.
6. **Report:** a script validates a list export and produces on-time, turnaround, approval and backlog measures.

## Snapshot findings (synthetic data)

Snapshot date **December 15, 2026**, 84 requests submitted from October 1.

| Measure | Result |
|---|---:|
| Resolved | 60 |
| Open (of which past due) | 10 (6) |
| Resolved on or before due date | 48.3% |
| Median business days to resolve | 4 |
| Approved / rejected / pending | 39 / 10 / 2 |
| Median business days to an approval decision | 2 |

IT Access and Accounts needs approval every time, and approval days count against its 2-day target, so only 15.4% of those requests finished on time. In a real service desk that would point to a process change, such as pre-approved access bundles or a target that excludes approval time, rather than to slow work. [Full summary](reports/kpi_summary.md).

The data is fictional and exists only to demonstrate the solution.

## Design choices

- **Rules live in data.** Target days, owners, approvers and cost thresholds sit in a `RequestCategories` list, so changing a rule means editing a row, not republishing the app or flows.
- **One authoritative calculation.** The flow sets the due date and reference number for every item. The app only previews them. The same business-day formula is implemented in `scripts/rules.py` and tested against a day-by-day count.
- **Delegation-aware formulas.** Gallery filters use equality on Person and Choice columns, which SharePoint can delegate, and the setup script indexes the filtered columns.
- **Reusable app logic.** Named formulas and user-defined functions define status colours and the overdue rule once for every screen.
- **Standard licences only.** SharePoint, Approvals, Office 365 Outlook and Office 365 Users are all standard connectors.
- **Change detection.** The status email flow uses *Get changes for an item* and a trigger condition, so edits that do not change status send nothing.

## Repository contents

| Path | Contents |
|---|---|
| `sharepoint/` | `list-schema.json` (both lists), `categories.csv` (starter rules), `Provision-Lists.ps1` (PnP PowerShell setup) |
| `canvas-app/` | Screens, controls and Power Fx formulas |
| `power-automate/` | Step-by-step definitions and expressions for the three flows |
| `scripts/` | Shared business rules, sample data generator, KPI report and validation |
| `data/` | Synthetic ServiceRequests export |
| `reports/` | Generated KPI summary |
| `preview/` | Clickable web preview, published to GitHub Pages |
| `tests/` | Rule, data-quality and schema consistency tests |
| `docs/` | Design, build guide, test plan and screenshots |

## Run locally

Requires Python 3.10 or later. No packages to install.

```bash
python -m unittest discover -s tests -v   # rules, data quality and schema checks
python scripts/generate_sample_data.py     # rebuild the synthetic export
python scripts/report.py                   # validate it and write the KPI summary and preview data
python -m http.server -d preview 8000      # then open http://localhost:8000
```

Every push runs the same checks in GitHub Actions and publishes the preview only if they pass.

## Build it in Microsoft 365

See the [build guide](docs/BUILD_GUIDE.md). It takes about two hours in a free developer tenant and needs no premium licences.

## License

[MIT](LICENSE)
