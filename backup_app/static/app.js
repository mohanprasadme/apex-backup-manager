/* Apex Backup Manager – front-end (vanilla JS) */
(() => {
  "use strict";

  // ------------------------------------------------------------------ icons
  const P = {
    plus: '<path d="M12 5v14M5 12h14"/>',
    download: '<path d="M12 3v12M7 10l5 5 5-5"/><path d="M5 21h14"/>',
    copy: '<rect x="9" y="9" width="12" height="12" rx="2"/><path d="M5 15V5a2 2 0 0 1 2-2h10"/>',
    userPlus: '<circle cx="10" cy="8" r="4"/><path d="M2 21a8 8 0 0 1 13-6.2M19 14v6M16 17h6"/>',
    share: '<circle cx="18" cy="5" r="3"/><circle cx="6" cy="12" r="3"/><circle cx="18" cy="19" r="3"/><path d="m8.6 13.5 6.8 4M15.4 6.5l-6.8 4"/>',
    grid: '<rect x="3" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="3" width="7" height="7" rx="1.5"/><rect x="3" y="14" width="7" height="7" rx="1.5"/><rect x="14" y="14" width="7" height="7" rx="1.5"/>',
    layers: '<path d="m12 2 10 5-10 5L2 7z"/><path d="m2 17 10 5 10-5"/><path d="m2 12 10 5 10-5"/>',
    clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
    refresh: '<path d="M21 12a9 9 0 1 1-2.6-6.4L21 8"/><path d="M21 3v5h-5"/>',
    x: '<path d="M18 6 6 18M6 6l12 12"/>',
    arrowUp: '<path d="M12 19V5M5 12l7-7 7 7"/>',
    arrowRight: '<path d="M5 12h14M13 5l7 7-7 7"/>',
    arrowLeft: '<path d="M19 12H5M11 19l-7-7 7-7"/>',
    folder: '<path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/>',
    folderPlus: '<path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/><path d="M12 11v5M9.5 13.5h5"/>',
    db: '<ellipse cx="12" cy="5" rx="8" ry="3"/><path d="M4 5v14c0 1.7 3.6 3 8 3s8-1.3 8-3V5"/><path d="M4 12c0 1.7 3.6 3 8 3s8-1.3 8-3"/>',
    hdd: '<rect x="2" y="13" width="20" height="8" rx="2"/><path d="M6 17h.01M10 17h.01"/><path d="M5.5 13 8 4h8l2.5 9"/>',
    play: '<path d="m7 4 13 8-13 8z"/>',
    stop: '<rect x="6" y="6" width="12" height="12" rx="2"/>',
    edit: '<path d="M12 20h9"/><path d="M16.5 3.5a2.1 2.1 0 1 1 3 3L7 19l-4 1 1-4z"/>',
    trash: '<path d="M3 6h18M8 6V4h8v2M6 6l1 14h10l1-14"/>',
    check: '<path d="m5 12 5 5L20 7"/>',
    checkCircle: '<circle cx="12" cy="12" r="9"/><path d="m8 12 3 3 5-6"/>',
    xCircle: '<circle cx="12" cy="12" r="9"/><path d="m9 9 6 6M15 9l-6 6"/>',
    alert: '<path d="M12 9v4M12 17h.01"/><path d="M10.3 3.9 1.8 18a2 2 0 0 0 1.7 3h17a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0z"/>',
    calendar: '<rect x="3" y="4" width="18" height="18" rx="2"/><path d="M16 2v4M8 2v4M3 10h18"/>',
    search: '<circle cx="11" cy="11" r="7"/><path d="m21 21-4.3-4.3"/>',
    plug: '<path d="M9 2v6M15 2v6M6 8h12v4a6 6 0 0 1-12 0zM12 18v4"/>',
    server: '<rect x="2" y="3" width="20" height="8" rx="2"/><rect x="2" y="13" width="20" height="8" rx="2"/><path d="M6 7h.01M6 17h.01"/>',
    network: '<rect x="9" y="2" width="6" height="6" rx="1"/><rect x="2" y="16" width="6" height="6" rx="1"/><rect x="16" y="16" width="6" height="6" rx="1"/><path d="M12 8v4M5 16v-2h14v2"/>',
    lock: '<rect x="4" y="11" width="16" height="10" rx="2"/><path d="M8 11V7a4 4 0 0 1 8 0v4"/>',
    archive: '<rect x="2" y="3" width="20" height="5" rx="1"/><path d="M4 8v12h16V8M10 12h4"/>',
    zap: '<path d="M13 2 3 14h9l-1 8 10-12h-9z"/>',
    repeat: '<path d="m17 2 4 4-4 4"/><path d="M3 11V9a3 3 0 0 1 3-3h15M7 22l-4-4 4-4"/><path d="M21 13v2a3 3 0 0 1-3 3H3"/>',
    hand: '<path d="M18 11V6a2 2 0 0 0-4 0M14 10V4a2 2 0 0 0-4 0v2M10 10.5V6a2 2 0 0 0-4 0v8"/><path d="M18 8a2 2 0 1 1 4 0v6a8 8 0 0 1-8 8h-2c-2.8 0-4.5-.9-6-2.4l-3.6-3.6a2 2 0 0 1 2.8-2.8L7 15"/>',
    table: '<rect x="3" y="3" width="18" height="18" rx="2"/><path d="M3 9h18M3 15h18M9 3v18"/>',
    activity: '<path d="M22 12h-4l-3 9L9 3l-3 9H2"/>',
    file: '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><path d="M14 2v6h6"/>',
    home: '<path d="m3 11 9-8 9 8"/><path d="M5 10v10h5v-6h4v6h5V10"/>',
    plusCircle: '<circle cx="12" cy="12" r="9"/><path d="M12 8v8M8 12h8"/>',
    bell: '<path d="M6 8a6 6 0 0 1 12 0c0 7 3 9 3 9H3s3-2 3-9"/><path d="M10.3 21a1.9 1.9 0 0 0 3.4 0"/>',
    chevronDown: '<path d="m6 9 6 6 6-6"/>',
    dbPlus: '<ellipse cx="11" cy="5" rx="7" ry="3"/><path d="M4 5v12c0 1.7 3.1 3 7 3"/><path d="M18 5v6M4 11c0 1.7 3.1 3 7 3"/><circle cx="18" cy="18" r="4"/><path d="M18 16v4M16 18h4"/>',
    users: '<circle cx="9" cy="8" r="4"/><path d="M2 21a7 7 0 0 1 14 0"/><path d="M16 4a4 4 0 0 1 0 8M22 21a7 7 0 0 0-5-6.7"/>',
    mail: '<rect x="3" y="5" width="18" height="14" rx="2"/><path d="m3 7 9 6 9-6"/>',
    logout: '<path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4"/><path d="m16 17 5-5-5-5M21 12H9"/>',
  };
  const icon = (n, cls = "") => `<svg class="ico ${cls}" viewBox="0 0 24 24">${P[n] || ""}</svg>`;
  const hydrateIcons = (root = document) => root.querySelectorAll("[data-icon]:empty").forEach(el => (el.innerHTML = icon(el.dataset.icon)));

  // database brand logos (static/logos/*.png)
  const LOGO = { postgres: "PostgreSQL", mysql: "MySQL", mssql: "Microsoft SQL Server" };
  const logo = (k, cls = "") => LOGO[k] ? `<img class="logo ${cls}" src="/static/logos/${k}.png" alt="${LOGO[k]}" draggable="false">` : "";

  // ---------------------------------------------------------------- helpers
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const esc = v => String(v ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const ENGINES = {
    mssql: { label: "SQL Server", port: 1433, desc: "Microsoft SQL Server" },
    mysql: { label: "MySQL", port: 3306, desc: "MySQL / MariaDB" },
    postgres: { label: "PostgreSQL", port: 5432, desc: "PostgreSQL server" },
  };
  const DAYS = [["mon", "Mon"], ["tue", "Tue"], ["wed", "Wed"], ["thu", "Thu"], ["fri", "Fri"], ["sat", "Sat"], ["sun", "Sun"]];

  async function api(url, opts = {}) {
    const res = await fetch(url, {
      headers: { "Content-Type": "application/json" },
      ...opts,
      body: opts.body ? JSON.stringify(opts.body) : undefined,
    });
    const data = await res.json().catch(() => ({}));
    if (res.status === 401 && data.auth === false) { location.replace("/login"); throw new Error("Session expired"); }
    if (!res.ok) throw new Error(data.error || `Request failed (${res.status})`);
    return data;
  }

  function toast(msg, type = "info") {
    const el = document.createElement("div");
    el.className = `toast ${type}`;
    const ic = type === "success" ? "checkCircle" : type === "error" ? "xCircle" : "activity";
    el.innerHTML = `${icon(ic)}<div>${esc(msg)}</div>`;
    $("#toasts").appendChild(el);
    setTimeout(() => { el.style.opacity = "0"; el.style.transition = ".3s"; setTimeout(() => el.remove(), 300); }, type === "error" ? 6000 : 3500);
  }

  const fmtBytes = b => {
    if (!b) return "0 B";
    const u = ["B", "KB", "MB", "GB", "TB"]; let i = 0;
    while (b >= 1000 && i < u.length - 1) { b /= 1024; i++; }
    return `${i ? b.toFixed(b < 10 ? 2 : b < 100 ? 1 : 0) : b} ${u[i]}`;
  };
  // size of the backup itself (before ZIP), and what it takes on disk
  const runSize = r => r.data_bytes || r.size_bytes || 0;
  const zipped = r => r.data_bytes && r.size_bytes && r.size_bytes < r.data_bytes;
  const fmtMb = mb => (mb == null ? "" : mb < 1024 ? `${mb.toFixed(1)} MB` : `${(mb / 1024).toFixed(2)} GB`);
  const parseDt = s => (s ? new Date(s.replace(" ", "T")) : null);
  function rel(s) {
    const d = parseDt(s); if (!d) return "—";
    const diff = (d - new Date()) / 1000, a = Math.abs(diff);
    const f = a < 60 ? `${Math.round(a)}s` : a < 3600 ? `${Math.round(a / 60)}m` : a < 86400 ? `${Math.round(a / 3600)}h` : `${Math.round(a / 86400)}d`;
    return diff > 0 ? `in ${f}` : `${f} ago`;
  }
  const fmtDt = s => { const d = parseDt(s); return d ? d.toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" }) : "—"; };
  function duration(a, b) {
    const s = Math.max(0, Math.round((parseDt(b || new Date().toISOString()) - parseDt(a)) / 1000));
    return s < 60 ? `${s}s` : `${Math.floor(s / 60)}m ${s % 60}s`;
  }
  function to12(t) {
    if (!t) return "";
    let [h, m] = t.split(":").map(Number); const ap = h >= 12 ? "PM" : "AM"; h = h % 12 || 12;
    return `${h}:${String(m).padStart(2, "0")} ${ap}`;
  }
  function schedText(s) {
    s = s || { type: "manual" };
    switch (s.type) {
      case "once": return s.run_at ? `Once on ${fmtDt(s.run_at)}` : "Once";
      case "interval": return `Every ${s.every || 1} ${s.unit || "hours"}`;
      case "daily": return `Daily at ${to12(s.time)}`;
      case "weekly": return `Weekly on ${(s.days || []).map(d => d[0].toUpperCase() + d.slice(1)).join(", ") || "—"} at ${to12(s.time)}`;
      case "monthly": return `Monthly on day ${s.day || 1} at ${to12(s.time)}`;
      default: return "Manual only";
    }
  }
  // Run button, or Stop while the job is running
  // Run and Stop side by side; Stop is greyed out until the job is running
  const runOrStop = (j, runLabel, runCls) =>
    `<button class="btn ${runCls} btn-sm" data-action="runJob" data-id="${j.id}" ${j.running ? "disabled" : ""}>${icon("play")} ${runLabel}</button>` +
    (j.stopping
      ? `<button class="btn btn-ghost btn-sm" disabled><span class="spinner"></span> Stopping…</button>`
      : j.running
        ? `<button class="btn btn-danger btn-sm" data-action="stopJob" data-id="${j.id}">${icon("stop")} Stop</button>`
        : `<button class="btn btn-stop btn-sm" disabled title="Stop is available while this backup is running">${icon("stop")} Stop</button>`);
  const stopAllBtn = () => {
    const n = S.jobs.filter(j => j.running && !j.stopping).length;
    return n ? `<button class="btn btn-danger" data-action="stopAll">${icon("stop")} Stop all running (${n})</button>`
      : `<button class="btn btn-stop" disabled title="No backups are running">${icon("stop")} Stop all</button>`;
  };
  const statusBadge = (st, extra = "") => {
    if (st === "running") return `<span class="badge running"><span class="spinner"></span>Running</span>`;
    if (st === "stopping") return `<span class="badge stopped"><span class="spinner"></span>Stopping…</span>`;
    if (st === "stopped") return `<span class="badge stopped">${icon("stop")}Stopped</span>`;
    if (st === "success") return `<span class="badge success">${icon("check")}Success</span>`;
    if (st === "failed") return `<span class="badge failed">${icon("x")}Failed</span>`;
    if (st === "disabled") return `<span class="badge disabled">Paused</span>`;
    return `<span class="badge idle">${extra || "Never run"}</span>`;
  };
  const typeIco = j => j.job_type === "files"
    ? `<div class="type-ico files">${icon("folder")}</div>`
    : LOGO[j.db_type] ? `<div class="type-ico brand">${logo(j.db_type)}</div>` : `<div class="type-ico database">${icon("db")}</div>`;

  // ------------------------------------------------------------------ state
  const S = { jobs: [], runs: [], stats: null, jobFilter: "all", jobSearch: "", histFilter: "all" };
  let W = null; // wizard state

  async function loadAll() {
    const [jobs, runs, stats] = await Promise.all([api("/api/jobs"), api("/api/runs?limit=300"), api("/api/stats")]);
    S.jobs = jobs; S.runs = runs; S.stats = stats;
    if (S.me?.role === "admin") { try { S.team = await api("/api/users/team"); } catch { S.team = null; } } else S.team = null;
    $("#navJobCount").textContent = jobs.length;
    updateChrome();
  }

  // ----------------------------------------------------------------- router
  const ROUTES = {
    dashboard: ["Dashboard", "Monitor your database backups, schedules and storage"],
    jobs: ["Backup Jobs", "Manage, run and schedule your backup jobs"],
    schedules: ["Schedules", "When each backup job runs next"],
    history: ["Logs", "Every backup run and its outcome"],
    alerts: ["Alert Emails", "Get an email when your backups finish or fail"],
    users: ["Users", "Who can sign in, and what they can do"],
    mail: ["Mail Settings", "Email server used for password-reset links"],
    share: ["Share Apex", "Give your team the installer and the server address"],
    create: ["Create Backup Job", "Set up a new folder, network share or database backup"],
    edit: ["Edit Backup Job", "Update job settings and schedule"],
  };
  const route = () => (location.hash.slice(1) || "dashboard");

  async function render(full = true) {
    const r = route(), base = r.split("/")[0];
    const [title, sub] = ROUTES[base] || ROUTES.dashboard;
    $("#pageTitle").textContent = title; $("#pageSub").textContent = sub;
    $$(".nav a").forEach(a => a.classList.toggle("active", a.dataset.route === base));
    const view = $("#view");
    if (base === "create" || base === "edit") {
      if (full) await openWizard(base === "edit" ? Number(r.split("/")[1]) : null);
      return;
    }
    W = null;
    if (base === "alerts") {
      if (full) { view.innerHTML = `<div class="card">${emptyState("refresh", "Loading…", "")}</div>`; hydrateIcons(view); }
      return loadAlertsView();
    }
    if (ADMIN_ROUTES.includes(base)) {
      if (full) { view.innerHTML = `<div class="card">${emptyState("refresh", "Loading…", "")}</div>`; hydrateIcons(view); }
      return base === "users" ? loadUsersView() : base === "share" ? loadShareView() : loadMailView();
    }
    if (base === "jobs") view.innerHTML = viewJobs();
    else if (base === "history") view.innerHTML = viewHistory();
    else if (base === "schedules") view.innerHTML = viewSchedules();
    else view.innerHTML = viewDashboard();
    if (full) view.firstElementChild?.classList.add("fade-in");
    hydrateIcons(view);
  }

  // -------------------------------------------------------------- dashboard
  const MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
  function fmtStamp(s, comma = false) {
    const d = parseDt(s); if (!d) return "—";
    let h = d.getHours(); const ap = h >= 12 ? "PM" : "AM"; h = h % 12 || 12;
    return `${String(d.getDate()).padStart(2, "0")} ${MON[d.getMonth()]} ${d.getFullYear()}${comma ? "," : ""} ${String(h).padStart(2, "0")}:${String(d.getMinutes()).padStart(2, "0")} ${ap}`;
  }
  function hms(a, b) {
    if (!a) return "—";
    const s = Math.max(0, Math.round((parseDt(b || new Date().toISOString()) - parseDt(a)) / 1000));
    return [Math.floor(s / 3600), Math.floor(s / 60) % 60, s % 60].map(n => String(n).padStart(2, "0")).join(":");
  }
  const jobOf = id => S.jobs.find(j => j.id === id);
  const engKey = j => (!j ? "files" : j.job_type === "files" ? "files" : j.db_type || "files");
  const engMark = j => LOGO[engKey(j)] ? `<span class="eng brand">${logo(engKey(j))}</span>` : `<span class="eng ${engKey(j)}">${icon(j && j.job_type === "files" ? "folder" : "db")}</span>`;
  const engLabel = j => (!j ? "—" : j.job_type === "files" ? "Folder / Share" : ENGINES[j.db_type]?.label || "Database");

  function donut(ok, bad) {
    const total = ok + bad, r = 80, C = 2 * Math.PI * r;
    const okLen = total ? (ok / total) * C : 0;
    const rate = total ? ((ok / total) * 100).toFixed(1).replace(/\.0$/, "") : null;
    return `<div class="donut">
      <svg viewBox="0 0 200 200">
        <circle cx="100" cy="100" r="${r}" stroke="${total ? "#ef4444" : "#e5eaf2"}"/>
        ${total ? `<circle cx="100" cy="100" r="${r}" stroke="#22c55e" stroke-dasharray="${okLen} ${C}"/>` : ""}
      </svg>
      <div class="center"><b>${rate == null ? "—" : rate + "%"}</b><span>Success Rate</span></div>
    </div>`;
  }

  function trendChart() {
    const days = [...Array(7)].map((_, i) => { const d = new Date(); d.setHours(0, 0, 0, 0); d.setDate(d.getDate() - (6 - i)); return { d, ok: 0, bad: 0 }; });
    S.runs.forEach(r => {
      const d = parseDt(r.started_at); if (!d) return; d.setHours(0, 0, 0, 0);
      const slot = days.find(x => x.d.getTime() === d.getTime());
      if (slot) r.status === "success" ? slot.ok++ : r.status === "failed" && slot.bad++;
    });
    const peak = Math.max(...days.map(x => x.ok + x.bad));
    const step = peak <= 5 ? 1 : peak <= 10 ? 2 : peak <= 25 ? 5 : Math.ceil(peak / 50) * 10;
    const top = Math.max(step * 5, Math.ceil(peak / step) * step);
    const W = 560, H = 240, L = 36, R = 10, T = 12, B = 30, ph = H - T - B, cw = (W - L - R) / 7, bw = Math.min(36, cw * 0.5);
    const y = v => T + ph - (v / top) * ph;
    let g = "";
    for (let v = 0; v <= top; v += step) g += `<line x1="${L}" x2="${W - R}" y1="${y(v)}" y2="${y(v)}"/><text x="${L - 8}" y="${y(v) + 4}" text-anchor="end">${v}</text>`;
    const cols = days.map((x, i) => {
      const cx = L + cw * i + cw / 2, okH = (x.ok / top) * ph, badH = (x.bad / top) * ph;
      return `<g class="col"><title>${fmtStamp(x.d.toISOString()).slice(0, 11)}: ${x.ok} successful, ${x.bad} failed</title>
        <rect x="${cx - cw / 2}" y="${T}" width="${cw}" height="${ph}" fill="transparent"/>
        ${x.ok ? `<rect class="bar" x="${cx - bw / 2}" y="${y(x.ok)}" width="${bw}" height="${okH}" fill="#22c55e" rx="2"/>` : ""}
        ${x.bad ? `<rect class="bar" x="${cx - bw / 2}" y="${y(x.ok + x.bad)}" width="${bw}" height="${badH}" fill="#ef4444" rx="2"/>` : ""}
        <text x="${cx}" y="${H - 8}" text-anchor="middle">${String(x.d.getDate()).padStart(2, "0")} ${MON[x.d.getMonth()]}</text></g>`;
    }).join("");
    return `<svg viewBox="0 0 ${W} ${H}"><g class="grid">${g}</g>${cols}</svg>`;
  }

  function viewDashboard() {
    const st = S.stats || {};
    const ok = st.success_runs || 0, bad = st.failed_runs || 0;
    const stat = (cls, ic, val, lbl, solid = false) => `
      <div class="stat ${cls}"><div class="stat-icon ${solid ? "solid" : ""}">${icon(ic)}</div>
        <div><div class="stat-val">${val}</div><div class="stat-lbl">${lbl}</div></div></div>`;
    const action = (cls, ic, href, title, sub) => `<a class="action ${cls}" href="${href}">${icon(ic)}<div><b>${title}</b><span>${sub}</span></div></a>`;
    const recent = S.runs.slice(0, 5);
    const upcoming = (st.upcoming || []).slice(0, 5);

    return `<div>
      <div class="stats">
        ${stat("blue", "db", st.total_jobs || 0, "Total Backup Jobs")}
        ${stat("green", "check", ok, "Successful Backups", true)}
        ${stat("red", "x", bad, "Failed Backups", true)}
      </div>

      <div class="dash-row r1">
        <div class="card">
          <div class="card-head"><h3>Backup Status Overview</h3></div>
          <div class="donut-wrap">
            ${donut(ok, bad)}
            <div class="legend">
              <span><i style="background:#22c55e"></i>Successful (${ok})</span>
              <span><i style="background:#ef4444"></i>Failed (${bad})</span>
            </div>
          </div>
        </div>
        <div class="card">
          <div class="card-head"><h3>Recent Backup Jobs</h3><a class="link" href="#history">View All ${icon("arrowRight")}</a></div>
          ${recent.length ? `<div class="table-wrap"><table class="table">
            <thead><tr><th>Job Name</th><th>Database</th><th>Started At</th><th>Duration</th><th>Status</th></tr></thead><tbody>
            ${recent.map(r => { const j = jobOf(r.job_id); return `<tr data-action="runDetail" data-id="${r.id}">
              <td><div class="job-cell">${engMark(j)}${esc(r.job_name)}</div></td>
              <td>${esc(engLabel(j))}</td><td>${fmtStamp(r.started_at)}</td>
              <td>${hms(r.started_at, r.finished_at)}</td><td>${statusBadge(r.status)}</td></tr>`; }).join("")}
          </tbody></table></div>` : emptyState("activity", "No backups yet", "Run a job to see it here.")}
        </div>
      </div>

      <div class="actions">
        ${action("blue", "dbPlus", "#create", "Create Backup Job", "Add a new database or folder backup")}
        ${action("purple", "calendar", "#schedules", "Schedule Backup", "Automate backup jobs")}
        ${action("amber", "db", "#jobs", "Manage Jobs", "Run, edit or pause backups")}
        ${action("red", "file", "#history", "View Logs", "Track every backup run")}
      </div>

      <div class="dash-row r3">
        <div class="card">
          <div class="card-head"><h3>Backup Trend (Last 7 Days)</h3></div>
          <div class="chart">${trendChart()}
            <div class="legend inline"><span><i style="background:#22c55e"></i>Successful Backups</span><span><i style="background:#ef4444"></i>Failed Backups</span></div>
          </div>
        </div>
        <div class="card">
          <div class="card-head"><h3>${icon("calendar")} Upcoming Scheduled Jobs</h3><a class="link" href="#schedules">View All ${icon("arrowRight")}</a></div>
          ${upcoming.length ? `<div class="up-list">${upcoming.map(u => {
            const j = jobOf(u.id) || u;
            return `<div class="up-item"><div class="nm">${engMark(j)}<span>${esc(u.name)}</span></div>
              <div>${esc(schedText(j.schedule))}</div>
              <div class="nx">${icon("clock")}Next: ${fmtStamp(u.next_run, true)}</div></div>`;
          }).join("")}</div>` : emptyState("calendar", "Nothing scheduled", "Add a schedule to a job to automate it.")}
        </div>
      </div>
    </div>`;
  }

  // -------------------------------------------------------------- schedules
  function viewSchedules() {
    const list = [...S.jobs].sort((a, b) => (a.next_run || "9") .localeCompare(b.next_run || "9"));
    return `<div>
      <div class="toolbar"><div style="flex:1"></div>${stopAllBtn()}<a href="#create" class="btn btn-primary">${icon("plus")} New Scheduled Job</a></div>
      <div class="card">
        ${list.length ? `<div class="table-wrap" style="padding-top:12px"><table class="table">
          <thead><tr><th>Job Name</th><th>Database</th><th>Schedule</th><th>Next Run</th><th>Last Run</th><th>Enabled</th><th></th></tr></thead><tbody>
          ${list.map(j => `<tr>
            <td><div class="job-cell">${engMark(j)}${esc(j.name)}</div></td>
            <td>${esc(engLabel(j))}</td>
            <td>${esc(schedText(j.schedule))}</td>
            <td>${j.enabled && j.next_run ? fmtStamp(j.next_run) : '<span class="muted">—</span>'}</td>
            <td>${j.running ? statusBadge(j.stopping ? "stopping" : "running") : j.last_status ? statusBadge(j.last_status) : '<span class="muted">Never</span>'}</td>
            <td><label class="switch"><input type="checkbox" data-action="toggleJob" data-id="${j.id}" ${j.enabled ? "checked" : ""}><span class="slider"></span></label></td>
            <td style="text-align:right;white-space:nowrap">
              ${runOrStop(j, "Run", "btn-ghost")}
              <a href="#edit/${j.id}" class="btn btn-ghost btn-sm">${icon("edit")} Edit</a></td></tr>`).join("")}
        </tbody></table></div>` : emptyState("calendar", "No jobs yet", "Create a backup job and give it a schedule.",
          `<div style="margin-top:18px"><a href="#create" class="btn btn-primary">${icon("plus")} Create Job</a></div>`)}
      </div>
    </div>`;
  }

  // ------------------------------------------------------- sidebar & alerts
  function updateChrome() {
    const st = S.stats || {};
    $("#hRunning").textContent = st.running || 0;
    $("#hLast").textContent = st.last_success_at ? rel(st.last_success_at).replace(/m ago$/, " mins ago").replace(/h ago$/, " hrs ago") : "Never";
    const dot = $("#healthDot");
    if (st.scheduler_running === false) { dot.className = "dot bad"; $("#healthText").textContent = "Scheduler stopped"; }
    else if (st.failed_24h) { dot.className = "dot warn"; $("#healthText").textContent = `${st.failed_24h} failed in last 24h`; }
    else { dot.className = "dot live"; $("#healthText").textContent = "System Healthy"; }
    const newUsers = S.team?.new_users || [];
    $("#bellDot").hidden = !st.failed_24h && !newUsers.length;
    const items = S.runs.filter(r => r.status !== "running").slice(0, 6);
    const userItems = newUsers.slice(0, 5).map(u => `
      <a class="notif-item" href="#users">
        <span class="ok">${icon("userPlus")}</span>
        <div><b>${esc(u.username)}</b> created an account${u.email ? ` <span class="muted">(${esc(u.email)})</span>` : ""}
          <div class="small muted">New Operator · ${fmtStamp(u.created_at)}</div></div>
      </a>`).join("");
    $("#notifMenu").innerHTML = `<div class="notif-head">Notifications</div>` + userItems + (items.length || userItems ? items.map(r => `
      <div class="notif-item" data-action="runDetail" data-id="${r.id}">
        <span class="${r.status === "success" ? "ok" : "x"}">${icon(r.status === "success" ? "checkCircle" : "xCircle")}</span>
        <div><b>${esc(r.job_name)}</b> ${r.status === "success" ? "completed" : "failed"}<div class="small muted">${fmtStamp(r.finished_at || r.started_at)}</div></div>
      </div>`).join("") : `<div class="notif-empty">No notifications yet</div>`);
    const badge = $("#navUserNew");
    if (badge) { badge.textContent = newUsers.length ? `${newUsers.length} new` : ""; badge.hidden = !newUsers.length; }
  }

  // ------------------------------------------------- admin: share with team
  function copyText(t) {
    const done = () => toast("Copied: " + t, "success");
    if (navigator.clipboard && window.isSecureContext) return navigator.clipboard.writeText(t).then(done);
    const ta = document.createElement("textarea"); ta.value = t; document.body.appendChild(ta); ta.select();
    document.execCommand("copy"); ta.remove(); done();
  }
  function shareCard() {
    const t = S.team; if (!t) return `<div class="card">${emptyState("refresh", "Loading…", "")}</div>`;
    return `<div class="card share-card fade-in">
        <div class="card-head"><h3>${icon("share")} Share Apex with your team</h3><span class="muted small">Version ${esc(t.version)}</span></div>
        <div class="share-body">
          <ol class="share-steps">
            <li>Send <b>ApexBackup-Setup.exe</b> to your team (email, chat or a shared folder).</li>
            <li>They run it. The server address is filled in for them; they just confirm it.</li>
            <li>Apex opens on <b>Create your account</b>. New accounts are Operators and appear under <a href="#users">Users</a>.</li>
          </ol>
          <div class="share-addr"><span class="muted small">Server address</span>
            <div class="addr-box"><code>${esc(t.team_url)}</code>
              <button class="btn btn-ghost btn-sm" data-action="copyAddr" data-url="${esc(t.team_url)}">${icon("copy")} Copy</button></div></div>
          <div class="share-btns">
            ${t.setup_available
              ? `<a class="btn btn-primary" href="/download/setup" download>${icon("download")} Download Setup.exe <span class="muted-w">(${t.setup_mb} MB)</span></a>
                 <button class="btn btn-ghost" data-action="revealSetup" hidden>${icon("folder")} Show file in folder</button>`
              : `<span class="muted small">The installer is available once Apex is installed on this server with Setup.exe.</span>`}
          </div>
          <div class="hint">Each Operator sees only the backup jobs, logs and backup files they create. Administrators see everyone's.</div>
          ${t.signup ? "" : `<div class="hint warn-hint">${icon("alert")} Self sign-up is off: new people can't create an account until you switch it on under <a href="#users">Users</a>.</div>`}
        </div>
      </div>`;
  }
  async function loadShareView() {
    const view = $("#view");
    if (!isAdmin()) { view.innerHTML = adminOnly(); return hydrateIcons(view); }
    try { S.team = await api("/api/users/team"); } catch (e) { toast(e.message, "error"); }
    if (route() !== "share") return;
    view.innerHTML = `<div class="share-page">${shareCard()}</div>`;
    hydrateIcons(view);
  }
  function joinedCard() {
    const t = S.team; if (!t) return "";
    const isNew = u => (U.newIds || []).includes(u.id);
    return `<div class="card joined-card">
        <div class="card-head"><h3>${icon("userPlus")} Recently joined</h3><span class="muted small">Newest accounts first</span></div>
        <div class="joined joined-row">${(t.recent || []).map(u => `
          <div class="joined-item">
            <span class="u-avatar ${u.role === "admin" ? "" : "op"}">${esc(u.username[0].toUpperCase())}</span>
            <div><b>${esc(u.username)}</b>${isNew(u) ? '<span class="pill-new">New</span>' : ""}
              <div class="small muted">${u.source === "signup" ? "Created their own account" : "Added by an admin"} · ${fmtStamp(u.created_at)}</div></div>
            <span class="role-badge ${u.role}">${esc(u.role_label)}</span>
          </div>`).join("") || emptyState("users", "No users yet", "")}</div>
      </div>`;
  }

  const emptyState = (ic, title, text, btn = "") => `<div class="empty"><div class="empty-ico">${icon(ic)}</div><h4>${title}</h4><div>${text}</div>${btn}</div>`;

  // ------------------------------------------------------------------- jobs
  function viewJobs() {
    const q = S.jobSearch.toLowerCase();
    const list = S.jobs.filter(j =>
      (S.jobFilter === "all" || j.job_type === S.jobFilter) &&
      (!q || `${j.name} ${j.owner || ""} ${j.description} ${j.source_path} ${j.dest_path} ${j.db_host} ${j.db_name}`.toLowerCase().includes(q)));
    const seg = (v, l) => `<button class="${S.jobFilter === v ? "active" : ""}" data-action="jobFilter" data-val="${v}">${l}</button>`;
    return `<div>
      <div class="toolbar">
        <div class="search"><span data-icon="search"></span><input class="input" id="jobSearch" placeholder="Search jobs, paths, hosts..." value="${esc(S.jobSearch)}"></div>
        <div class="seg">${seg("all", "All")}${seg("files", "Folders")}${seg("database", "Databases")}</div>
        <div style="flex:1"></div>
        ${stopAllBtn()}
        <a href="#create" class="btn btn-primary">${icon("plus")} Create Job</a>
      </div>
      ${list.length ? `<div class="jobs-grid">${list.map(jobCard).join("")}</div>`
        : `<div class="card">${emptyState("layers", S.jobs.length ? "No matching jobs" : "No backup jobs yet",
            S.jobs.length ? "Try a different search or filter." : "Create your first job to protect folders, network shares or database tables.",
            S.jobs.length ? "" : `<div style="margin-top:18px"><a href="#create" class="btn btn-primary">${icon("plus")} Create your first job</a></div>`)}</div>`}
    </div>`;
  }

  function jobCard(j) {
    const isDb = j.job_type === "database";
    const src = isDb
      ? `${ENGINES[j.db_type]?.label || j.db_type} · ${esc(j.db_host)}${j.db_port ? ":" + j.db_port : ""}<br><span class="muted">${j.db_names.length ? `${j.db_names.length} database(s): ${esc(j.db_names.join(", "))}` : "No databases"}${j.agent_jobs && SERVER_JOBS[j.db_type] ? ` + all ${SERVER_JOBS[j.db_type].title}` : ""}</span>`
      : esc(j.source_path);
    const status = j.stopping ? "stopping" : j.running ? "running" : !j.enabled ? "disabled" : j.last_status;
    return `<div class="card job-card ${j.enabled ? "" : "off"}">
      <div class="job-top">
        ${typeIco(j)}
        <div style="flex:1;min-width:0">
          <div class="job-title">${esc(j.name)}${j.owner ? `<span class="owner-tag" title="Created by">${icon("users")}${esc(j.owner)}</span>` : ""}</div>
          <div class="job-desc">${esc(j.description) || '<span style="opacity:.6">No description</span>'}</div>
        </div>
        ${statusBadge(status)}
      </div>
      <div class="job-flow">
        <div class="flow-side"><div class="k">${isDb ? "Database" : "Source"}</div><div class="v">${src}</div></div>
        <div class="flow-arrow">${icon("arrowRight")}</div>
        <div class="flow-side"><div class="k">Destination</div><div class="v">${esc(j.dest_path)}</div></div>
      </div>
      <div class="job-meta">
        <span class="meta-chip">${icon("calendar")}${esc(schedText(j.schedule))}</span>
        ${j.next_run ? `<span class="meta-chip">${icon("clock")}Next ${rel(j.next_run)}</span>` : ""}
        ${j.last_run_at ? `<span class="meta-chip">${icon("activity")}Last ${rel(j.last_run_at)}</span>` : ""}
        ${isDb && j.db_names.length ? `<span class="meta-chip">${icon("file")}${j.db_type === "mssql" ? "Full .BAK" : j.db_type === "postgres" && j.export_format === "plain" ? "Plain .SQL" : "Full dump"}</span>` : ""}
        ${!isDb ? `<span class="meta-chip">${icon("layers")}${FILES_MODES[j.files_mode || "full"][1]}</span>` : ""}
        ${isDb && j.agent_jobs && SERVER_JOBS[j.db_type] ? `<span class="meta-chip">${icon("calendar")}${j.db_type === "mssql" ? "Agent jobs" : "Events"}</span>` : ""}
        ${j.compress && !(!isDb && j.files_mode === "update") ? `<span class="meta-chip">${icon("archive")}ZIP</span>` : ""}
      </div>
      <div class="job-actions">
        ${runOrStop(j, "Run now", "btn-success")}
        <a href="#edit/${j.id}" class="btn btn-ghost btn-sm">${icon("edit")} Edit</a>
        <span class="spacer"></span>
        <label class="switch" title="${j.enabled ? "Schedule enabled" : "Schedule paused"}"><input type="checkbox" data-action="toggleJob" data-id="${j.id}" ${j.enabled ? "checked" : ""}><span class="slider"></span></label>
        <button class="icon-btn danger" title="Delete" data-action="deleteJob" data-id="${j.id}">${icon("trash")}</button>
      </div>
    </div>`;
  }

  // ---------------------------------------------------------------- history
  function viewHistory() {
    const list = S.runs.filter(r => S.histFilter === "all" || r.status === S.histFilter);
    const seg = (v, l) => `<button class="${S.histFilter === v ? "active" : ""}" data-action="histFilter" data-val="${v}">${l}</button>`;
    return `<div>
      <div class="toolbar">
        <div class="seg">${seg("all", "All")}${seg("success", "Success")}${seg("failed", "Failed")}${seg("stopped", "Stopped")}${seg("running", "Running")}</div>
        <div style="flex:1"></div>
        <button class="btn btn-ghost" data-action="clearHistory">${icon("trash")} Clear history</button>
      </div>
      <div class="card">
        ${list.length ? `<table class="table"><thead><tr><th>Job</th><th>Status</th><th>Trigger</th><th>Started</th><th>Duration</th><th>Size</th><th>Message</th></tr></thead><tbody>
          ${list.map(r => `<tr data-action="runDetail" data-id="${r.id}">
            <td><b>${esc(r.job_name)}</b></td><td>${statusBadge(r.status)}</td>
            <td><span class="meta-chip">${icon(r.trigger === "scheduled" ? "calendar" : "hand")}${r.trigger === "scheduled" ? "Scheduled" : "Manual"}</span></td>
            <td class="muted">${fmtDt(r.started_at)}</td><td>${duration(r.started_at, r.finished_at)}</td>
            <td>${r.status === "success" ? `${fmtBytes(runSize(r))}${zipped(r) ? `<div class="small muted">ZIP ${fmtBytes(r.size_bytes)}</div>` : ""}` : "—"}</td><td class="msg-cell">${esc(r.message)}</td></tr>`).join("")}
        </tbody></table>` : emptyState("clock", "No runs found", "Backup executions will be listed here.")}
      </div>
    </div>`;
  }

  function showRun(id) {
    const r = S.runs.find(x => x.id === id); if (!r) return;
    $("#runDetail").innerHTML = `
      <div style="margin-bottom:16px">${statusBadge(r.status)}</div>
      <div class="detail-grid">
        <div class="k">Job</div><div class="v"><b>${esc(r.job_name)}</b></div>
        <div class="k">Trigger</div><div class="v">${r.trigger === "scheduled" ? "Scheduled" : "Manual"}</div>
        <div class="k">Started</div><div class="v">${fmtDt(r.started_at)}</div>
        <div class="k">Finished</div><div class="v">${fmtDt(r.finished_at)}</div>
        <div class="k">Duration</div><div class="v">${duration(r.started_at, r.finished_at)}</div>
        <div class="k">Backup size</div><div class="v">${runSize(r) ? `<b>${fmtBytes(runSize(r))}</b> <span class="muted">(${runSize(r).toLocaleString("en-US")} bytes)</span>` : "—"}</div>
        ${zipped(r) ? `<div class="k">Saved as ZIP</div><div class="v">${fmtBytes(r.size_bytes)} <span class="muted">(${r.size_bytes.toLocaleString("en-US")} bytes, ${Math.round(100 - r.size_bytes / r.data_bytes * 100)}% smaller)</span></div>` : ""}
        <div class="k">Output</div><div class="v">${esc(r.output_path) || "—"}</div>
      </div>
      <div class="detail-msg">${esc(r.message)}</div>`;
    openModal("runModal");
  }

  // ----------------------------------------------------------------- wizard
  const STEPS = [
    ["Job Details", "Name, description & type"],
    ["Source", "Folder, share or database"],
    ["Destination", "Where backups are stored"],
    ["Schedule", "When the backup runs"],
  ];

  function blankJob() {
    const t = new Date(Date.now() + 3600e3);
    const local = new Date(t - t.getTimezoneOffset() * 60e3).toISOString().slice(0, 16);
    return {
      name: "", description: "", job_type: "", source_path: "", source_user: "", source_pass: "",
      dest_path: "", dest_user: "", dest_pass: "", db_type: "", db_host: "", db_port: "", db_user: "", db_pass: "", db_auth: "sql",
      db_name: "", db_names: [], server_path: "", export_format: "csv", compress: true, retention: 7, enabled: true, files_mode: "full", agent_jobs: false,
      schedule: { type: "daily", time: "02:00", every: 6, unit: "hours", days: ["mon", "wed", "fri"], day: 1, run_at: local },
    };
  }

  async function openWizard(editId) {
    W = { step: 0, editId, data: blankJob(), databases: [], server: null, includeSystem: false, connStatus: null, loading: false, dbSearch: "", saved: {} };
    if (editId) {
      try {
        const j = await api(`/api/jobs/${editId}`);
        Object.keys(j).forEach(k => { if (j[k] === null && k in W.data) j[k] = ""; });
        W.data = { ...W.data, ...j, schedule: { ...W.data.schedule, ...j.schedule }, source_pass: "", dest_pass: "", db_pass: "", db_port: j.db_port || "" };
        W.saved = { source_pass: j.has_source_pass, dest_pass: j.has_dest_pass, db_pass: j.has_db_pass };
        if (j.job_type === "database") {
          W.databases = j.db_names.map(n => ({ name: n, size_mb: null }));
          W.connStatus = { ok: true, msg: "Saved connection — click Connect to refresh the database list." };
        }
      } catch (e) { toast(e.message, "error"); location.hash = "#jobs"; return; }
    }
    renderWizard();
  }

  function renderWizard() {
    const v = $("#view");
    const fade = W.shownStep !== W.step ? "fade-in" : ""; W.shownStep = W.step;
    v.innerHTML = `<div class="wizard ${fade}">
      <div class="card steps">
        ${STEPS.map((s, i) => `<div class="step ${i === W.step ? "active" : i < W.step ? "done" : ""}" data-action="gotoStep" data-step="${i}">
          <div class="step-num">${i < W.step ? icon("check") : i + 1}</div><div><b>${s[0]}</b><small>${s[1]}</small></div></div>`).join("")}
      </div>
      <div class="card wiz-body">
        ${[stepDetails, stepSource, stepDest, stepSchedule][W.step]()}
        <div class="wiz-foot">
          <div class="row-gap">
            ${W.step > 0 ? `<button class="btn btn-ghost" data-action="prevStep">${icon("arrowLeft")} Back</button>` : `<a href="#jobs" class="btn btn-ghost">Cancel</a>`}
          </div>
          <div class="row-gap">
            ${W.step < 3 ? `<button class="btn btn-primary" data-action="nextStep">Continue ${icon("arrowRight")}</button>`
              : `<button class="btn btn-primary" data-action="saveJob">${icon("check")} ${W.editId ? "Save Changes" : "Create Job"}</button>`}
          </div>
        </div>
      </div>
    </div>`;
    hydrateIcons(v);
  }

  const val = k => esc(k.split(".").reduce((o, p) => o?.[p], W.data) ?? "");
  const pwPh = k => (W.editId && W.saved[k] ? "•••••••• (saved – leave blank to keep)" : "Password");

  function stepDetails() {
    const d = W.data;
    return `<h2>Job Details</h2><p class="muted">Give your backup job a clear name and choose what you want to back up.</p>
      <div class="field"><label class="lbl">Job Name <span class="req">*</span></label>
        <input class="input" data-bind="name" value="${val("name")}" placeholder="e.g. Finance Share Nightly Backup" maxlength="120"></div>
      <div class="field"><label class="lbl">Description</label>
        <textarea class="input" data-bind="description" placeholder="What does this job protect? Who owns it?">${val("description")}</textarea></div>
      <label class="lbl">Backup Type <span class="req">*</span></label>
      <div class="choice-grid">
        <div class="choice ${d.job_type === "files" ? "selected" : ""}" data-action="setType" data-val="files">
          <div class="type-ico files">${icon("folder")}</div><b>Folder / Network Path</b>
          <span class="muted">Back up a local folder or a network share (\\\\server\\share) to another location.</span></div>
        <div class="choice ${d.job_type === "database" ? "selected" : ""}" data-action="setType" data-val="database">
          <div class="logo-row">${["mssql", "mysql", "postgres"].map(k => `<span class="type-ico brand">${logo(k)}</span>`).join("")}</div><b>Database Backup</b>
          <span class="muted">Connect by IP to SQL Server, MySQL or PostgreSQL and take full backups (.bak) of one or more databases.</span></div>
      </div>`;
  }

  function stepSource() {
    const d = W.data;
    if (d.job_type === "files") {
      return `<h2>Source Folder</h2><p class="muted">Choose the local folder or network path you want to back up.</p>
        <div class="field"><label class="lbl">Folder or Network Path <span class="req">*</span></label>
          <div class="input-group"><input class="input" data-bind="source_path" value="${val("source_path")}" placeholder="D:\\Projects  or  \\\\192.168.1.20\\shared">
          <button class="btn btn-ghost" data-action="browse" data-target="source_path">${icon("folder")} Browse</button></div>
          <div class="hint">Local paths (C:\\Data) and UNC network paths (\\\\server\\share\\folder) are both supported.</div></div>
        ${netCreds("source")}`;
    }
    const list = W.databases.filter(x => !W.dbSearch || x.name.toLowerCase().includes(W.dbSearch.toLowerCase()));
    const allOn = list.length && list.every(x => d.db_names.includes(x.name));
    const selMb = W.databases.filter(x => d.db_names.includes(x.name)).reduce((a, x) => a + (x.size_mb || 0), 0);
    return `<h2>Database Source</h2><p class="muted">Choose the database engine, connect by IP address, then select the databases to back up.</p>
      <label class="lbl">Database Engine <span class="req">*</span></label>
      <div class="choice-grid">
        ${Object.entries(ENGINES).map(([k, e]) => `<div class="choice engine ${d.db_type === k ? "selected" : ""}" data-action="setEngine" data-val="${k}">
          <div class="type-ico brand">${logo(k)}</div><div><b>${e.label}</b><span class="muted">Port ${e.port}</span></div></div>`).join("")}
      </div>
      ${d.db_type ? `<div class="conn-box">
        <div class="grid-3">
          <div class="field"><label class="lbl">Server IP Address / Host <span class="req">*</span></label>
            <input class="input" data-bind="db_host" value="${val("db_host")}" placeholder="192.168.1.50"></div>
          <div class="field"><label class="lbl">Port</label>
            <input class="input" type="number" data-bind="db_port" value="${val("db_port")}" placeholder="${ENGINES[d.db_type].port}"></div>
        </div>
        ${d.db_type === "mssql" ? `<div class="field"><label class="lbl">Authentication</label>
          <div class="pills">
            <button class="pill-btn ${d.db_auth !== "windows" ? "active" : ""}" data-action="setAuth" data-val="sql">${icon("lock")} SQL Server Authentication</button>
            <button class="pill-btn ${d.db_auth === "windows" ? "active" : ""}" data-action="setAuth" data-val="windows">${icon("server")} Windows Authentication</button>
          </div>
          <div class="hint">${d.db_auth === "windows"
            ? "Uses the Windows account running Apex. Requires this PC to be on the same domain as the SQL Server."
            : "Use a SQL login such as <b>sa</b>. The server must allow “SQL Server and Windows Authentication mode”."}</div></div>` : ""}
        ${d.db_type === "mssql" && d.db_auth === "windows" ? "" : `<div class="grid-2">
          <div class="field"><label class="lbl">Username${d.db_type === "mssql" ? ' <span class="req">*</span>' : ""}</label>
            <input class="input" data-bind="db_user" value="${val("db_user")}" placeholder="${d.db_type === "mssql" ? "sa" : d.db_type === "mysql" ? "root" : "postgres"}" autocomplete="off"></div>
          <div class="field"><label class="lbl">Password</label>
            <input class="input" type="password" data-bind="db_pass" value="${val("db_pass")}" placeholder="${pwPh("db_pass")}" autocomplete="new-password"></div>
        </div>`}
        <button class="btn btn-primary" data-action="dbConnect" ${W.loading ? "disabled" : ""}>${W.loading ? '<span class="spinner"></span> Connecting...' : icon("plug") + " Connect"}</button>
        ${W.connStatus ? `<div class="conn-status ${W.connStatus.ok ? "ok" : "bad"}">${icon(W.connStatus.ok ? "checkCircle" : "xCircle")}<span>${esc(W.connStatus.msg)}</span></div>` : ""}
      </div>` : ""}
      ${W.databases.length || d.agent_jobs ? `<div style="margin-top:20px">
        <label class="lbl">Databases to back up <span class="req">*</span>
          <span class="muted" style="font-weight:400">(${d.db_names.length} selected${selMb ? ` · ~${fmtMb(selMb)}` : ""})</span></label>
        <div class="tables-box">
          <div class="tables-head">
            <input type="checkbox" data-action="toggleAllDbs" ${allOn ? "checked" : ""} title="Select all">
            <input class="input" id="dbSearch" placeholder="Filter databases..." value="${esc(W.dbSearch)}">
            <label class="small muted row-gap" style="gap:6px;white-space:nowrap;cursor:pointer">
              <input type="checkbox" data-action="toggleSystemDbs" ${W.includeSystem ? "checked" : ""}> System databases</label>
          </div>
          <div class="tables-list">
            ${list.length ? list.map(x => { const on = d.db_names.includes(x.name); return `
              <div class="table-item ${on ? "checked" : ""}" data-action="toggleDb" data-name="${esc(x.name)}">
                <input type="checkbox" ${on ? "checked" : ""} tabindex="-1" style="pointer-events:none">${icon("db")}<span>${esc(x.name)}</span>
                <span class="rows">${fmtMb(x.size_mb)}</span></div>`; }).join("")
              : `<div class="empty small">No databases found</div>`}
          </div>
        </div>
        ${SERVER_JOBS[d.db_type] ? `<div class="switch-row" style="margin-top:18px">
          <div><b>${icon("calendar")} Also back up all ${SERVER_JOBS[d.db_type].title}</b>
            <span class="small muted">${SERVER_JOBS[d.db_type].hint} To back up only the jobs, leave every database unticked.</span></div>
          <label class="switch"><input type="checkbox" data-bind="agent_jobs" ${d.agent_jobs ? "checked" : ""}><span class="slider"></span></label></div>` : ""}
        ${d.db_type === "mssql" ? `<div class="field" style="margin-top:18px"><label class="lbl">Server backup folder <span class="muted" style="font-weight:400">(on the SQL Server machine — optional)</span></label>
          <input class="input" data-bind="server_path" value="${val("server_path")}" placeholder="${esc(W.server?.backup_path || "SQL Server default backup folder")}">
          <div class="hint">SQL Server writes each .bak here first; Apex then copies it to your destination and removes the server copy.
            Leave blank to use the server default. For databases larger than 2 GB on a remote server, enter a share both machines can reach, e.g. <code>\\\\fileserver\\sqlbackups</code>.</div></div>
          ${netCreds("source", "Network login for the SQL Server backup folder (recommended for big databases)",
            "A domain account that can open the backup folder above, or the server's drive share (for example <code>\\\\" + esc(d.db_host.split(/[\\,]/)[0] || "sqlserver") + "\\D$</code>, which needs an administrator of that server). " +
            "With it Apex copies the .bak over the network at full speed; without it, big backups crawl through the SQL connection.")}` : ""}
        ${d.db_type === "postgres" ? `<div class="field" style="margin-top:18px"><label class="lbl">Backup file format</label>
          <div class="pills">
            <button class="pill-btn ${d.export_format !== "plain" ? "active" : ""}" data-action="setPgFormat" data-val="custom">${icon("archive")} Compressed (.backup)</button>
            <button class="pill-btn ${d.export_format === "plain" ? "active" : ""}" data-action="setPgFormat" data-val="plain">${icon("file")} Plain SQL (.sql)</button>
          </div>
          <div class="hint">${d.export_format === "plain"
            ? "A readable SQL script, the same as <code>pg_dump</code> on the server makes. About 3× bigger. Restore with <code>psql -f file.sql</code>."
            : "PostgreSQL's custom format, gzip-compressed (about 3× smaller). Restore with <code>pg_restore</code> or pgAdmin → Restore."}</div></div>` : ""}
        <div class="sched-preview" style="margin-top:18px"><div class="type-ico">${icon("archive")}</div><div class="small">${formatNote()}</div></div>
      </div>` : ""}`;
  }

  function formatNote() {
    const d = W.data, sv = W.server || {};
    if (d.db_type === "mssql") {
      return `<b>Full .bak backup</b> of each selected database (COPY_ONLY, so your existing SQL backup chain is not affected)` +
        (sv.edition ? ` · ${esc(sv.edition)}` : "") +
        (sv.express ? " (Express edition)." : ".") + " Not compressed: each .bak is the full size of the database's data." +
        ` The .bak files are saved at the destination at their full size.`;
    }
    const tool = d.db_type === "postgres" ? "pg_dump" : "mysqldump";
    if (W.server && !sv.dump_tool) return `<b>${tool} was not found</b> on this PC, so each database will be exported table-by-table as SQL. Install ${d.db_type === "postgres" ? "PostgreSQL client tools" : "MySQL client tools"} for a native full dump.`;
    return `<b>Full ${tool} backup</b> of each selected database (${d.db_type === "postgres" ? (d.export_format === "plain" ? "plain .sql file, restore with psql" : ".backup file, restore with pg_restore") : ".sql file"}), saved at the destination at its full size.`;
  }

  function netCreds(prefix, title = "Network share credentials (optional)",
                    hint = "Only needed when the network path requires a different login than the current Windows user.") {
    const has = W.data[`${prefix}_user`];
    return `<details class="adv" ${has ? "open" : ""}><summary>${icon("lock")} ${title}</summary>
      <div class="grid-2">
        <div class="field"><label class="lbl">Username</label><input class="input" data-bind="${prefix}_user" value="${val(prefix + "_user")}" placeholder="DOMAIN\\user" autocomplete="off"></div>
        <div class="field"><label class="lbl">Password</label><input class="input" type="password" data-bind="${prefix}_pass" placeholder="${pwPh(prefix + "_pass")}" autocomplete="new-password"></div>
      </div>
      <div class="hint" style="margin-top:-8px">${hint}</div></details>`;
  }

  const SERVER_JOBS = {
    mssql: { title: "SQL Server Agent jobs", folder: "SQL_Agent_Jobs",
      hint: "Each run saves every job under SQL Server Agent → Jobs as a .sql script (steps, schedules, owner, alerts), one file per job plus one file with all of them. Jobs you add later are included automatically. Restore a job by opening its file in SSMS and pressing F5." },
    mysql: { title: "MySQL scheduled events", folder: "MySQL_Events",
      hint: "Each run saves every scheduled EVENT on the server as a .sql script, one file per event plus one file with all of them. Events you add later are included automatically. Restore with the mysql client or MySQL Workbench." },
  };

  const FILES_MODES = {
    full: ["Create a full backup each time and copy all files", "Full copy"],
    update: ["Incremental backup by updating only new or modified files", "Update new/changed"],
    chain: ["Keep a full backup and several incremental copies", "Full + incrementals"],
  };

  function stepDest() {
    const d = W.data, files = d.job_type === "files", mode = files ? (d.files_mode || "full") : "full";
    const dir = (d.dest_path || "<destination>").replace(/[\\/]$/, ""), base = (d.name || "job").replace(/[^\w-]+/g, "_"), zip = d.compress ? ".zip" : "";
    return `<h2>Destination</h2><p class="muted">Choose where backup copies will be written${mode === "update" ? "." : ". Each run creates a timestamped backup."}</p>
      <div class="field"><label class="lbl">Destination Folder or Network Path <span class="req">*</span></label>
        <div class="input-group"><input class="input" data-bind="dest_path" value="${val("dest_path")}" placeholder="E:\\Backups  or  \\\\nas01\\backups">
        <button class="btn btn-ghost" data-action="browse" data-target="dest_path">${icon("folder")} Browse</button></div>
        <div class="hint">The folder is created automatically if it doesn't exist.</div></div>
      ${netCreds("dest")}
      ${files ? `<div class="field"><label class="lbl">Backup type</label>
        <div class="mode-list">${Object.entries(FILES_MODES).map(([k, [l]]) =>
          `<button type="button" class="pill-btn ${mode === k ? "active" : ""}" data-action="setFilesMode" data-val="${k}">${esc(l)}</button>`).join("")}</div>
        <div class="hint">${{
          full: "Every run makes a complete new copy. Simple to restore; uses the most space.",
          update: "Keeps one copy and each run copies only files that are new or changed since the last run. Files deleted from the source stay in the copy.",
          chain: "The first run makes a full copy; the next runs make small copies holding only new or changed files. After the number of copies below, a new full copy starts. To restore, use the full copy, then each incremental copy in date order.",
        }[mode]}</div></div>` : ""}
      <div class="grid-2">
        ${mode === "update" ? `<div class="switch-row"><div><b>Compress to ZIP</b><span class="small muted">Not used: the copy is updated in place</span></div>
          <label class="switch"><input type="checkbox" disabled><span class="slider"></span></label></div>`
        : files ? `<div class="switch-row"><div><b>Compress to ZIP</b><span class="small muted">Saves space, single file per run</span></div>`
        : `<div class="switch-row"><div><b>Pack into one ZIP</b><span class="small muted">One file per run, same size as the backup files (not compressed). Off = plain .bak / .sql files in a folder</span></div>`}
        ${mode === "update" ? "" : `
          <label class="switch"><input type="checkbox" data-bind="compress" ${d.compress ? "checked" : ""}><span class="slider"></span></label></div>`}
        ${mode === "update" ? "" : `<div class="switch-row"><div><b>${files ? "Number of copies" : "Keep last backups"}</b><span class="small muted">${
          mode === "chain" ? "Incremental copies before a new full copy (0 = never)" : files ? "Full copies to keep (0 = keep all)" : "0 = keep everything"}</span></div>
          <input class="input" type="number" min="0" style="width:90px" data-bind="retention" value="${val("retention")}"></div>`}
      </div>
      <div class="sched-preview" style="margin-top:22px">${icon("archive")}
        <div class="small">Output example: <code>${esc(dir)}\\${esc(base)}${mode === "update" ? "\\…" : mode === "chain" ? `_YYYYMMDD_HHMMSS_full${zip}` : `_YYYYMMDD_HHMMSS${zip}`}</code>${
          mode === "chain" ? `, then <code>${esc(base)}_YYYYMMDD_HHMMSS_incr${zip}</code>` : ""}</div></div>`;
  }

  function stepSchedule() {
    const d = W.data, s = d.schedule;
    const opt = (v, ic, l) => `<button class="pill-btn ${s.type === v ? "active" : ""}" data-action="setSched" data-val="${v}">${icon(ic)} ${l}</button>`;
    let fields = "";
    if (s.type === "once") fields = `<div class="field" style="max-width:320px"><label class="lbl">Run at</label><input class="input" type="datetime-local" data-bind="schedule.run_at" data-rerender value="${val("schedule.run_at")}"></div>`;
    if (s.type === "interval") fields = `<div class="row-gap" style="max-width:420px"><div class="field" style="flex:1"><label class="lbl">Every</label><input class="input" type="number" min="1" data-bind="schedule.every" data-rerender value="${val("schedule.every")}"></div>
      <div class="field" style="flex:1"><label class="lbl">Unit</label><select class="input" data-bind="schedule.unit" data-rerender>${["minutes", "hours", "days"].map(u => `<option ${s.unit === u ? "selected" : ""}>${u}</option>`).join("")}</select></div></div>`;
    const timeF = `<div class="field" style="max-width:200px"><label class="lbl">Time</label><input class="input" type="time" data-bind="schedule.time" data-rerender value="${val("schedule.time")}"></div>`;
    if (s.type === "daily") fields = timeF;
    if (s.type === "weekly") fields = `<div class="field"><label class="lbl">Days of week</label><div class="days">${DAYS.map(([k, l]) => `<div class="day ${s.days.includes(k) ? "on" : ""}" data-action="toggleDay" data-val="${k}">${l}</div>`).join("")}</div></div>${timeF}`;
    if (s.type === "monthly") fields = `<div class="row-gap" style="max-width:420px"><div class="field" style="flex:1"><label class="lbl">Day of month</label><select class="input" data-bind="schedule.day" data-rerender>${[...Array(28)].map((_, i) => `<option ${Number(s.day) === i + 1 ? "selected" : ""}>${i + 1}</option>`).join("")}</select></div><div style="flex:1">${timeF}</div></div>`;

    const src = d.job_type === "files" ? d.source_path : `${ENGINES[d.db_type]?.label} · ${d.db_host}`;
    const rv = (k, v) => `<div class="review-item"><div class="k">${k}</div><div class="v">${esc(v) || "—"}</div></div>`;
    return `<h2>Schedule</h2><p class="muted">Decide when this backup should run automatically.</p>
      <div class="pills" style="margin-bottom:20px">
        ${opt("manual", "hand", "Manual")}${opt("once", "zap", "One time")}${opt("interval", "repeat", "Interval")}
        ${opt("daily", "clock", "Daily")}${opt("weekly", "calendar", "Weekly")}${opt("monthly", "calendar", "Monthly")}
      </div>
      ${fields}
      <div class="sched-preview"><div class="type-ico">${icon("calendar")}</div><div><b id="schedSummary">${esc(schedText(s))}</b>
        <div class="small muted">${s.type === "manual" ? "Run it any time from the Jobs page with “Run now”." : "Runs automatically while Apex is running."}</div></div>
        <div style="margin-left:auto" class="row-gap"><span class="small muted">Enabled</span><label class="switch"><input type="checkbox" data-bind="enabled" ${d.enabled ? "checked" : ""}><span class="slider"></span></label></div>
      </div>
      <h3 style="margin:26px 0 0;font-size:14px">Review</h3>
      <div class="review">
        ${rv("Job name", d.name)}${rv("Type", d.job_type === "files" ? "Folder / Network path" : "Database tables")}
        ${rv("Source", src)}${rv("Destination", d.dest_path)}
        ${d.job_type === "database" ? rv("Databases", `${d.db_names.length} — ${d.db_names.slice(0, 6).join(", ")}${d.db_names.length > 6 ? "…" : ""}`) + rv("Backup format", d.db_type === "mssql" ? "Full .bak (copy-only) in ZIP" : d.db_type === "postgres" ? (d.export_format === "plain" ? "pg_dump plain SQL (.sql)" : "pg_dump compressed (.backup)") : "mysqldump full backup") : ""}
        ${d.job_type === "database" && d.agent_jobs && SERVER_JOBS[d.db_type] ? rv(SERVER_JOBS[d.db_type].title, `All of them, new ones included automatically (folder ${SERVER_JOBS[d.db_type].folder})`) : ""}
        ${d.job_type === "files" ? rv("Backup type", FILES_MODES[d.files_mode || "full"][0]) : ""}
        ${d.job_type === "files" && d.files_mode === "update" ? rv("Copies", "One copy, updated each run")
          : rv("Compression", d.job_type === "database" ? (d.compress ? "One ZIP, not compressed (full size)" : "None: plain files in a folder") : d.compress ? "ZIP" : "None") + (d.job_type === "files" && d.files_mode === "chain"
            ? rv("Number of copies", Number(d.retention) ? `${d.retention} incremental copies, then a new full copy` : "Incremental copies only, no new full copy")
            : rv("Retention", Number(d.retention) ? `Keep last ${d.retention}` : "Keep all"))}
      </div>`;
  }

  function validateStep(i) {
    const d = W.data;
    if (i === 0) {
      if (!d.name.trim()) return "Please enter a job name";
      if (!d.job_type) return "Please choose a backup type";
    }
    if (i === 1) {
      if (d.job_type === "files" && !d.source_path.trim()) return "Please choose a source folder or network path";
      if (d.job_type === "database") {
        if (!d.db_type) return "Please choose a database engine";
        if (!d.db_host.trim()) return "Please enter the database server IP address";
        if (d.db_type === "mssql" && d.db_auth !== "windows" && !d.db_user.trim()) return "Please enter the SQL Server login name";
        if (!d.db_names.length && !(d.agent_jobs && SERVER_JOBS[d.db_type]))
          return "Connect and select at least one database" + (SERVER_JOBS[d.db_type] ? `, or turn on “Also back up all ${SERVER_JOBS[d.db_type].title}”` : "");
      }
    }
    if (i === 2 && !d.dest_path.trim()) return "Please choose a destination path";
    if (i === 3) {
      const s = d.schedule;
      if (s.type === "weekly" && !s.days.length) return "Pick at least one day of the week";
      if (s.type === "once" && (!s.run_at || new Date(s.run_at) <= new Date())) return "Choose a future date and time";
      if (["daily", "weekly", "monthly"].includes(s.type) && !s.time) return "Choose a time";
    }
    return null;
  }

  function dbPayload() {
    const d = W.data;
    return { db_type: d.db_type, db_host: d.db_host.trim(), db_port: d.db_port, db_user: d.db_user, db_pass: d.db_pass, db_auth: d.db_auth, include_system: W.includeSystem, job_id: W.editId };
  }

  async function dbConnect() {
    if (!W.data.db_host.trim()) return toast("Enter the database server IP address", "error");
    if (W.data.db_type === "mssql" && W.data.db_auth !== "windows" && !W.data.db_user.trim()) return toast("Enter the SQL Server login name (e.g. sa)", "error");
    W.loading = true; W.connStatus = null; renderWizard();
    try {
      const r = await api("/api/db/connect", { method: "POST", body: dbPayload() });
      W.databases = r.databases; W.server = r.server || {};
      const names = new Set(r.databases.map(x => x.name));
      W.data.db_names = W.data.db_names.filter(n => names.has(n));
      W.connStatus = { ok: true, msg: `Connected to ${ENGINES[W.data.db_type].label} at ${W.data.db_host}${W.server.version ? " (v" + W.server.version + ")" : ""} — ${r.databases.length} database(s) found` };
    } catch (e) {
      W.connStatus = { ok: false, msg: e.message }; W.databases = [];
    }
    W.loading = false; renderWizard();
  }

  async function saveJob() {
    for (let i = 0; i < 4; i++) {
      const p = validateStep(i);
      if (p) { W.step = i; renderWizard(); return toast(p, "error"); }
    }
    const d = { ...W.data };
    if (d.job_type === "files") Object.assign(d, { db_auth: "sql", db_type: "", db_host: "", db_port: "", db_user: "", db_pass: "", db_name: "", db_names: [], server_path: "", agent_jobs: false });
    else Object.assign(d, d.db_type === "mssql" ? { source_path: "" }  // source_user/pass = login for the SQL backup folder
      : { source_path: "", source_user: "", source_pass: "" });
    try {
      const j = await api(W.editId ? `/api/jobs/${W.editId}` : "/api/jobs", { method: W.editId ? "PUT" : "POST", body: d });
      toast(`Job “${j.name}” ${W.editId ? "updated" : "created"}${j.next_run ? ` · next run ${rel(j.next_run)}` : ""}`, "success");
      await loadAll();
      location.hash = "#jobs";
    } catch (e) { toast(e.message, "error"); }
  }

  // ---------------------------------------------------------- folder browse
  let browseTarget = null, browseCur = "";
  async function loadBrowse(path) {
    const list = $("#browseList");
    list.innerHTML = `<div class="empty"><span class="spinner"></span></div>`;
    try {
      const r = await api(`/api/browse?path=${encodeURIComponent(path || "")}`);
      browseCur = r.path; $("#browsePath").value = r.path;
      $("#browseUp").disabled = r.parent === null;
      $("#browseUp").dataset.parent = r.parent ?? "";
      list.innerHTML = r.folders.length
        ? r.folders.map(f => `<div class="folder" data-path="${esc(f.path)}">${icon(r.path ? "folder" : "hdd")}<span>${esc(f.name)}</span></div>`).join("")
        : `<div class="empty small">No sub-folders here</div>`;
      return true;
    } catch (e) {
      list.innerHTML = `<div class="empty small" style="color:#fca5a5">${esc(e.message)}</div>`;
      return false;
    }
  }
  function openBrowse(target) {
    browseTarget = target; openModal("browseModal");
    loadBrowse(W.data[target] || "").then(ok => { if (!ok) loadBrowse(""); });
  }

  // ----------------------------------------------------------------- modals
  function openModal(id) { $("#" + id).classList.add("open"); }
  function closeModal(id) { $("#" + id).classList.remove("open"); }
  function confirmBox(title, text, okLabel = "Delete") {
    return new Promise(resolve => {
      $("#confirmTitle").textContent = title; $("#confirmText").textContent = text; $("#confirmOk").textContent = okLabel;
      openModal("confirmModal");
      const done = v => { closeModal("confirmModal"); $("#confirmOk").onclick = null; resolve(v); };
      $("#confirmOk").onclick = () => done(true);
      $$("#confirmModal [data-close]").forEach(b => (b.onclick = () => done(false)));
    });
  }

  // ----------------------------------------------------------------- events
  document.addEventListener("click", async e => {
    const closeBtn = e.target.closest("[data-close]");
    if (closeBtn && !closeBtn.closest("#confirmModal")) return closeModal(closeBtn.closest(".modal").id);
    if (e.target.classList.contains("modal") && e.target.id !== "confirmModal") return closeModal(e.target.id);

    const folder = e.target.closest(".folder");
    if (folder) return loadBrowse(folder.dataset.path);

    const nav = e.target.closest("[data-nav]");
    if (nav) { location.hash = "#" + nav.dataset.nav; return; }

    const el = e.target.closest("[data-action]");
    if (!el) return;
    const a = el.dataset.action, id = Number(el.dataset.id);
    const d = W?.data;

    switch (a) {
      case "runDetail": return showRun(id);
      case "addUser": case "editUser": case "deleteUser": case "userReset": return userAction(a, id);
      case "jobFilter": S.jobFilter = el.dataset.val; return render(false);
      case "histFilter": S.histFilter = el.dataset.val; return render(false);
      case "runJob":
        try { await api(`/api/jobs/${id}/run`, { method: "POST" }); toast("Backup started", "info"); await refresh(); }
        catch (err) { toast(err.message, "error"); }
        return;
      case "stopJob": {
        const j = S.jobs.find(x => x.id === id);
        if (!(await confirmBox("Stop this backup?", `“${j?.name}” will stop now and the partly written backup is deleted. Its schedule stays on.`, "Stop backup"))) return;
        try { await api(`/api/jobs/${id}/stop`, { method: "POST" }); toast("Stopping backup…", "info"); await refresh(); }
        catch (err) { toast(err.message, "error"); }
        return;
      }
      case "stopAll": {
        const n = S.jobs.filter(j => j.running && !j.stopping).length;
        if (!(await confirmBox(`Stop all running backups (${n})?`, "Every running backup you can see stops now and its partly written backup is deleted. Schedules stay on.", "Stop all"))) return;
        try { const r = await api("/api/jobs/stop-all", { method: "POST" }); toast(`Stopping ${r.stopped} backup(s)…`, "info"); await refresh(); }
        catch (err) { toast(err.message, "error"); }
        return;
      }
      case "toggleJob":
        try { const j = await api(`/api/jobs/${id}/toggle`, { method: "POST" }); toast(`${j.name} ${j.enabled ? "enabled" : "paused"}`, "success"); await refresh(); }
        catch (err) { toast(err.message, "error"); }
        return;
      case "deleteJob": {
        const j = S.jobs.find(x => x.id === id);
        if (await confirmBox("Delete backup job?", `“${j?.name}” and its schedule will be removed. Existing backup files are not deleted.`)) {
          try { await api(`/api/jobs/${id}`, { method: "DELETE" }); toast("Job deleted", "success"); await refresh(); }
          catch (err) { toast(err.message, "error"); }
        }
        return;
      }
      case "clearHistory":
        if (await confirmBox("Clear run history?", "All completed run records will be removed. Backup files stay on disk.", "Clear")) {
          await api("/api/runs", { method: "DELETE" }); toast("History cleared", "success"); await refresh();
        }
        return;
      // wizard
      case "gotoStep": {
        const t = Number(el.dataset.step);
        if (t > W.step) for (let i = W.step; i < t; i++) { const p = validateStep(i); if (p) return toast(p, "error"); }
        W.step = t; return renderWizard();
      }
      case "nextStep": { const p = validateStep(W.step); if (p) return toast(p, "error"); W.step++; return renderWizard(); }
      case "prevStep": W.step--; return renderWizard();
      case "saveJob": return saveJob();
      case "setType": d.job_type = el.dataset.val; return renderWizard();
      case "setFilesMode": d.files_mode = el.dataset.val; return renderWizard();
      case "setEngine": {
        const k = el.dataset.val;
        if (d.db_type !== k) {
          const ports = Object.values(ENGINES).map(x => String(x.port));
          if (!d.db_port || ports.includes(String(d.db_port))) d.db_port = ENGINES[k].port;
          d.db_type = k; W.databases = []; W.server = null; d.db_names = []; W.connStatus = null;
        }
        return renderWizard();
      }
      case "dbConnect": return dbConnect();
      case "setAuth": d.db_auth = el.dataset.val; W.connStatus = null; return renderWizard();
      case "toggleDb": {
        const n = el.dataset.name, i = d.db_names.indexOf(n);
        i >= 0 ? d.db_names.splice(i, 1) : d.db_names.push(n);
        return renderWizard();
      }
      case "toggleAllDbs": {
        const vis = W.databases.filter(x => !W.dbSearch || x.name.toLowerCase().includes(W.dbSearch.toLowerCase())).map(x => x.name);
        const set = new Set(d.db_names);
        el.checked ? vis.forEach(n => set.add(n)) : vis.forEach(n => set.delete(n));
        d.db_names = [...set]; return renderWizard();
      }
      case "toggleSystemDbs": W.includeSystem = el.checked; return dbConnect();
      case "browse": return openBrowse(el.dataset.target);
      case "setSched": d.schedule.type = el.dataset.val; return renderWizard();
      case "setPgFormat": d.export_format = el.dataset.val; return renderWizard();
      case "toggleDay": {
        const k = el.dataset.val, days = d.schedule.days, i = days.indexOf(k);
        i >= 0 ? days.splice(i, 1) : days.push(k);
        d.schedule.days = DAYS.map(x => x[0]).filter(x => days.includes(x));
        return renderWizard();
      }
    }
  });

  document.addEventListener("input", e => {
    const t = e.target;
    if (t.id === "jobSearch") {
      S.jobSearch = t.value; const pos = t.selectionStart; render(false);
      const n = $("#jobSearch"); n.focus(); n.setSelectionRange(pos, pos); return;
    }
    if (t.id === "dbSearch") {
      W.dbSearch = t.value; const pos = t.selectionStart; renderWizard();
      const n = $("#dbSearch"); n.focus(); n.setSelectionRange(pos, pos); return;
    }
    if (t.dataset.bind && W) {
      const path = t.dataset.bind.split("."); let o = W.data;
      while (path.length > 1) o = o[path.shift()];
      o[path[0]] = t.type === "checkbox" ? t.checked : t.value;
      if (t.dataset.rerender !== undefined) { const s = $("#schedSummary"); if (s) s.textContent = schedText(W.data.schedule); }
    }
  });


  // folder browser controls
  $("#browseGo").onclick = () => loadBrowse($("#browsePath").value.trim());
  $("#browsePath").addEventListener("keydown", e => { if (e.key === "Enter") loadBrowse(e.target.value.trim()); });
  $("#browseUp").onclick = e => loadBrowse(e.currentTarget.dataset.parent || "");
  $("#browseSelect").onclick = () => {
    const p = $("#browsePath").value.trim() || browseCur;
    if (!p) return toast("Open a drive or folder first", "error");
    W.data[browseTarget] = p; closeModal("browseModal"); renderWizard();
  };
  $("#mkdirBtn").onclick = async () => {
    const name = $("#newFolderName").value.trim();
    if (!browseCur) return toast("Open a drive or folder first", "error");
    try { const r = await api("/api/browse/mkdir", { method: "POST", body: { path: browseCur, name } }); $("#newFolderName").value = ""; toast("Folder created", "success"); loadBrowse(r.path); }
    catch (err) { toast(err.message, "error"); }
  };
  document.addEventListener("keydown", e => { if (e.key === "Escape") $$(".modal.open").forEach(m => m.id !== "confirmModal" && m.classList.remove("open")); });

  // ------------------------------------------------------------- lifecycle
  async function refresh() {
    try { await loadAll(); } catch (e) { return; }
    if (route() === "users" && isAdmin() && !document.querySelector(".modal.open")) {
      // new sign-ups appear on the Users page without reloading
      try {
        const r = await api("/api/users");
        if (JSON.stringify(r.users) !== U.sig) {
          const known = new Set(U.users.map(u => u.id));
          const added = r.users.filter(u => !known.has(u.id));
          await loadUsersView();
          added.forEach(u => toast(`${u.username} just created an account`, "success"));
        }
      } catch (e) { /* ignore */ }
    }
    if (!W && ![...ADMIN_ROUTES, "alerts"].includes(route().split("/")[0])) render(false);  // form pages: no auto-redraw
  }
  window.addEventListener("hashchange", () => render(true));
  setInterval(() => { if (!W && !document.querySelector(".modal.open") && document.activeElement?.id !== "jobSearch") refresh(); }, 4000);

  // ------------------------------------------------------------------ users
  const ADMIN_ROUTES = ["users", "mail", "share"];
  const isAdmin = () => S.me?.role === "admin";
  const U = { users: [], mailOk: false, editId: null, role: "operator", pwMode: "self" };

  function adminOnly() {
    return `<div class="card">${emptyState("lock", "Administrators only", "Ask an administrator if you need access to this page.")}</div>`;
  }

  async function loadUsersView() {
    const view = $("#view");
    if (!isAdmin()) { view.innerHTML = adminOnly(); return hydrateIcons(view); }
    try {
      const [r, su] = await Promise.all([api("/api/users"), api("/api/settings/signup")]);
      U.users = r.users; U.mailOk = r.mail_configured; U.signup = su.enabled;
    } catch (e) { toast(e.message, "error"); }
    if (route() !== "users") return;
    U.newIds = (S.team?.new_users || []).map(u => u.id);
    U.sig = JSON.stringify(U.users);
    view.innerHTML = viewUsers();
    hydrateIcons(view);
    if (U.newIds.length) api("/api/users/seen", { method: "POST" }).then(loadAll).catch(() => {});
  }

  function viewUsers() {
    const meId = S.me?.id;
    return `<div class="fade-in">
      ${U.mailOk ? "" : `<div class="banner">${icon("alert")}<div>Mail is not set up, so password-reset emails can't be sent yet.
        <a href="#mail">Set up mail</a> to enable "Forgot password" and email links.</div></div>`}
      <div class="toolbar"><div class="muted">${U.users.length} user${U.users.length === 1 ? "" : "s"}</div>
        <label class="signup-toggle" title="When on, anyone who installs Apex can create their own account with their employee number. These accounts are always Operators; only an administrator can make someone an Administrator.">
          <span class="switch"><input type="checkbox" id="signupToggle" ${U.signup ? "checked" : ""}><span class="slider"></span></span>
          Employees can create their own account <span class="muted">(as Operator)</span></label>
        <div style="flex:1"></div>
        <button class="btn btn-primary" data-action="addUser">${icon("plus")} Add User</button></div>
      ${joinedCard()}
      <div class="card"><div class="table-wrap" style="padding-top:12px"><table class="table">
        <thead><tr><th>Employee number</th><th>Email</th><th>Role</th><th>Last sign-in</th><th>Created</th><th></th></tr></thead><tbody>
        ${U.users.map(u => `<tr class="static">
          <td><div class="job-cell"><span class="u-avatar ${u.role === "admin" ? "" : "op"}">${esc(u.username[0].toUpperCase())}</span>
            <span>${esc(u.username)}${u.id === meId ? '<span class="you">You</span>' : ""}${(U.newIds || []).includes(u.id) ? '<span class="pill-new">New</span>' : ""}
              <div class="small muted">${u.source === "signup" ? "Created their own account" : "Added by an admin"}</div></span></div></td>
          <td>${u.email ? esc(u.email) : '<span class="muted">—</span>'}</td>
          <td><span class="role-badge ${u.role}">${esc(u.role_label)}</span></td>
          <td>${!u.password_set ? '<span class="pill-wait">Password not set yet</span>'
                : u.last_login_at ? fmtStamp(u.last_login_at) : '<span class="muted">Never</span>'}</td>
          <td>${fmtStamp(u.created_at)}</td>
          <td class="acts">
            <button class="btn btn-ghost btn-sm" data-action="userReset" data-id="${u.id}" ${u.email && U.mailOk ? "" : "disabled"}
              title="${!u.email ? "Add an email address first" : !U.mailOk ? "Set up mail first" : "Email a password-reset link"}">${icon("mail")} Send reset link</button>
            <button class="btn btn-ghost btn-sm" data-action="editUser" data-id="${u.id}">${icon("edit")} Edit</button>
            <button class="icon-btn danger" data-action="deleteUser" data-id="${u.id}" ${u.id === meId ? "disabled" : ""} title="${u.id === meId ? "You can't delete yourself" : "Delete user"}">${icon("trash")}</button>
          </td></tr>`).join("")}
      </tbody></table></div></div>
    </div>`;
  }

  function syncUserModal() {
    $$("#uRole button").forEach(b => b.classList.toggle("active", b.dataset.role === U.role));
    $("#uRoleHint").textContent = U.role === "admin"
      ? "Full access, including users and mail settings."
      : "Can create, run, edit and schedule backup jobs. Cannot manage users or mail settings.";
    const creating = !U.editId;
    $("#uPwMode").hidden = !creating;
    $$("#uPwMode button").forEach(b => b.classList.toggle("active", b.dataset.pwmode === U.pwMode));
    const linkMode = creating && U.pwMode !== "set";
    $("#uPwWrap").hidden = linkMode;
    $("#uLinkHint").hidden = !linkMode;
    const mailWarn = U.mailOk ? "" : " Mail is not set up yet, so no email can be sent until you fill in Mail Settings.";
    $("#uLinkHint").textContent = (U.pwMode === "self"
      ? "No password is created. The employee opens Apex, enters their employee number and clicks \u201cForgot password?\u201d; "
        + "a link is emailed to the address above and they set their own password."
      : "An email with a one-time link (valid 30 minutes) is sent to the address above right now so they set their own password.")
      + mailWarn;
    $("#uPwLabel").textContent = creating ? "Password" : "New password (leave blank to keep the current one)";
  }

  function openUserModal(u) {
    U.editId = u ? u.id : null;
    U.role = u ? u.role : "operator";
    U.pwMode = "self";
    $("#userForm").reset();
    $("#userModalTitle").textContent = u ? `Edit ${u.username}` : "Add user";
    $("#userModalSub").textContent = u ? "Change email, role or password." : "Create a sign-in for someone else.";
    $("#uName").value = u ? u.username : ""; $("#uName").disabled = !!u;
    $("#uEmail").value = u ? u.email : "";
    $("#userSave").textContent = u ? "Save changes" : "Create user";
    syncUserModal();
    openModal("userModal");
    setTimeout(() => (u ? $("#uEmail") : $("#uName")).focus(), 50);
  }
  $("#uRole").onclick = e => { const b = e.target.closest("[data-role]"); if (b) { U.role = b.dataset.role; syncUserModal(); } };
  $("#uPwMode").onclick = e => { const b = e.target.closest("[data-pwmode]"); if (b) { U.pwMode = b.dataset.pwmode; syncUserModal(); } };
  $("#userForm").onsubmit = async e => {
    e.preventDefault();
    const body = { email: $("#uEmail").value.trim(), role: U.role, password: $("#uPw").value };
    const btn = $("#userSave"); btn.disabled = true;
    try {
      if (U.editId) {
        await api(`/api/users/${U.editId}`, { method: "PUT", body });
        toast("User updated", "success");
        if (U.editId === S.me?.id) await loadMe(true);
      } else {
        body.username = $("#uName").value.trim();
        body.pw_mode = U.pwMode;
        const r = await api("/api/users", { method: "POST", body });
        if (r.warning) toast(r.warning, "error");
        else toast(U.pwMode === "link" ? `User created. A set-password link was emailed to ${body.email}.`
          : U.pwMode === "self" ? `User created. ${body.username} sets a password with \u201cForgot password?\u201d on the sign-in screen.`
          : "User created", "success");
      }
      closeModal("userModal");
      loadUsersView();
    } catch (err) { toast(err.message, "error"); }
    finally { btn.disabled = false; }
  };

  async function userAction(a, id) {
    const u = U.users.find(x => x.id === id);
    if (a === "addUser") return openUserModal(null);
    if (!u) return;
    if (a === "editUser") return openUserModal(u);
    if (a === "deleteUser") {
      if (!(await confirmBox(`Delete ${u.username}?`, "They will no longer be able to sign in. Backup jobs are not affected.", "Delete"))) return;
      try { await api(`/api/users/${id}`, { method: "DELETE" }); toast("User deleted", "success"); loadUsersView(); }
      catch (err) { toast(err.message, "error"); }
    }
    if (a === "userReset") {
      if (!(await confirmBox(`Email a reset link to ${u.username}?`, `A one-time link (valid 30 minutes) will be sent to ${u.email}.`, "Send link"))) return;
      try { await api(`/api/users/${id}/send-reset`, { method: "POST" }); toast(`Reset link sent to ${u.email}`, "success"); }
      catch (err) { toast(err.message, "error"); }
    }
  }

  // ---------------------------------------------------------- mail settings
  const MAIL_PRESETS = {
    "Gmail": { smtp_host: "smtp.gmail.com", smtp_port: 587, smtp_security: "starttls" },
    "Microsoft 365": { smtp_host: "smtp.office365.com", smtp_port: 587, smtp_security: "starttls" },
    "Outlook.com": { smtp_host: "smtp-mail.outlook.com", smtp_port: 587, smtp_security: "starttls" },
    "Zoho": { smtp_host: "smtp.zoho.com", smtp_port: 465, smtp_security: "ssl" },
  };
  let M = null;

  async function loadMailView() {
    const view = $("#view");
    if (!isAdmin()) { view.innerHTML = adminOnly(); return hydrateIcons(view); }
    try { M = await api("/api/settings/mail"); } catch (e) { toast(e.message, "error"); return; }
    if (route() !== "mail") return;
    view.innerHTML = viewMail();
    hydrateIcons(view);
  }

  function viewMail() {
    const m = M, sec = v => `<button type="button" class="${m.smtp_security === v[0] ? "active" : ""}" data-sec="${v[0]}">${v[1]}</button>`;
    return `<div class="settings-grid fade-in">
      <form class="card form-card" id="mailForm" autocomplete="off">
        <h3>Outgoing mail (SMTP)</h3>
        <p class="muted">Used to email password-reset and set-password links.</p>
        <div class="presets"><span class="muted small" style="align-self:center">Quick fill:</span>
          ${Object.keys(MAIL_PRESETS).map(k => `<button type="button" class="pill-btn" data-preset="${k}">${k}</button>`).join("")}</div>
        <div class="grid-3">
          <div class="field"><label class="lbl">SMTP server <span class="req">*</span></label><input class="input" id="mHost" value="${esc(m.smtp_host)}" placeholder="smtp.company.com"></div>
          <div class="field"><label class="lbl">Port <span class="req">*</span></label><input class="input" id="mPort" type="number" min="1" max="65535" value="${esc(m.smtp_port)}"></div>
        </div>
        <div class="field"><label class="lbl">Security</label>
          <div class="seg" id="mSec">${[["starttls", "STARTTLS (587)"], ["ssl", "SSL/TLS (465)"], ["none", "None (25)"]].map(sec).join("")}</div></div>
        <div class="grid-2">
          <div class="field"><label class="lbl">SMTP username</label><input class="input" id="mUser" value="${esc(m.smtp_user)}" placeholder="usually your email address" autocomplete="off"></div>
          <div class="field"><label class="lbl">SMTP password</label><input class="input" id="mPass" type="password" autocomplete="new-password"
            placeholder="${m.has_pass ? "•••••••• (saved – leave blank to keep)" : "password or app password"}"></div>
        </div>
        <div class="grid-2">
          <div class="field"><label class="lbl">Sender email <span class="req">*</span></label><input class="input" id="mFrom" value="${esc(m.from_email)}" placeholder="backups@company.com"></div>
          <div class="field"><label class="lbl">Sender name</label><input class="input" id="mName" value="${esc(m.from_name)}"></div>
        </div>
        <div class="field"><label class="lbl">App address used in email links</label>
          <input class="input" id="mUrl" value="${esc(m.app_url)}" placeholder="${esc(location.origin)}">
          <div class="hint">The address other people open this app with, e.g. <code>http://192.168.1.20:8002</code>. Leave blank to use ${esc(location.origin)}.</div></div>
        <div class="wiz-foot" style="margin-top:6px"><span></span><button type="submit" class="btn btn-primary">${icon("check")} Save mail settings</button></div>
      </form>
      <div style="display:flex;flex-direction:column;gap:22px">
        <div class="card form-card">
          <div class="mail-status"><span class="dot ${m.configured ? "live" : "warn"}"></span>${m.configured ? "Mail is set up" : "Mail is not set up yet"}</div>
          <label class="lbl">Send a test email to</label>
          <div class="input-group"><input class="input" id="mTestTo" placeholder="you@company.com" value="${esc(S.me?.email || "")}">
            <button class="btn btn-ghost" id="mTestBtn" ${m.configured ? "" : "disabled"}>${icon("mail")} Send test</button></div>
          <div class="hint">Save your settings first, then send a test.</div>
        </div>
        <div class="card form-card side-note"><b>Using Gmail or Microsoft 365?</b>
          <ol><li>Turn on 2-step verification for the mailbox.</li>
          <li>Create an <b>app password</b> and paste it as the SMTP password.</li>
          <li>Use the mailbox address as both SMTP username and sender email.</li></ol></div>
      </div>
    </div>`;
  }

  document.addEventListener("click", e => {
    const p = e.target.closest("[data-preset]");
    if (p && M) {
      const v = MAIL_PRESETS[p.dataset.preset];
      $("#mHost").value = v.smtp_host; $("#mPort").value = v.smtp_port; M.smtp_security = v.smtp_security;
      $$("#mSec button").forEach(b => b.classList.toggle("active", b.dataset.sec === v.smtp_security));
      return;
    }
    const s = e.target.closest("#mSec [data-sec]");
    if (s && M) { M.smtp_security = s.dataset.sec; $$("#mSec button").forEach(b => b.classList.toggle("active", b === s)); }
  });
  document.addEventListener("submit", async e => {
    if (e.target.id !== "mailForm") return;
    e.preventDefault();
    const body = { smtp_host: $("#mHost").value.trim(), smtp_port: $("#mPort").value, smtp_security: M.smtp_security,
      smtp_user: $("#mUser").value.trim(), smtp_pass: $("#mPass").value, from_email: $("#mFrom").value.trim(),
      from_name: $("#mName").value.trim(), app_url: $("#mUrl").value.trim() };
    try { M = await api("/api/settings/mail", { method: "PUT", body }); toast("Mail settings saved", "success"); $("#view").innerHTML = viewMail(); hydrateIcons($("#view")); }
    catch (err) { toast(err.message, "error"); }
  });
  document.addEventListener("click", async e => {
    if (!e.target.closest("#mTestBtn")) return;
    const btn = $("#mTestBtn"), to = $("#mTestTo").value.trim();
    btn.disabled = true; btn.innerHTML = `<span class="spinner"></span> Sending…`;
    try { await api("/api/settings/mail/test", { method: "POST", body: { to } }); toast(`Test email sent to ${to}`, "success"); }
    catch (err) { toast(err.message, "error"); }
    finally { btn.disabled = false; btn.innerHTML = `${icon("mail")} Send test`; }
  });

  // ---------------------------------------------------------- alert emails
  let AL = null;
  async function loadAlertsView() {
    try { AL = await api("/api/alerts"); } catch (e) { toast(e.message, "error"); return; }
    if (route() !== "alerts") return;
    $("#view").innerHTML = viewAlerts(); hydrateIcons($("#view"));
  }

  function viewAlerts() {
    const a = AL, opt = (v, l) => `<button type="button" class="${a.alert_on === v ? "active" : ""}" data-alert="${v}">${l}</button>`;
    const scope = (v, l) => `<button type="button" class="${a.alert_scope === v ? "active" : ""}" data-ascope="${v}">${l}</button>`;
    return `<div class="settings-grid fade-in">
      <form class="card form-card" id="alertForm" autocomplete="off">
        <h3>Backup alert emails</h3>
        <p class="muted">Apex emails you after each backup run with the server name, Linux or Windows, database type,
          database names, data and backup sizes, date and time, and whether it completed or failed.</p>
        ${a.mail_configured ? "" : `<div class="conn-status bad" style="margin-bottom:16px">${icon("xCircle")}<span>Email is not set up yet, so no alerts can be sent. ${a.is_admin ? "Fill in <a href='#mail'>Mail Settings</a> first." : "Ask your Apex administrator to fill in Mail Settings."}</span></div>`}
        <div class="field"><label class="lbl">Send me an email</label>
          <div class="seg" id="alertMode">${opt("all", "When a backup completes or fails")}${opt("fail", "Only when it fails")}${opt("off", "Never")}</div></div>
        <div class="field"><label class="lbl">Send alerts to</label>
          <input class="input" id="alertEmail" value="${esc(a.alert_email)}" placeholder="${esc(a.account_email || "you@company.com")}">
          <div class="hint">${a.account_email ? `Leave blank to use your account email (<b>${esc(a.account_email)}</b>).` : "Your account has no email address, so enter one here."}
            To send to several people, separate the addresses with commas.</div></div>
        ${a.is_admin ? `<div class="field"><label class="lbl">Jobs to alert me about</label>
          <div class="seg" id="alertScope">${scope("mine", "Jobs made by administrators")}${scope("all", "Every user's jobs")}</div>
          <div class="hint">Team members always get alerts for their own jobs.</div></div>` : `<div class="hint" style="margin:-4px 0 14px">You get alerts for the backup jobs you created.</div>`}
        <div class="wiz-foot" style="margin-top:6px"><span></span><button type="submit" class="btn btn-primary">${icon("check")} Save alert settings</button></div>
      </form>
      <div style="display:flex;flex-direction:column;gap:22px">
        <div class="card form-card">
          <div class="mail-status"><span class="dot ${a.alert_on !== "off" && a.mail_configured ? "live" : "warn"}"></span>${a.alert_on === "off" ? "Alerts are off" : a.mail_configured ? "Alerts are on" : "Alerts are on, but email is not set up"}</div>
          <p class="small muted" style="margin:10px 0 14px">Send yourself a sample alert to see what it looks like. Save your settings first.</p>
          <button class="btn btn-ghost" id="alertTestBtn" ${a.mail_configured ? "" : "disabled"}>${icon("mail")} Send test alert</button>
        </div>
        <div class="card form-card side-note"><b>What the alert email shows</b>
          <ol><li>Backup server name and IP address</li><li>Server OS: Linux or Windows</li><li>Database type and version</li>
          <li>Each database with its data size and backup file size</li><li>Backup date, start and finish time</li>
          <li>Completed or failed, with the error message</li></ol></div>
      </div>
    </div>`;
  }

  document.addEventListener("click", async e => {
    const m = e.target.closest("#alertMode [data-alert]");
    if (m && AL) { AL.alert_on = m.dataset.alert; $$("#alertMode button").forEach(b => b.classList.toggle("active", b === m)); return; }
    const sc = e.target.closest("#alertScope [data-ascope]");
    if (sc && AL) { AL.alert_scope = sc.dataset.ascope; $$("#alertScope button").forEach(b => b.classList.toggle("active", b === sc)); return; }
    if (!e.target.closest("#alertTestBtn")) return;
    const btn = $("#alertTestBtn"); btn.disabled = true; btn.innerHTML = `<span class="spinner"></span> Sending…`;
    try { const r = await api("/api/alerts/test", { method: "POST" }); toast(`Test alert sent to ${r.to.join(", ")}`, "success"); }
    catch (err) { toast(err.message, "error"); }
    finally { btn.disabled = false; btn.innerHTML = `${icon("mail")} Send test alert`; }
  });
  document.addEventListener("submit", async e => {
    if (e.target.id !== "alertForm") return;
    e.preventDefault();
    const body = { alert_on: AL.alert_on, alert_scope: AL.alert_scope, alert_email: $("#alertEmail").value.trim() };
    try { AL = await api("/api/alerts", { method: "PUT", body }); toast("Alert settings saved", "success"); $("#view").innerHTML = viewAlerts(); hydrateIcons($("#view")); }
    catch (err) { toast(err.message, "error"); }
  });

  // ------------------------------------------------------------- account
  async function loadMe(silent = false) {
    try {
      const me = await api("/api/auth/me");
      S.me = me;
      $("#userName").textContent = me.username;
      $("#userRole").textContent = me.role_label;
      $("#userInitial").textContent = (me.username[0] || "?").toUpperCase();
      $$("[data-admin]").forEach(el => (el.hidden = me.role !== "admin"));
      if (ADMIN_ROUTES.includes(route().split("/")[0])) render(false);
      if (me.role === "admin") {
        try { S.team = await api("/api/users/team"); } catch { S.team = null; }
        updateChrome();
        if (route() === "dashboard" && !W) render(false);
      }
      if (me.default_password && !silent) toast("You are using the default admin password. Click your name at the top right, then Change password.", "error");
    } catch (e) { /* redirected by api() if signed out */ }
  }
  $("#logoutBtn").onclick = async () => {
    if (!(await confirmBox("Sign out?", "You will need to sign in again to manage backups. Scheduled jobs keep running.", "Sign out"))) return;
    try { await api("/api/auth/logout", { method: "POST" }); } catch (e) { /* ignore */ }
    location.replace("/login");
  };
  $("#pwBtn").onclick = () => { $("#pwForm").reset(); openModal("pwModal"); setTimeout(() => $("#pwCurrent").focus(), 50); };
  // top-bar dropdowns
  const menus = { bellBtn: "notifMenu", userChip: "userMenu" };
  Object.entries(menus).forEach(([btn, menu]) => ($("#" + btn).onclick = e => {
    e.stopPropagation();
    const open = !$("#" + menu).classList.contains("open");
    $$(".dropdown.open").forEach(d => d.classList.remove("open"));
    $("#" + menu).classList.toggle("open", open);
  }));
  const closeMenus = () => $$(".dropdown.open").forEach(d => d.classList.remove("open"));
  document.addEventListener("click", e => { if (!e.target.closest("#bellBtn, #userChip")) closeMenus(); }, true);
  document.addEventListener("keydown", e => { if (e.key === "Escape") closeMenus(); });
  window.addEventListener("hashchange", closeMenus);
  $("#pwForm").onsubmit = async e => {
    e.preventDefault();
    const current = $("#pwCurrent").value, nw = $("#pwNew").value;
    if (nw !== $("#pwConfirm").value) return toast("New passwords do not match", "error");
    try {
      await api("/api/auth/password", { method: "POST", body: { current, new: nw } });
      closeModal("pwModal"); toast("Password updated", "success");
    } catch (err) { toast(err.message, "error"); }
  };

  document.addEventListener("change", async e => {
    if (e.target.id !== "signupToggle") return;
    try {
      const r = await api("/api/settings/signup", { method: "PUT", body: { enabled: e.target.checked } });
      U.signup = r.enabled;
      toast(r.enabled ? "Employees can now create their own Operator account from the sign-in screen."
                      : "Self sign-up is off. Only administrators can add users.", "success");
    } catch (err) { e.target.checked = !e.target.checked; toast(err.message, "error"); }
  });

  // ---------------------------------------------------------------- updates
  // The UI is served by the Apex server, so a reload shows any change made there. On a team member's PC
  // the desktop app itself is also updated from the server when the server runs a newer version.
  const UPD = { ui: null, info: null };
  const verNum = v => String(v || "0").split(".").map(n => parseInt(n, 10) || 0);
  const newer = (a, b) => { const x = verNum(a), y = verNum(b); for (let i = 0; i < 3; i++) { if ((x[i] || 0) !== (y[i] || 0)) return (x[i] || 0) > (y[i] || 0); } return false; };
  async function desktopInfo() {
    if (UPD.checked) return UPD.info;
    UPD.checked = true;
    for (let i = 0; i < 20 && !(window.pywebview && window.pywebview.api && window.pywebview.api.info); i++) await new Promise(r => setTimeout(r, 100));
    try { UPD.info = window.pywebview?.api?.info ? await window.pywebview.api.info() : null; } catch { UPD.info = null; }
    return UPD.info;
  }
  async function checkUpdate() {
    const v = await fetch("/api/version", { cache: "no-store" }).then(r => r.json());
    if (UPD.ui === null) UPD.ui = v.ui;
    const local = await desktopInfo();
    const app = !!(local && local.mode === "client" && v.setup_available && newer(v.version, local.version));
    const ui = v.ui !== UPD.ui;
    $("#updateDot").hidden = !(app || ui);
    $("#updateBtn").title = app ? `Apex ${v.version} is available (this PC has ${local.version}). Click to update.`
      : ui ? "The Apex screens were updated on the server. Click to load the new version."
      : `Apex ${v.version}${local ? "" : ""}: up to date`;
    return { v, local, app, ui };
  }
  $("#updateBtn").onclick = async () => {
    const btn = $("#updateBtn"); btn.classList.add("spinning");
    try {
      const { v, local, app, ui } = await checkUpdate();
      if (app) {
        const ok = await confirmBox("Update Apex on this PC?",
          `Version ${v.version} is available (you have ${local.version}). Apex will close, install the update and reopen by itself in about half a minute.`, "Update now");
        if (!ok) return;
        toast("Downloading the update…", "info");
        const r = await window.pywebview.api.update();
        if (r && r.error) return toast(r.error, "error");
        toast("Installing the update… Apex will close and reopen by itself.", "info");
        for (let i = 0; i < 120; i++) {           // up to 4 minutes; normally Apex is closed by then
          await new Promise(res => setTimeout(res, 2000));
          const st = await window.pywebview.api.update_status();
          if (st.done) return location.reload();
          if (st.blocked) {
            if (await confirmBox("Update could not be installed", st.error, "Download")) await window.pywebview.api.download();
            return;
          }
        }
        return;
      }
      toast(ui ? "Loading the latest version…" : `You're up to date (Apex ${v.version}). Refreshing…`, "success");
      setTimeout(() => location.reload(), 600);
    } catch (err) { toast("Could not check for updates: " + err.message, "error"); }
    finally { btn.classList.remove("spinning"); }
  };
  setInterval(() => checkUpdate().catch(() => {}), 5 * 60 * 1000);
  setTimeout(() => checkUpdate().catch(() => {}), 1500);

  // copy address / show installer file (server desktop window)
  document.addEventListener("click", async e => {
    const c = e.target.closest("[data-action=copyAddr]"); if (c) return copyText(c.dataset.url);
    const r = e.target.closest("[data-action=revealSetup]"); if (r && window.pywebview?.api?.reveal_setup) {
      const res = await window.pywebview.api.reveal_setup(); if (res?.error) toast(res.error, "error");
    }
  });
  const showReveal = async () => { const i = await desktopInfo(); $$("[data-action=revealSetup]").forEach(b => (b.hidden = !(i && i.mode === "server"))); };
  new MutationObserver(() => { if (document.querySelector("[data-action=revealSetup][hidden]")) showReveal(); })
    .observe(document.body, { childList: true, subtree: true });

  hydrateIcons();
  loadMe();
  loadAll().then(() => render(true)).catch(e => toast("Cannot reach server: " + e.message, "error"));
})();
