# Test plan

Run these cases in the test tenant after building the solution. Record the result and a screenshot or flow run link for each. Cases marked **auto** are also covered by `tests/test_rules.py`.

| # | Area | Steps | Expected result |
|---|---|---|---|
| 1 | Submit | Requester submits a Facilities Maintenance request with no cost on a Tuesday | Item created as Submitted. Within a minute Flow 1 sets Request ID `SR-000nn`, Due Date = Friday, Status = Assigned, Approval Outcome = Not Required. Requester gets a confirmation email; facilities mailbox is CC'd. |
| 2 | Due date (auto) | Submit a 1-day category request on a Friday | Due Date is the following Monday. |
| 3 | Due date (auto) | Submit on a Saturday | Counting starts Monday. |
| 4 | Approval rule (auto) | Hardware request with cost $999.99, then $1,000.00 | First needs no approval; second shows the approval hint in the app and goes to Pending Approval. |
| 5 | Approval, approve | Approver approves from Outlook with a comment | Status = Assigned, Approval Outcome = Approve, comment and decision time saved. Requester emailed. |
| 6 | Approval, reject | Approver rejects with a comment | Status = Rejected. Requester gets one email that includes the comment. Flow 2 does not send a second email. |
| 7 | Cancel | Requester cancels a Pending Approval request | Status = Cancelled. Cancel button no longer shown. |
| 8 | Cancel blocked | Requester opens an In Progress request | No Cancel button. |
| 9 | Queue visibility | Staff member who owns no category opens the app | No Queue button. |
| 10 | Claim | Owner selects Start work | Status = In Progress, Assigned To = owner. Requester gets an "in progress" email. |
| 11 | Resolve | Owner enters 9 characters of notes, then 10 | Resolve disabled, then enabled. After resolving, Resolved On is set and the requester gets an email with the notes. |
| 12 | Edit without status change | Owner edits Location on an In Progress request | No email is sent (Get changes reports Status unchanged). |
| 13 | Overdue digest | Set a request's Due Date to yesterday, run Flow 3 manually | The owner mailbox gets one email listing that request. Owners with no overdue items get nothing. |
| 14 | Required fields | Try to submit with no Category or Details | Submit button disabled; card error messages shown. |
| 15 | Flow failure | Temporarily remove the approver email from a category, submit a request | Catch scope emails the flow owner with a link to the failed run. |
| 16 | Accessibility | Navigate every screen with keyboard only and with Narrator | Every control reachable and announced; status readable as text. |
| 17 | Report (auto) | Run `python scripts/report.py` on an export | Validation passes; counts by status and category reconcile to total rows. |
