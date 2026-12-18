# Flow 3: Daily overdue digest

**Type:** Scheduled cloud flow · **Trigger:** Recurrence, every weekday at 8:00 AM, time zone *(UTC-07:00) Mountain Time (US & Canada)*

Sends each category owner one email listing their open requests that are past due.

## Actions

| # | Action | Name | Settings |
|---|---|---|---|
| 1 | Get items (SharePoint) | **Get_overdue** | List: `ServiceRequests` · Filter Query: see below · Top Count: `5000` · Pagination on (Settings) |
| 2 | Get items (SharePoint) | **Get_categories** | List: `RequestCategories` · Filter Query: `IsActive eq 1` |
| 3 | Select | **Owners** | From: `body('Get_categories')?['value']` · Map (text mode): `item()?['OwnerEmail']` |
| 4 | Apply to each | **Each_owner** | Over: `union(body('Owners'), body('Owners'))` (removes duplicates) |
| 4.1 | Filter array | **Owner_categories** | From: `body('Get_categories')?['value']` · `item()?['OwnerEmail']` is equal to `items('Each_owner')` |
| 4.2 | Select | **Owner_category_ids** | From: `body('Owner_categories')` · Map (text mode): `item()?['ID']` |
| 4.3 | Filter array | **Owner_overdue** | From: `body('Get_overdue')?['value']` · Advanced: `@contains(body('Owner_category_ids'), item()?['Category']?['Id'])` |
| 4.4 | Condition | **Has_overdue** | `length(body('Owner_overdue'))` is greater than `0` |
| 4.5 | Create HTML table (yes branch) | **Table** | From: `body('Owner_overdue')` · Columns: Request `item()?['RequestID']`, Summary `item()?['Title']`, Status `item()?['Status']?['Value']`, Due `item()?['DueDate']`, Assigned `item()?['AssignedTo']?['DisplayName']` |
| 4.6 | Send an email (V2) | **Email_digest** | To: `items('Each_owner')` · Subject: `@{length(body('Owner_overdue'))} overdue service requests` · Body: `body('Table')` |

**Filter Query for Get_overdue**

```
(Status eq 'Submitted' or Status eq 'Pending Approval' or Status eq 'Assigned' or Status eq 'In Progress') and DueDate lt '@{convertFromUtc(utcNow(), 'Mountain Standard Time', 'yyyy-MM-dd')}'
```

## Notes

- `Status` and `DueDate` are indexed by the setup script, so this query keeps working past the 5,000-item list view threshold.
- Overdue means the due date is before today in Edmonton. A request due today is not overdue until tomorrow.
