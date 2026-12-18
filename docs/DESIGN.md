# Solution design

## Problem

A mid-sized organization takes IT, facilities and safety requests by email and hallway conversation. Requests get lost, nobody knows when something is due, purchases are approved in reply-all threads, and managers cannot see backlog or turnaround without asking each team.

## Goals

1. One place to submit a request, from a phone or a desk, in under two minutes.
2. A reference number and a due date on every request, set by rule rather than by hand.
3. Approvals routed automatically when a category or cost requires one, with the decision recorded on the request.
4. Requesters always know the status without chasing anyone.
5. Owners see their open queue, oldest due first, and are reminded daily about overdue work.
6. Managers get turnaround, on-time and backlog measures from the same data.

**Out of scope:** asset inventory, change management, SLA pauses, and statutory holidays in the due-date rule.

## Users and what they do

| Role | Who | In the app | Notified by |
|---|---|---|---|
| Requester | Any staff member | Submit, track, cancel own requests | Flow 1 (received, approved, rejected), Flow 2 (in progress, resolved) |
| Category owner | Service desk, facilities, safety teams | Queue screen: claim, work, resolve | Flow 1 (CC on new requests), Flow 3 (daily overdue digest) |
| Approver | Manager named on the category | Approvals in Outlook, Teams or the Power Automate app | Flow 1 approval request |
| Manager | Operations lead | KPI summary from `scripts/report.py` or a Power BI report on the list | |

## Architecture

```mermaid
flowchart LR
    U[Requester<br/>Canvas app] -->|SubmitForm| SR[(SharePoint<br/>ServiceRequests)]
    O[Category owner<br/>Queue screen] -->|Patch| SR
    RC[(SharePoint<br/>RequestCategories)] --> F1
    SR -->|item created| F1[Flow 1<br/>Route and approve]
    F1 -->|approval| A[Approver<br/>Outlook / Teams]
    F1 -->|update item, email| SR
    SR -->|item modified| F2[Flow 2<br/>Status emails]
    SR -->|daily query| F3[Flow 3<br/>Overdue digest]
    SR -->|export| R[report.py / Power BI]
```

## Data model

`sharepoint/list-schema.json` is the single definition of both lists. The setup script and the tests both read it.

**RequestCategories** holds the rules, so changing a target time, owner or approval threshold needs no change to the app or flows.

| Column | Type | Purpose |
|---|---|---|
| Category (Title) | Text | Name shown to requesters |
| OwnerEmail | Text | Team mailbox that owns the queue |
| TargetDays | Number | Business days from submission to due date |
| RequiresApproval | Yes/No | Every request in this category needs approval |
| ApprovalThreshold | Currency | Otherwise, approval is needed at or above this cost |
| ApproverEmail | Text | Who approves |
| IsActive | Yes/No | Hide a category without deleting history |

**ServiceRequests** has one item per request: summary, category (lookup), priority, status, location, details, estimated cost, requested by, assigned to, due date, approval fields and resolution fields. `Status`, `RequestedBy`, `DueDate` and `Category` are indexed so filters keep working past 5,000 items.

### Status lifecycle

```mermaid
stateDiagram-v2
    [*] --> Submitted
    Submitted --> PendingApproval: Flow 1, approval needed
    Submitted --> Assigned: Flow 1, no approval
    PendingApproval --> Assigned: approved
    PendingApproval --> Rejected: rejected
    Submitted --> Cancelled: requester
    PendingApproval --> Cancelled: requester
    Assigned --> InProgress: owner claims
    InProgress --> Resolved: owner resolves
    Rejected --> [*]
    Cancelled --> [*]
    Resolved --> [*]
```

## Key decisions

| Decision | Why |
|---|---|
| SharePoint lists, not Dataverse | Included with Microsoft 365 licences, so no premium licence per user. Dataverse would add row-level security and relationships but needs Power Apps premium. |
| Rules in a category list | Owners and targets change more often than the app. Admins edit a list row instead of republishing. |
| Due date and request ID set in the flow, not the app | One authoritative calculation, even for items created outside the app. |
| Approval in Power Automate Approvals | Approvers act from Outlook or Teams without opening the app, and every decision is logged with time and comments. |
| Business days, no holidays | Keeps the rule transparent and testable. A holiday list is a documented next step. |
| Named formulas and user-defined functions in the app | Status colours and the overdue rule are defined once and reused on every screen. |

## Security and permissions

- Create a SharePoint group per team. Category owners get **Edit** on `ServiceRequests`; everyone else gets **Contribute** through the app.
- Turn on the list's **Item-level permissions** (*Read items that were created by the user* and *Create items and edit items that were created by the user*) for requesters if requests can contain personal information. Owners then need a group with *Manage Lists* or the flows need to run under a service account.
- `RequestCategories` is read-only for everyone except admins.
- Run the flows under a service account, not a personal one, so they keep working when people leave. Share each flow with a second owner.
- Hiding the Queue screen with `IsServiceDesk` is a convenience, not a security boundary. SharePoint permissions are what protect data.

## Next steps

- Power BI report connected to the list (the KPI logic in `scripts/report.py` maps directly to DAX measures).
- Holiday table for Alberta statutory holidays in the due-date rule.
- Satisfaction survey sent by Flow 2 on resolution.
- Move to Dataverse and a solution-aware ALM pipeline if volume or security needs grow.
