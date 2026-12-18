# Flow 1: Route and approve new request

**Type:** Automated cloud flow · **Trigger:** SharePoint, *When an item is created* (`ServiceRequests`)

Runs once for every new request. It stamps the reference number and due date, decides whether approval is needed, runs the approval, and tells the requester what happened.

```mermaid
flowchart TD
    A[Item created] --> B[Get category]
    B --> C[Compose request ID and due date]
    C --> D{Needs approval?}
    D -- No --> E[Update item: Assigned, Not Required]
    D -- Yes --> F[Update item: Pending Approval]
    F --> G[Start and wait for an approval]
    G --> H{Outcome}
    H -- Approve --> I[Update item: Assigned]
    H -- Reject --> J[Update item: Rejected]
    E --> K[Email requester and category owner]
    I --> K
    J --> L[Email requester with comments]
```

## Actions

Rename each action to the name in bold so the expressions below work as written.

| # | Action (connector) | Name | Settings |
|---|---|---|---|
| 1 | Get item (SharePoint) | **Get_category** | List: `RequestCategories` · Id: `triggerOutputs()?['body/Category/Id']` |
| 2 | Compose | **RequestID** | `concat('SR-', formatNumber(triggerOutputs()?['body/ID'], '00000'))` |
| 3 | Compose | **SubmittedDate** | `convertFromUtc(triggerOutputs()?['body/Created'], 'Mountain Standard Time', 'yyyy-MM-dd')` |
| 4 | Compose | **StartDate** | see *Due date* below |
| 5 | Compose | **TargetDays** | `int(body('Get_category')?['TargetDays'])` |
| 6 | Compose | **DueDate** | see *Due date* below |
| 7 | Compose | **NeedsApproval** | `or(equals(body('Get_category')?['RequiresApproval'], true), greaterOrEquals(float(coalesce(triggerOutputs()?['body/EstimatedCost'], 0)), float(body('Get_category')?['ApprovalThreshold'])))` |
| 8 | Condition | **Check_approval** | `outputs('NeedsApproval')` is equal to `true` |

### Due date

Business days are Monday to Friday. A request submitted on a weekend starts counting on Monday. `dayOfWeek` returns 0 for Sunday and 6 for Saturday, so after the weekend shift Monday to Friday are already 1 to 5.

**StartDate**

```
if(equals(dayOfWeek(outputs('SubmittedDate')), 6),
   addDays(outputs('SubmittedDate'), 2, 'yyyy-MM-dd'),
   if(equals(dayOfWeek(outputs('SubmittedDate')), 0),
      addDays(outputs('SubmittedDate'), 1, 'yyyy-MM-dd'),
      outputs('SubmittedDate')))
```

**DueDate**

```
addDays(outputs('StartDate'),
        add(outputs('TargetDays'),
            mul(2, div(add(sub(dayOfWeek(outputs('StartDate')), 1), outputs('TargetDays')), 5))),
        'yyyy-MM-dd')
```

`div` on two integers is integer division, which is what the formula needs. The same formula is implemented in `scripts/rules.py` and tested against a day-by-day count in `tests/test_rules.py`.

### If yes (approval needed)

| # | Action | Name | Settings |
|---|---|---|---|
| 9 | Update item (SharePoint) | **Mark_pending** | Id: `triggerOutputs()?['body/ID']` · Request ID: `outputs('RequestID')` · Due Date: `outputs('DueDate')` · Needs Approval: Yes · Status: `Pending Approval` · Approval Outcome: `Pending` |
| 10 | Start and wait for an approval (Approvals) | **Approval** | Type: *Approve/Reject - First to respond* · Title: `@{outputs('RequestID')}: @{triggerOutputs()?['body/Title']}` · Assigned to: `body('Get_category')?['ApproverEmail']` · Details: requester, category, location, estimated cost and details · Item link: `triggerOutputs()?['body/{Link}']` |
| 11 | Compose | **Comments** | `coalesce(first(body('Approval')?['responses'])?['comments'], '')` |
| 12 | Condition | **Check_outcome** | `body('Approval')?['outcome']` is equal to `Approve` |
| 12a | Update item (yes branch) | **Mark_approved** | Status: `Assigned` · Approval Outcome: `Approve` · Approval Comments: `outputs('Comments')` · Approval Decided On: `body('Approval')?['completionDate']` |
| 12b | Update item (no branch) | **Mark_rejected** | Status: `Rejected` · Approval Outcome: `Reject` · Approval Comments: `outputs('Comments')` · Approval Decided On: `body('Approval')?['completionDate']` |
| 12c | Send an email (V2) (no branch) | **Email_rejected** | To: `triggerOutputs()?['body/RequestedBy/Email']` · Subject: `@{outputs('RequestID')} was not approved` · Body includes the comments |

### If no (no approval)

| # | Action | Name | Settings |
|---|---|---|---|
| 13 | Update item (SharePoint) | **Mark_assigned** | Request ID: `outputs('RequestID')` · Due Date: `outputs('DueDate')` · Needs Approval: No · Status: `Assigned` · Approval Outcome: `Not Required` |

### After the condition

| # | Action | Name | Settings |
|---|---|---|---|
| 14 | Send an email (V2) | **Email_confirmation** | Runs after Mark_approved **or** Mark_assigned (set *Configure run after* on a parallel scope, or place a copy in each branch). To: requester. CC: `body('Get_category')?['OwnerEmail']`. Subject: `@{outputs('RequestID')} received, due @{formatDateTime(outputs('DueDate'), 'MMM d, yyyy')}` |

## Error handling

Wrap actions 9 to 14 in a **Scope** named `Try`. Add a second scope named `Catch` that runs only when `Try` *has failed* or *has timed out*. In it, send the flow owner an email with `result('Try')` and the run link:

```
concat('https://make.powerautomate.com/environments/', workflow()?['tags']?['environmentName'],
       '/flows/', workflow()?['name'], '/runs/', workflow()?['run']?['name'])
```

Approvals time out after 30 days. Set the **Approval** action timeout to `P7D` under *Settings* if you want a reminder sooner, and route the timeout path to `Catch`.

## Notes

- SharePoint's *Update item* action makes you fill every required column. Map **Summary** to `triggerOutputs()?['body/Title']`, **Category Id** to `triggerOutputs()?['body/Category/Id']`, **Priority** to `triggerOutputs()?['body/Priority/Value']`, **Location**, **Details** and **Requested By Claims** to `triggerOutputs()?['body/RequestedBy/Claims']` in each Update item action, or the action fails.
- Lookup columns arrive as `Category/Id` and `Category/Value`. Getting the category by Id avoids a filter query.
- `EstimatedCost` is blank when the requester leaves it empty, so it is wrapped in `coalesce`.
- The **Created** timestamp is UTC. Converting it to Mountain time before taking the date stops a request made at 6 PM in Edmonton from being dated the next day.
