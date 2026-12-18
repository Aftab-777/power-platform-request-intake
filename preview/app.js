/* Clickable preview of the canvas app. Mirrors the rules in scripts/rules.py. */
(function () {
  "use strict";
  const DATA = window.REQUEST_DATA;
  const AS_OF = new Date(DATA.summary.as_of + "T12:00:00");
  const ME = "Maya Thompson";
  const DESK_CATEGORIES = ["IT Access and Accounts", "Hardware and Equipment", "Software Purchase"];
  const OPEN = ["Submitted", "Pending Approval", "Assigned", "In Progress"];
  const COLOURS = { "Submitted": "#5b6770", "Pending Approval": "#b26a00", "Assigned": "#1f5fa8",
                    "In Progress": "#1f5fa8", "Resolved": "#2e7d32" };
  const STORE = "sri-preview-v1";
  const cats = Object.fromEntries(DATA.categories.map(c => [c.name, c]));

  const local = JSON.parse(localStorage.getItem(STORE) || '{"added":[],"edits":{}}');
  const save = () => localStorage.setItem(STORE, JSON.stringify(local));
  function requests() {
    return DATA.requests.concat(local.added).map(r => Object.assign({}, r, local.edits[r.RequestID] || {}));
  }

  // ---- rules (same as scripts/rules.py and Flow 1) ----
  const iso = d => d.getFullYear() + "-" + String(d.getMonth() + 1).padStart(2, "0") + "-" + String(d.getDate()).padStart(2, "0");
  const addDays = (d, n) => { const x = new Date(d); x.setDate(x.getDate() + n); return x; };
  function dueDate(submitted, target) {
    let start = new Date(submitted);
    if (start.getDay() === 6) start = addDays(start, 2);
    if (start.getDay() === 0) start = addDays(start, 1);
    const wd = start.getDay(); // Monday..Friday = 1..5
    return addDays(start, target + 2 * Math.floor((wd - 1 + target) / 5));
  }
  const needsApproval = (cat, cost) => cat.requiresApproval || (Number(cost) || 0) >= cat.threshold;
  const isOverdue = r => OPEN.includes(r.Status) && r.DueDate < iso(AS_OF);

  // ---- helpers ----
  const esc = s => String(s == null ? "" : s).replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const fmtDate = s => s ? new Date(s.length === 10 ? s + "T12:00:00" : s).toLocaleDateString("en-CA", { month: "short", day: "numeric", year: "numeric" }) : "";
  const fmtDateTime = s => s ? new Date(s).toLocaleString("en-CA", { month: "short", day: "numeric", hour: "numeric", minute: "2-digit" }) : "";
  const money = v => Number(v) ? Number(v).toLocaleString("en-CA", { style: "currency", currency: "CAD" }) : "None";
  const pill = s => `<span class="pill" style="background:${COLOURS[s] || "#8a1c1c"}">${esc(s)}</span>`;

  const $screen = document.getElementById("screen");
  const $title = document.getElementById("screenTitle");
  const $back = document.getElementById("backBtn");
  const $explain = document.getElementById("explain");
  const $persona = document.getElementById("persona");
  document.getElementById("asOf").textContent = fmtDate(DATA.summary.as_of);
  const history = [];

  function show(name, arg, push = true) {
    if (push && current) history.push(current);
    current = { name, arg };
    $back.hidden = history.length === 0;
    SCREENS[name](arg);
    $screen.focus();
  }
  let current = null;
  $back.addEventListener("click", () => { const prev = history.pop(); if (prev) show(prev.name, prev.arg, false); });
  $persona.addEventListener("change", start);

  function requestCard(r) {
    return `<button class="card" data-id="${esc(r.RequestID)}">
      <div class="row" style="justify-content:space-between;margin:0"><span class="title">${esc(r.RequestID)} · ${esc(r.Title)}</span>${pill(r.Status)}</div>
      <div class="meta">${esc(r.Category)} · ${esc(r.Priority)} · Due ${fmtDate(r.DueDate)}</div>
      ${isOverdue(r) ? '<div class="overdue">⚠ Overdue</div>' : ""}</button>`;
  }
  function bindCards(screen) {
    $screen.querySelectorAll(".card[data-id]").forEach(b => b.addEventListener("click", () => show(screen, b.dataset.id)));
  }

  const SCREENS = {
    home() {
      $title.textContent = "My requests";
      const filter = SCREENS.home.filter || "All";
      const mine = requests().filter(r => r.RequestedBy === ME)
        .filter(r => filter === "All" || (filter === "Open" ? OPEN.includes(r.Status) : r.Status === filter))
        .sort((a, b) => b.Created.localeCompare(a.Created));
      const opts = ["All", "Open", "Pending Approval", "Assigned", "In Progress", "Resolved", "Rejected", "Cancelled"];
      $screen.innerHTML = `<div class="row">
          <select id="statusFilter" aria-label="Filter by status">${opts.map(o => `<option${o === filter ? " selected" : ""}>${o}</option>`).join("")}</select>
          <button class="btn" id="newBtn">New request</button></div>
        ${mine.map(requestCard).join("") || '<p class="meta">No requests match this filter.</p>'}`;
      document.getElementById("statusFilter").addEventListener("change", e => { SCREENS.home.filter = e.target.value; show("home", null, false); });
      document.getElementById("newBtn").addEventListener("click", () => show("newRequest"));
      bindCards("detail");
      $explain.innerHTML = `<p><b>scrHome</b> lists requests where <code>RequestedBy.Email = User().Email</code>, newest first. Both filters delegate to SharePoint.</p>
        <p>The status pill uses the <code>StatusColour</code> function, and the overdue flag uses <code>IsOverdue</code>. Status is always written as text, not shown by colour alone.</p>`;
    },

    newRequest() {
      $title.textContent = "New request";
      $screen.innerHTML = `<form id="f" novalidate>
        <label class="field">Summary <span class="req">*</span><input name="Title" required maxlength="120"></label>
        <label class="field">Category <span class="req">*</span><select name="Category" required><option value="">Choose a category</option>
          ${DATA.categories.map(c => `<option>${esc(c.name)}</option>`).join("")}</select></label>
        <label class="field">Priority<select name="Priority"><option>Low</option><option selected>Normal</option><option>High</option><option>Urgent</option></select></label>
        <label class="field">Location <span class="req">*</span><input name="Location" required></label>
        <label class="field">Details <span class="req">*</span><textarea name="Details" rows="3" required></textarea></label>
        <label class="field">Estimated cost (CAD)<input name="EstimatedCost" type="number" min="0" step="5" inputmode="decimal"></label>
        <div id="hint" class="hint" aria-live="polite">Choose a category to see the target time.</div>
        <div class="row"><button class="btn" id="submit" type="submit" disabled>Submit</button><button class="btn secondary" type="button" id="cancel">Cancel</button></div></form>`;
      const f = document.getElementById("f");
      const update = () => {
        const cat = cats[f.Category.value];
        const hint = document.getElementById("hint");
        if (!cat) { hint.className = "hint"; hint.textContent = "Choose a category to see the target time."; }
        else if (needsApproval(cat, f.EstimatedCost.value)) {
          hint.className = "hint warn";
          hint.textContent = `This request needs manager approval before work starts. Target: ${cat.targetDays} business days, due ${fmtDate(iso(dueDate(AS_OF, cat.targetDays)))}.`;
        } else {
          hint.className = "hint";
          hint.textContent = `No approval needed. Target: ${cat.targetDays} business days, due ${fmtDate(iso(dueDate(AS_OF, cat.targetDays)))}.`;
        }
        document.getElementById("submit").disabled = !f.checkValidity();
      };
      f.addEventListener("input", update);
      document.getElementById("cancel").addEventListener("click", () => $back.click());
      f.addEventListener("submit", e => {
        e.preventDefault();
        if (!f.checkValidity()) return;
        const cat = cats[f.Category.value];
        const all = requests();
        const id = Math.max(...all.map(r => Number(r.ID))) + 1;
        const approval = needsApproval(cat, f.EstimatedCost.value);
        const r = {
          ID: id, RequestID: "SR-" + String(id).padStart(5, "0"), Title: f.Title.value.trim(), Category: cat.name,
          Priority: f.Priority.value, Location: f.Location.value.trim(), Details: f.Details.value.trim(),
          EstimatedCost: (Number(f.EstimatedCost.value) || 0).toFixed(2), RequestedBy: ME, Department: "Finance",
          AssignedTo: "", Created: iso(AS_OF) + "T10:00", DueDate: iso(dueDate(AS_OF, cat.targetDays)),
          NeedsApproval: approval ? "Yes" : "No", ApprovalOutcome: approval ? "Pending" : "Not Required",
          ApprovedOn: "", ResolvedOn: "", Status: approval ? "Pending Approval" : "Assigned", Added: true,
        };
        local.added.push(r); save();
        history.length = 0; current = null;
        show("detail", r.RequestID);
      });
      $explain.innerHTML = `<p><b>scrNew</b> is an Edit form on <code>ServiceRequests</code>. Requested By is filled from <code>User()</code> in a hidden card; Status defaults to Submitted in SharePoint.</p>
        <p>The hint uses the same approval rule as Flow 1, so requesters know before submitting whether a manager must approve. Submitting here simulates Flow 1: it assigns the reference number, due date and status.</p>`;
    },

    detail(id) {
      const r = requests().find(x => x.RequestID === id);
      $title.textContent = r.RequestID;
      const steps = [["Submitted", r.Created, "By " + r.RequestedBy]];
      if (r.ApprovalOutcome === "Pending") steps.push(["Waiting for approval", "", ""]);
      if (r.ApprovedOn) steps.push([r.ApprovalOutcome === "Approve" ? "Approved" : "Not approved", r.ApprovedOn, ""]);
      if (r.AssignedTo) steps.push(["Assigned to " + r.AssignedTo, "", ""]);
      if (r.ResolvedOn) steps.push(["Resolved", r.ResolvedOn, r.ResolutionNotes || ""]);
      if (r.Status === "Cancelled") steps.push(["Cancelled by requester", "", ""]);
      const canCancel = ["Submitted", "Pending Approval"].includes(r.Status) && r.RequestedBy === ME && $persona.value === "requester";
      $screen.innerHTML = `<h2 style="margin:0 0 8px;font-size:18px">${esc(r.Title)}</h2><p>${pill(r.Status)} ${isOverdue(r) ? '<span class="overdue">⚠ Overdue</span>' : ""}</p>
        <dl><dt>Category</dt><dd>${esc(r.Category)}</dd><dt>Priority</dt><dd>${esc(r.Priority)}</dd><dt>Location</dt><dd>${esc(r.Location)}</dd>
        <dt>Requested by</dt><dd>${esc(r.RequestedBy)}</dd><dt>Estimated cost</dt><dd>${money(r.EstimatedCost)}</dd>
        <dt>Due</dt><dd>${fmtDate(r.DueDate)}</dd><dt>Approval</dt><dd>${esc(r.ApprovalOutcome)}</dd></dl>
        <h3 style="font-size:15px">Activity</h3><ul class="timeline">${steps.map(s => `<li><b>${esc(s[0])}</b><div class="meta">${fmtDateTime(s[1])} ${esc(s[2])}</div></li>`).join("")}</ul>
        ${canCancel ? '<button class="btn secondary" id="cancelReq">Cancel this request</button>' : ""}`;
      if (canCancel) document.getElementById("cancelReq").addEventListener("click", () => {
        local.edits[r.RequestID] = Object.assign(local.edits[r.RequestID] || {}, { Status: "Cancelled" }); save();
        show("detail", r.RequestID, false);
      });
      $explain.innerHTML = `<p><b>scrDetail</b> shows one item with a timeline built from its dates. Requesters can cancel only while a request is Submitted or Pending Approval, with a single <code>Patch</code>.</p>`;
    },

    queue() {
      $title.textContent = "Service desk queue";
      const cat = SCREENS.queue.cat || DESK_CATEGORIES[1];
      const overdueOnly = !!SCREENS.queue.overdueOnly;
      const items = requests().filter(r => r.Category === cat && ["Submitted", "Assigned", "In Progress"].includes(r.Status))
        .filter(r => !overdueOnly || isOverdue(r)).sort((a, b) => a.DueDate.localeCompare(b.DueDate));
      $screen.innerHTML = `<div class="row"><select id="qcat" aria-label="Category">${DESK_CATEGORIES.map(c => `<option${c === cat ? " selected" : ""}>${esc(c)}</option>`).join("")}</select></div>
        <div class="row"><label><input type="checkbox" id="qod" style="width:auto"${overdueOnly ? " checked" : ""}> Overdue only</label></div>
        <p class="meta">${items.length} open · ${items.filter(isOverdue).length} overdue</p>
        ${items.map(requestCard).join("") || '<p class="meta">Nothing in the queue.</p>'}`;
      document.getElementById("qcat").addEventListener("change", e => { SCREENS.queue.cat = e.target.value; show("queue", null, false); });
      document.getElementById("qod").addEventListener("change", e => { SCREENS.queue.overdueOnly = e.target.checked; show("queue", null, false); });
      bindCards("work");
      $explain.innerHTML = `<p><b>scrQueue</b> is visible only to category owners (<code>IsServiceDesk</code>). It lists open, actionable requests for one category, oldest due date first. Requests still waiting for approval are left out because the team cannot act on them yet.</p>`;
    },

    work(id) {
      SCREENS.detail(id);
      const r = requests().find(x => x.RequestID === id);
      $title.textContent = "Work " + r.RequestID;
      const extra = document.createElement("div");
      if (["Submitted", "Assigned"].includes(r.Status)) {
        extra.innerHTML = '<button class="btn" id="startBtn">Start work (assign to me)</button>';
      } else if (r.Status === "In Progress") {
        extra.innerHTML = `<label class="field">Resolution notes (at least 10 characters)<textarea id="notes" rows="3"></textarea></label><button class="btn" id="resolveBtn" disabled>Resolve</button>`;
      }
      $screen.appendChild(extra);
      const edit = changes => { local.edits[r.RequestID] = Object.assign(local.edits[r.RequestID] || {}, changes); save(); show("work", id, false); };
      const startBtn = document.getElementById("startBtn");
      if (startBtn) startBtn.addEventListener("click", () => edit({ Status: "In Progress", AssignedTo: "You (service desk)" }));
      const notes = document.getElementById("notes");
      if (notes) {
        const btn = document.getElementById("resolveBtn");
        notes.addEventListener("input", () => { btn.disabled = notes.value.trim().length < 10; });
        btn.addEventListener("click", () => edit({ Status: "Resolved", ResolvedOn: iso(AS_OF) + "T15:00", ResolutionNotes: notes.value.trim() }));
      }
      $explain.innerHTML = `<p><b>scrWork</b> lets the owner claim a request (<code>Patch</code> Status to In Progress and Assigned To to the current user) and resolve it with notes. Flow 2 then emails the requester.</p>`;
    },

    report() {
      $title.textContent = "Manager report";
      const s = DATA.summary, o = s.overall, a = s.approvals;
      const maxMonth = Math.max(...Object.values(s.by_month));
      $screen.innerHTML = `<div class="kpis">
          <div class="kpi"><b>${o.requests}</b>requests</div><div class="kpi"><b>${o.open}</b>open, ${o.overdue} overdue</div>
          <div class="kpi"><b>${o.on_time_pct}%</b>resolved on time</div><div class="kpi"><b>${o.median_days}</b>median business days</div>
          <div class="kpi"><b>${a.approved} / ${a.rejected}</b>approved / rejected</div><div class="kpi"><b>${a.median_days}</b>median days to approval</div></div>
        <table><caption class="small" style="text-align:left">By category</caption><thead><tr><th>Category</th><th class="num">Target</th><th class="num">Req.</th><th class="num">On time</th><th class="num">Median</th><th class="num">Open</th></tr></thead><tbody>
        ${Object.entries(s.by_category).map(([n, c]) => `<tr><td>${esc(n)}</td><td class="num">${c.target_days}</td><td class="num">${c.requests}</td><td class="num">${c.on_time_pct == null ? "n/a" : c.on_time_pct + "%"}</td><td class="num">${c.median_days ?? "n/a"}</td><td class="num">${c.open}</td></tr>`).join("")}
        </tbody></table>
        <table><caption class="small" style="text-align:left">Requests by month submitted</caption><tbody>
        ${Object.entries(s.by_month).map(([m, v]) => `<tr><td style="width:70px">${m}</td><td><div class="bar" style="width:${(100 * v / maxMonth).toFixed(0)}%"></div></td><td class="num" style="width:40px">${v}</td></tr>`).join("")}
        </tbody></table>`;
      $explain.innerHTML = `<p>These figures come from <code>scripts/report.py</code>, which validates a ServiceRequests export and writes <code>reports/kpi_summary.md</code>. They use the original sample only, not requests added in this preview.</p>
        <p><b>Reading it:</b> In this sample, IT Access requests need approval every time, and approval days count against a 2-day target, so few finish on time. That points to a process change (pre-approved access bundles or a longer target), not to slow work.</p>`;
    },
  };

  function start() {
    history.length = 0; current = null;
    show({ requester: "home", desk: "queue", manager: "report" }[$persona.value]);
  }
  start();
})();
