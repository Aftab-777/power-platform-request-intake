# Flow 2: Notify requester when status changes

**Type:** Automated cloud flow · **Trigger:** SharePoint, *When an item or a file is modified* (`ServiceRequests`)

Emails the requester only when the **Status** column actually changed, not on every edit.

## Trigger condition

Flow 1 already emails the requester when a request is received, approved or rejected, and the requester cancels their own requests in the app. So under the trigger's *Settings*, add this condition to run only for the statuses the service team sets:

```
@or(equals(triggerOutputs()?['body/Status/Value'], 'In Progress'), equals(triggerOutputs()?['body/Status/Value'], 'Resolved'))
```

## Actions

| # | Action | Name | Settings |
|---|---|---|---|
| 1 | Get changes for an item or a file (properties only) (SharePoint) | **Get_changes** | List: `ServiceRequests` · Id: `triggerOutputs()?['body/ID']` · Since: `triggerOutputs()?['body/{TriggerWindowStartToken}']` |
| 2 | Condition | **Status_changed** | `body('Get_changes')?['ColumnHasChanged']?['Status']` is equal to `true` |
| 3 | Send an email (V2) (yes branch) | **Email_status** | To: `triggerOutputs()?['body/RequestedBy/Email']` · Subject: `@{triggerOutputs()?['body/RequestID']} is now @{triggerOutputs()?['body/Status/Value']}` · Body: summary, assigned person `triggerOutputs()?['body/AssignedTo/DisplayName']`, resolution notes `triggerOutputs()?['body/ResolutionNotes']` when resolved, and a link to the app |

## Notes

- *Get changes* needs versioning on the list. `Provision-Lists.ps1` turns it on.
- The trigger condition stops the flow from running at all for other edits, which also saves flow runs.
- Editing another column on a request that is already *In Progress* passes the trigger condition, but *Get changes* shows Status did not change, so no email is sent.
