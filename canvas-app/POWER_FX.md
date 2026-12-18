# Canvas app: screens, controls and Power Fx

**App:** Service Request Intake · **Format:** Tablet or phone (the formulas work for both) · **Data sources:** `ServiceRequests`, `RequestCategories` (SharePoint) and `Office365Users`

Control names below are the names used in every formula. Rename controls to match as you build. `docs/BUILD_GUIDE.md` walks through the build in order.

## App

**App.Formulas** (named formulas, recalculated automatically, no OnStart needed)

```powerfx
// Who is using the app
CurrentEmail = User().Email;
CurrentUserRecord = {
    '@odata.type': "#Microsoft.Azure.Connectors.SharePoint.SPListExpandedUser",
    Claims: "i:0#.f|membership|" & Lower(User().Email),
    Department: "",
    DisplayName: User().FullName,
    Email: User().Email,
    JobTitle: "",
    Picture: ""
};

// Category owners triage their categories in the Queue screen
ActiveCategories = Filter(RequestCategories, IsActive);
MyOwnedCategories = Filter(RequestCategories, Lower(OwnerEmail) = Lower(CurrentEmail));
IsServiceDesk = !IsEmpty(MyOwnedCategories);

// Status groups and colours used across screens
OpenStatuses = ["Submitted", "Pending Approval", "Assigned", "In Progress"];
StatusColour(status: Text): Color =
    Switch(status,
        "Submitted", ColorValue("#5B6770"),
        "Pending Approval", ColorValue("#B26A00"),
        "Assigned", ColorValue("#1F5FA8"),
        "In Progress", ColorValue("#1F5FA8"),
        "Resolved", ColorValue("#2E7D32"),
        ColorValue("#8A1C1C"));
IsOverdue(due: DateTime, status: Text): Boolean = !IsBlank(due) && due < Today() && status in OpenStatuses;
```

`StatusColour` and `IsOverdue` are user-defined functions. Turn on **Settings > Updates > New > User-defined functions** if your environment has not enabled them yet.

**App.StartScreen**

```powerfx
If(IsServiceDesk && !IsBlank(Param("queue")), scrQueue, scrHome)
```

## scrHome: My requests

| Control | Property | Formula |
|---|---|---|
| `drpStatusFilter` (Dropdown) | Items | `["All", "Open", "Submitted", "Pending Approval", "Assigned", "In Progress", "Resolved", "Rejected", "Cancelled"]` |
| | Default | `"Open"` |
| `galMyRequests` (Vertical gallery) | Items | see below |
| `lblTitle` (in gallery) | Text | `ThisItem.RequestID & "  " & ThisItem.Title` |
| `lblMeta` (in gallery) | Text | `ThisItem.Category.Value & " · Due " & Text(ThisItem.DueDate, "mmm d")` |
| `lblStatusPill` (in gallery) | Text | `ThisItem.Status.Value` |
| | Fill | `StatusColour(ThisItem.Status.Value)` |
| `icoOverdue` (in gallery) | Visible | `IsOverdue(ThisItem.DueDate, ThisItem.Status.Value)` |
| `galMyRequests` | OnSelect | `Set(varRequest, ThisItem); Navigate(scrDetail, ScreenTransition.Cover)` |
| `btnNew` | OnSelect | `NewForm(frmRequest); Navigate(scrNew, ScreenTransition.Cover)` |
| `btnQueue` | Visible | `IsServiceDesk` |
| | OnSelect | `Navigate(scrQueue, ScreenTransition.None)` |
| `lblEmpty` | Visible | `IsEmpty(galMyRequests.AllItems)` |

**galMyRequests.Items**

```powerfx
SortByColumns(
    Filter(
        ServiceRequests,
        RequestedBy.Email = CurrentEmail,
        Switch(
            drpStatusFilter.Selected.Value,
            "All", true,
            "Open", Status.Value = "Submitted" || Status.Value = "Pending Approval"
                    || Status.Value = "Assigned" || Status.Value = "In Progress",
            Status.Value = drpStatusFilter.Selected.Value
        )
    ),
    "Created",
    SortOrder.Descending
)
```

Delegation: equality on a Person column's `Email` and on a Choice column's `Value` both delegate to SharePoint, so this works on large lists. If Studio shows a delegation warning on the `Switch`, replace it with three galleries' worth of `If` branches, or keep it: one user's requests stay well under the 2,000-row limit.

## scrNew: New request

| Control | Property | Formula |
|---|---|---|
| `frmRequest` (Edit form) | DataSource | `ServiceRequests` |
| | DefaultMode | `FormMode.New` |
| | Fields shown | Summary, Category, Priority, Location, Details, Estimated Cost (CAD), Attachments |
| Category card: `cmbCategory` | Items | `ActiveCategories` |
| | DisplayFields / SearchFields | `["Title"]` |
| Requested By card (hidden, `Visible = false`) | Default (card) | `CurrentUserRecord` |
| Status, Request ID, Due Date, approval and resolution cards | | Remove from the form. SharePoint defaults and Flow 1 set them. |
| `lblApprovalHint` | Text | see below |
| `btnSubmit` | DisplayMode | `If(frmRequest.Valid && !IsBlank(cmbCategory.Selected), DisplayMode.Edit, DisplayMode.Disabled)` |
| | OnSelect | `SubmitForm(frmRequest)` |
| `frmRequest` | OnSuccess | `Notify("Request submitted. A confirmation email with your reference number is on its way.", NotificationType.Success); Set(varRequest, frmRequest.LastSubmit); Navigate(scrDetail, ScreenTransition.UnCover)` |
| | OnFailure | `Notify("Your request was not saved: " & frmRequest.Error, NotificationType.Error)` |
| `btnCancelNew` | OnSelect | `ResetForm(frmRequest); Back()` |

