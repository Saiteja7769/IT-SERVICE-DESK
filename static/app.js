const state = {
  incidents: [],
  activeIncidentId: null,
};

const PRIORITY_CLASS = {
  "P1 - Critical": "pill-p1",
  "P2 - High": "pill-p2",
  "P3 - Medium": "pill-p3",
  "P4 - Low": "pill-p4",
};

const SLA_CLASS = {
  "On Track": "pill-ok",
  Met: "pill-ok",
  "At Risk": "pill-risk",
  Breached: "pill-breach",
};

function escapeHtml(str) {
  return String(str ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function formatDate(iso) {
  if (!iso) return "--";
  const d = new Date(iso);
  return d.toLocaleDateString(undefined, { month: "short", day: "numeric" }) +
    " " +
    d.toLocaleTimeString(undefined, { hour: "2-digit", minute: "2-digit" });
}

// Tab switching
document.querySelectorAll(".nav-tab").forEach((btn) => {
  btn.addEventListener("click", () => {
    document.querySelectorAll(".nav-tab").forEach((b) => b.classList.remove("active"));
    document.querySelectorAll(".tab-panel").forEach((p) => p.classList.remove("active"));
    btn.classList.add("active");
    document.getElementById(`tab-${btn.dataset.tab}`).classList.add("active");
  });
});

async function loadDashboard() {
  const [summaryRes, trendsRes] = await Promise.all([
    fetch("/api/analytics/summary"),
    fetch("/api/analytics/trends?days=30"),
  ]);
  const summary = await summaryRes.json();
  const trendsData = await trendsRes.json();

  document.getElementById("kpi-total").textContent = summary.total_incidents;
  document.getElementById("kpi-resolved-sub").textContent = `${summary.resolved_incidents} resolved / closed`;
  document.getElementById("kpi-open").textContent = summary.open_incidents;
  document.getElementById("kpi-critical-sub").textContent = `${summary.critical_open_count} P1 critical open`;
  document.getElementById("kpi-sla").textContent = `${summary.sla_compliance_pct}%`;
  document.getElementById("kpi-breached-sub").textContent = `${summary.breached_count} breached · ${summary.at_risk_count} at risk`;
  document.getElementById("kpi-mttr").textContent = `${summary.mttr_hours} hrs`;

  renderTrendChart(trendsData.trends || []);
  renderCategoryBars(summary.by_category || [], summary.total_incidents || 1);
  renderSlaTable(summary.sla_by_priority || []);
  renderEngineerTable(summary.engineer_workload || []);
}

function renderTrendChart(trends) {
  const el = document.getElementById("trend-chart");
  if (!trends.length) {
    el.innerHTML = "<p class='muted-text'>No trend data available.</p>";
    return;
  }
  const width = 560;
  const height = 210;
  const pad = { top: 18, right: 18, bottom: 28, left: 30 };
  const maxVal = Math.max(1, ...trends.map((t) => Math.max(t.created, t.resolved)));
  const plotW = width - pad.left - pad.right;
  const plotH = height - pad.top - pad.bottom;

  const x = (i) => pad.left + (trends.length === 1 ? plotW / 2 : (i / (trends.length - 1)) * plotW);
  const y = (v) => pad.top + plotH - (v / maxVal) * plotH;

  const createdPts = trends.map((t, i) => `${x(i).toFixed(1)},${y(t.created).toFixed(1)}`).join(" ");
  const resolvedPts = trends.map((t, i) => `${x(i).toFixed(1)},${y(t.resolved).toFixed(1)}`).join(" ");

  const firstDate = trends[0].date.slice(5);
  const lastDate = trends[trends.length - 1].date.slice(5);

  el.innerHTML = `
    <svg viewBox="0 0 ${width} ${height}" width="100%" height="210">
      <line x1="${pad.left}" y1="${pad.top + plotH}" x2="${width - pad.right}" y2="${pad.top + plotH}" stroke="#dfe5ef" />
      <line x1="${pad.left}" y1="${pad.top}" x2="${pad.left}" y2="${pad.top + plotH}" stroke="#dfe5ef" />
      <polyline fill="none" stroke="#00338d" stroke-width="2.5" points="${createdPts}" />
      <polyline fill="none" stroke="#00a3a1" stroke-width="2.5" points="${resolvedPts}" />
      <text x="${pad.left}" y="${height - 6}" font-size="11" fill="#5a687d">${firstDate}</text>
      <text x="${width - pad.right - 34}" y="${height - 6}" font-size="11" fill="#5a687d">${lastDate}</text>
      <text x="6" y="${pad.top + 6}" font-size="11" fill="#5a687d">${maxVal}</text>
      <rect x="${width - 175}" y="4" width="10" height="10" fill="#00338d" rx="2" />
      <text x="${width - 160}" y="13" font-size="11" fill="#182233">Created</text>
      <rect x="${width - 100}" y="4" width="10" height="10" fill="#00a3a1" rx="2" />
      <text x="${width - 85}" y="13" font-size="11" fill="#182233">Resolved</text>
    </svg>
  `;
}

function renderCategoryBars(items, total) {
  const el = document.getElementById("category-bars");
  el.innerHTML = items
    .map((item) => {
      const pct = Math.round((item.count / total) * 100);
      return `
        <div class="bar-row">
          <span>${escapeHtml(item.label)}</span>
          <div class="bar-track"><div class="bar-fill" style="width:${pct}%"></div></div>
          <strong style="text-align:right">${item.count}</strong>
        </div>
      `;
    })
    .join("");
}

function renderSlaTable(rows) {
  const tbody = document.getElementById("sla-priority-body");
  tbody.innerHTML = rows
    .map(
      (r) => `
      <tr>
        <td><span class="pill ${PRIORITY_CLASS[r.priority] || ""}">${escapeHtml(r.priority)}</span></td>
        <td class="num">${r.total}</td>
        <td class="num">${r.met}</td>
        <td class="num">${r.breached}</td>
        <td class="num"><strong>${r.compliance_pct}%</strong></td>
        <td class="num">${r.avg_resolution_hours != null ? r.avg_resolution_hours + "h" : "--"}</td>
      </tr>
    `
    )
    .join("");
}

function renderEngineerTable(rows) {
  const tbody = document.getElementById("engineer-body");
  tbody.innerHTML = rows
    .map(
      (r) => `
      <tr>
        <td><strong>${escapeHtml(r.engineer)}</strong></td>
        <td class="num">${r.total}</td>
        <td class="num">${r.open}</td>
        <td class="num">${r.resolved}</td>
        <td class="num">${r.breached}</td>
        <td class="num">${r.avg_resolution_hours != null ? r.avg_resolution_hours + "h" : "--"}</td>
      </tr>
    `
    )
    .join("");
}

async function loadIncidents() {
  const params = new URLSearchParams();
  const search = document.getElementById("filter-search").value.trim();
  const status = document.getElementById("filter-status").value;
  const priority = document.getElementById("filter-priority").value;
  const category = document.getElementById("filter-category").value;
  const slaStatus = document.getElementById("filter-sla").value;

  if (search) params.set("search", search);
  if (status) params.set("status", status);
  if (priority) params.set("priority", priority);
  if (category) params.set("category", category);
  if (slaStatus) params.set("sla_status", slaStatus);

  const res = await fetch(`/api/incidents?${params.toString()}`);
  const data = await res.json();
  state.incidents = data.incidents || [];
  renderIncidentTable(state.incidents);
  renderPortalRecent(state.incidents.slice(0, 6));
}

function renderIncidentTable(incidents) {
  const tbody = document.getElementById("incidents-table-body");
  if (!incidents.length) {
    tbody.innerHTML = `<tr><td colspan="8" class="muted-text">No matching incidents found.</td></tr>`;
    return;
  }
  tbody.innerHTML = incidents
    .map(
      (inc) => `
      <tr data-id="${inc.id}">
        <td><span class="ticket-badge">${escapeHtml(inc.ticket_number)}</span></td>
        <td>
          <strong>${escapeHtml(inc.title)}</strong>
          <div class="muted-text">${escapeHtml(inc.department)} &middot; ${escapeHtml(inc.reporter_name)}</div>
        </td>
        <td>${escapeHtml(inc.category)}</td>
        <td><span class="pill ${PRIORITY_CLASS[inc.priority] || ""}">${escapeHtml(inc.priority)}</span></td>
        <td><span class="pill pill-status">${escapeHtml(inc.status)}</span></td>
        <td><span class="pill ${SLA_CLASS[inc.sla_status] || ""}">${escapeHtml(inc.sla_status)}</span></td>
        <td>${escapeHtml(inc.assigned_to || "Unassigned")}</td>
        <td class="muted-text">${formatDate(inc.created_at)}</td>
      </tr>
    `
    )
    .join("");

  tbody.querySelectorAll("tr[data-id]").forEach((row) => {
    row.addEventListener("click", () => openDrawer(Number(row.dataset.id)));
  });
}

function renderPortalRecent(incidents) {
  const container = document.getElementById("portal-recent-list");
  container.innerHTML = incidents
    .map(
      (inc) => `
      <div class="recent-item" data-id="${inc.id}">
        <div class="recent-item-top">
          <span class="ticket-badge">${escapeHtml(inc.ticket_number)}</span>
          <span class="pill ${SLA_CLASS[inc.sla_status] || ""}">${escapeHtml(inc.sla_status)}</span>
        </div>
        <strong>${escapeHtml(inc.title)}</strong>
        <div class="muted-text">${escapeHtml(inc.status)} &middot; ${escapeHtml(inc.priority)} &middot; ${formatDate(inc.created_at)}</div>
      </div>
    `
    )
    .join("");

  container.querySelectorAll(".recent-item[data-id]").forEach((el) => {
    el.addEventListener("click", () => openDrawer(Number(el.dataset.id)));
  });
}

async function openDrawer(id) {
  state.activeIncidentId = id;
  const res = await fetch(`/api/incidents/${id}`);
  const inc = await res.json();

  document.getElementById("drawer-ticket").textContent = inc.ticket_number;
  document.getElementById("drawer-title").textContent = inc.title;
  document.getElementById("drawer-desc").textContent = inc.description;

  document.getElementById("drawer-meta").innerHTML = `
    <span class="pill ${PRIORITY_CLASS[inc.priority] || ""}">${escapeHtml(inc.priority)}</span>
    <span class="pill pill-status">${escapeHtml(inc.status)}</span>
    <span class="pill ${SLA_CLASS[inc.sla_status] || ""}">SLA: ${escapeHtml(inc.sla_status)}</span>
    <span class="badge-muted">${escapeHtml(inc.category)}</span>
    <span class="badge-muted">${escapeHtml(inc.department)}</span>
  `;

  document.getElementById("edit-status").value = inc.status;
  document.getElementById("edit-priority").value = inc.priority;
  document.getElementById("edit-assignee").value = inc.assigned_to || "";
  document.getElementById("edit-root-cause").value = inc.root_cause || "";
  document.getElementById("edit-resolution").value = inc.resolution_notes || "";
  document.getElementById("drawer-feedback").textContent = "";

  const commentsEl = document.getElementById("drawer-comments");
  commentsEl.innerHTML = (inc.comments || []).length
    ? inc.comments
        .map(
          (c) => `
          <div class="timeline-item">
            <strong>${escapeHtml(c.author)}</strong> <span class="muted-text">(${escapeHtml(c.role)} · ${formatDate(c.created_at)})</span>
            <div>${escapeHtml(c.body)}</div>
          </div>
        `
        )
        .join("")
    : `<p class="muted-text">No work notes yet.</p>`;

  const auditEl = document.getElementById("drawer-audit");
  auditEl.innerHTML = (inc.audit_log || [])
    .map(
      (a) => `
      <div class="timeline-item">
        <strong>${escapeHtml(a.action)}</strong> by ${escapeHtml(a.actor)} <span class="muted-text">· ${formatDate(a.created_at)}</span>
        <div>${escapeHtml(a.details)}</div>
      </div>
    `
    )
    .join("");

  document.getElementById("drawer-backdrop").classList.remove("hidden");
  document.getElementById("incident-drawer").classList.remove("hidden");
}

function closeDrawer() {
  document.getElementById("drawer-backdrop").classList.add("hidden");
  document.getElementById("incident-drawer").classList.add("hidden");
  state.activeIncidentId = null;
}

document.getElementById("drawer-close").addEventListener("click", closeDrawer);
document.getElementById("drawer-backdrop").addEventListener("click", closeDrawer);

document.getElementById("drawer-update-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  if (!state.activeIncidentId) return;
  const payload = {
    status: document.getElementById("edit-status").value,
    priority: document.getElementById("edit-priority").value,
    assigned_to: document.getElementById("edit-assignee").value,
    root_cause: document.getElementById("edit-root-cause").value,
    resolution_notes: document.getElementById("edit-resolution").value,
    updated_by: document.getElementById("edit-assignee").value.trim() || "IT Support",
  };
  const res = await fetch(`/api/incidents/${state.activeIncidentId}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (res.ok) {
    document.getElementById("drawer-feedback").textContent = "Saved!";
    await Promise.all([loadIncidents(), loadDashboard(), openDrawer(state.activeIncidentId)]);
  }
});

document.getElementById("comment-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  if (!state.activeIncidentId) return;
  const author = document.getElementById("comment-author").value.trim();
  const body = document.getElementById("comment-body").value.trim();
  if (!author || !body) return;

  const res = await fetch(`/api/incidents/${state.activeIncidentId}/comments`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ author, role: "IT Support", body }),
  });
  if (res.ok) {
    document.getElementById("comment-body").value = "";
    await openDrawer(state.activeIncidentId);
  }
});

document.getElementById("incident-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const payload = {
    title: document.getElementById("inc-title").value.trim(),
    category: document.getElementById("inc-category").value,
    priority: document.getElementById("inc-priority").value,
    impact: document.getElementById("inc-impact").value,
    department: document.getElementById("inc-department").value.trim(),
    reporter_name: document.getElementById("inc-reporter-name").value.trim(),
    reporter_email: document.getElementById("inc-reporter-email").value.trim(),
    description: document.getElementById("inc-description").value.trim(),
  };

  const res = await fetch("/api/incidents", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  const feedback = document.getElementById("form-feedback");
  if (res.ok) {
    const created = await res.json();
    feedback.textContent = `Submitted ${created.ticket_number} (SLA: ${created.sla_status})`;
    e.target.reset();
    await Promise.all([loadIncidents(), loadDashboard()]);
  } else {
    feedback.textContent = "Error submitting incident. Check fields.";
  }
});

["filter-search", "filter-status", "filter-priority", "filter-category", "filter-sla"].forEach((id) => {
  document.getElementById(id).addEventListener("input", loadIncidents);
});

document.getElementById("btn-reset-filters").addEventListener("click", () => {
  ["filter-search", "filter-status", "filter-priority", "filter-category", "filter-sla"].forEach((id) => {
    document.getElementById(id).value = "";
  });
  loadIncidents();
});

// Initial load
Promise.all([loadDashboard(), loadIncidents()]);
