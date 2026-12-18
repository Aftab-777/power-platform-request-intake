# Build guide

Building the full solution takes about two hours in a Microsoft 365 tenant. A free [Microsoft 365 Developer Program](https://developer.microsoft.com/microsoft-365/dev-program) tenant or a [Power Apps Developer Plan](https://www.microsoft.com/power-platform/products/power-apps/free) environment works, and nothing here needs a premium connector.

## 1. Create the SharePoint lists (10 minutes)

1. Create a SharePoint team site, for example `/sites/ServiceDesk`.
2. Install PnP PowerShell and register an app once (see the comment at the top of the script).
3. Run:

   ```powershell
   ./sharepoint/Provision-Lists.ps1 -SiteUrl https://<tenant>.sharepoint.com/sites/ServiceDesk -ClientId <app-id>
   ```

4. Open **RequestCategories** and replace the `contoso.example` addresses with real mailboxes in your tenant.

To build by hand instead, create the two lists with the columns in `sharepoint/list-schema.json` (use the internal names exactly, because the formulas and flows refer to them), set the defaults for Priority and Status, and turn on versioning for ServiceRequests.

## 2. Build the canvas app (60 minutes)

1. In [Power Apps](https://make.powerapps.com), create a blank canvas app (tablet or phone).
2. Add data sources: `ServiceRequests`, `RequestCategories` and *Office 365 Users*.
3. Paste the **App.Formulas** block from `canvas-app/POWER_FX.md`.
4. Build the five screens in order: `scrHome`, `scrNew`, `scrDetail`, `scrQueue`, `scrWork`. Each section of `POWER_FX.md` lists the controls, their names and their formulas.
5. Open **App checker** and clear every error and delegation warning before you publish.
6. Save, publish, and share with the requester and owner groups.

## 3. Build the flows (40 minutes)

Create the three flows in [Power Automate](https://make.powerautomate.com), following `power-automate/01-route-and-approve.md`, `02-notify-status-change.md` and `03-daily-overdue-digest.md`. Rename actions to the bold names in each file so the expressions work as written.

Build them inside a **solution** (Solutions > New solution) and add the app to the same solution. That keeps connection references together and lets you export everything as one file.

## 4. Test

Work through `docs/TEST_PLAN.md`. Take screenshots of the app screens, an approval email and a flow run history, and save them in `docs/screenshots/`.

## 5. Export and report

- **Solution export:** Solutions > select the solution > Export > Unmanaged. Save the zip in `solution/` to keep a versioned copy.
- **Data export:** in the ServiceRequests list choose *Export > Export to CSV*, then rename columns to match `data/sample_service_requests.csv` (the internal names) and run:

  ```bash
  python scripts/report.py path/to/export.csv --as-of 2026-12-15
  ```

  The script checks every row (request IDs, due dates, status and approval consistency) and stops with a list of problems if anything fails.