**lblApprovalHint.Text** (tells the requester up front that approval will be needed, using the same rule as Flow 1)

```powerfx
With(
    { cat: cmbCategory.Selected, cost: Value(txtEstimatedCost.Text) },
    If(
        IsBlank(cat), "",
        cat.RequiresApproval || Coalesce(cost, 0) >= cat.ApprovalThreshold,
            "This request needs approval from " & cat.ApproverEmail & " before work starts. Target: "
            & cat.TargetDays & " business days.",
        "Target: " & cat.TargetDays & " business days. No approval needed."
    )
)
```

`txtEstimatedCost` is the text input inside the Estimated Cost card.

## scrDetail: Request details

| Control | Property | Formula |
|---|---|---|
| `frmView` (Display form) | DataSource | `ServiceRequests` |
| | Item | `LookUp(ServiceRequests, ID = varRequest.ID)` |
| `lblHeader` | Text | `varRequest.RequestID & ": " & varRequest.Title` |
| `galTimeline` | Items | see below |
| `btnCancelRequest` | Visible | `varRequest.Status.Value in ["Submitted", "Pending Approval"] && varRequest.RequestedBy.Email = CurrentEmail` |
| | OnSelect | `Set(varRequest, Patch(ServiceRequests, varRequest, { Status: { Value: "Cancelled" } })); Notify("Request cancelled.", NotificationType.Information)` |
| `btnBack` | OnSelect | `Back()` |

**galTimeline.Items** (a simple activity history built from the item's dates)

```powerfx
Filter(
    Table(
        { Step: "Submitted", When: varRequest.Created, Note: "By " & varRequest.RequestedBy.DisplayName },
        { Step: If(varRequest.ApprovalOutcome.Value = "Approve", "Approved", "Not approved"), When: varRequest.ApprovedOn,
          Note: varRequest.ApprovalComments },
        { Step: "Assigned to " & varRequest.AssignedTo.DisplayName, When: Blank(), Note: "" },
        { Step: "Resolved", When: varRequest.ResolvedOn, Note: varRequest.ResolutionNotes }
    ),
    !IsBlank(When) || (StartsWith(Step, "Assigned") && !IsBlank(varRequest.AssignedTo.Email))
)
```

## scrQueue: Service desk queue (category owners only)

| Control | Property | Formula |
|---|---|---|
| `drpQueueCategory` (Dropdown) | Items | `MyOwnedCategories` |
| | Value | `"Title"` |
| `tglOverdueOnly` (Toggle) | Default | `false` |
| `galQueue` | Items | see below |
| `lblQueueDue` (in gallery) | Color | `If(IsOverdue(ThisItem.DueDate, ThisItem.Status.Value), ColorValue("#8A1C1C"), ColorValue("#5B6770"))` |
| `galQueue` | OnSelect | `Set(varRequest, ThisItem); Navigate(scrWork, ScreenTransition.Cover)` |
| `lblQueueCount` | Text | `CountRows(galQueue.AllItems) & " open · " & CountIf(galQueue.AllItems, IsOverdue(DueDate, Status.Value)) & " overdue"` |

**galQueue.Items**

```powerfx
With(
    {
        open: Filter(
            ServiceRequests,
            Category.Id = drpQueueCategory.Selected.ID,
            Status.Value = "Assigned" || Status.Value = "In Progress" || Status.Value = "Submitted"
        )
    },
    SortByColumns(
        Filter(open, !tglOverdueOnly.Value || IsOverdue(DueDate, Status.Value)),
        "DueDate", SortOrder.Ascending
    )
)
```

Requests waiting for approval are left out on purpose: the team cannot act on them yet. The first `Filter` delegates to SharePoint; the overdue toggle and sort then run on that result, which is fine for a single category's open queue (well under the 2,000-row data row limit).

## scrWork: Work a request

| Control | Property | Formula |
|---|---|---|
| `lblWorkHeader` | Text | `varRequest.RequestID & ": " & varRequest.Title & " (" & varRequest.Status.Value & ")"` |
| `btnStart` | Visible | `varRequest.Status.Value in ["Submitted", "Assigned"]` |
| | OnSelect | see below |
| `txtResolution` (multi-line text input) | Default | `""` |
| `btnResolve` | DisplayMode | `If(varRequest.Status.Value = "In Progress" && Len(Trim(txtResolution.Text)) >= 10, DisplayMode.Edit, DisplayMode.Disabled)` |
| | OnSelect | see below |

**btnStart.OnSelect** (claims the request)

```powerfx
Set(
    varRequest,
    Patch(ServiceRequests, varRequest, { Status: { Value: "In Progress" }, AssignedTo: CurrentUserRecord })
);
Notify(varRequest.RequestID & " assigned to you.", NotificationType.Success)
```

**btnResolve.OnSelect**

```powerfx
Set(
    varRequest,
    Patch(
        ServiceRequests,
        varRequest,
        { Status: { Value: "Resolved" }, ResolvedOn: Now(), ResolutionNotes: Trim(txtResolution.Text) }
    )
);
Reset(txtResolution);
Notify(varRequest.RequestID & " resolved. The requester has been emailed.", NotificationType.Success);
Back()
```

## Accessibility and usability checklist

- Every input has a visible label and an `AccessibleLabel`.
- Status is shown as text in the pill, never by colour alone. The colours above meet 4.5:1 contrast against white text.
- Tab order follows reading order (set `TabIndex` to 0 on interactive controls, -1 on decorative ones).
- Error messages come from `Notify` and from form card `ErrorMessage` labels, so screen readers announce them.
