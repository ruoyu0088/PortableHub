/* ==========================================================================
   PortableHub Frontend Controller
   ========================================================================== */

const STATE = {
  apps: [],
  categories: [],
  launcherActions: [],
  stats: {},
  settings: { theme: "cyber", language: "zh", has_github_token: false, has_doublecmd: false },
  lang: localStorage.getItem("ph_lang") || "zh",
  category: "all",
  status: "all",
  sort: "default",
  search: "",
  viewMode: localStorage.getItem("ph_view") || "grid",
  activeDetailFolder: null,
  activeGalleryIdx: 0,
  uploadTargetFolder: null,
  pollTimer: null,
  editLang: "zh",
  editI18nDraft: null,
};
window.STATE = STATE;

const CAT_MAP = {};

// ---------- Helpers ----------
function esc(str) {
  if (str === null || str === undefined) return "";
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function getAllScreenshots(app) {
  const local = Array.isArray(app.local_screenshots) ? app.local_screenshots : [];
  const remote = Array.isArray(app.remote_screenshots) ? app.remote_screenshots : [];
  const combined = [...local];
  for (const r of remote) {
    if (r && !combined.includes(r)) combined.push(r);
  }
  return combined;
}

function formatDate(ts) {
  if (!ts) return t("never");
  const d = new Date(ts * 1000);
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")} ${String(d.getHours()).padStart(2, "0")}:${String(d.getMinutes()).padStart(2, "0")}`;
}

function setLanguage(lang, persist = true) {
  if (!SUPPORTED_LANGS.includes(lang)) lang = "zh";
  STATE.lang = lang;
  localStorage.setItem("ph_lang", lang);
  applyStaticI18n();
  renderCategories();
  renderApps();
  if (STATE.activeDetailFolder) {
    const cur = STATE.apps.find((a) => a.folder === STATE.activeDetailFolder);
    if (cur) renderDetailModal(cur);
  }
  const launcherOpen = !document.getElementById("launcherOverlay")?.classList.contains("hidden");
  if (launcherOpen) {
    const input = document.getElementById("launcherInput");
    if (input) {
      input.placeholder = LAUNCHER.mode === "actions" ? t("launcher_ph_actions") : t("launcher_ph_apps");
    }
    if (LAUNCHER.mode === "manage") renderExistingLauncherActions();
    renderLauncherView();
  }
  if (persist) {
    showToast(t("toast_lang_switched"), "success");
    api("/api/settings", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ language: lang }),
    }).catch(() => {});
  }
}

function showToast(msg, type = "info") {
  const box = document.getElementById("toastContainer");
  const el = document.createElement("div");
  el.className = `toast ${type}`;
  const icon = type === "success" ? "✓" : type === "error" ? "✕" : "✦";
  el.innerHTML = `<span style="font-weight:800">${icon}</span><span>${esc(msg)}</span>`;
  box.appendChild(el);
  setTimeout(() => {
    el.style.opacity = "0";
    el.style.transform = "translateX(20px)";
    el.style.transition = "all 0.25s ease";
    setTimeout(() => el.remove(), 260);
  }, 3400);
}

async function api(url, opts = {}) {
  const res = await fetch(url, opts);
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(data.detail || `请求失败 (${res.status})`);
  }
  return data;
}

// ---------- Init & Data Loading ----------
async function loadData(silent = false) {
  try {
    const data = await api("/api/apps");
    STATE.apps = data.apps || [];
    STATE.categories = data.categories || [];
    STATE.launcherActions = data.launcher_actions || [];
    STATE.stats = data.stats || {};
    STATE.settings = data.settings || STATE.settings;

    STATE.categories.forEach((c) => (CAT_MAP[c.id] = c));

    const savedTheme = localStorage.getItem("ph_theme") || STATE.settings.theme || "cyber";
    applyTheme(savedTheme, false);

    const savedLang = localStorage.getItem("ph_lang") || STATE.settings.language || "zh";
    STATE.lang = SUPPORTED_LANGS.includes(savedLang) ? savedLang : "zh";
    applyStaticI18n();

    renderStats();
    renderCategories();
    renderApps();

    if (STATE.activeDetailFolder) {
      const still = STATE.apps.find((a) => a.folder === STATE.activeDetailFolder);
      if (still) renderDetailModal(still);
    }

    if (data.tasks && (data.tasks.update_all?.running || data.tasks.screenshots_all?.running || data.tasks.auto_update?.running)) {
      startTaskPolling();
    }
  } catch (e) {
    if (!silent) showToast(t("toast_load_fail", { msg: e.message }), "error");
  }
}

function renderStats() {
  const s = STATE.stats;
  document.getElementById("rootPathLabel").textContent = s.apps_root || "C:\\portable_apps";
  document.getElementById("statTotal").textContent = s.total_apps ?? 0;
  document.getElementById("statUpdates").textContent = s.updates_available ?? 0;
  document.getElementById("statFavs").textContent = s.favorites ?? 0;
  document.getElementById("statDisk").textContent = s.total_size_human || "--";
}

function renderCategories() {
  const wrap = document.getElementById("categoryPills");
  const counts = STATE.stats.category_counts || {};
  wrap.innerHTML = STATE.categories
    .map((c) => {
      const cnt = counts[c.id] ?? 0;
      const active = STATE.category === c.id ? "active" : "";
      return `
        <button class="cat-pill ${active}" onclick="selectCategory('${esc(c.id)}')">
          <span class="cat-dot" style="background:${esc(c.color)}"></span>
          <span>${esc(getCatName(c))}</span>
          <span class="cat-count">${cnt}</span>
        </button>
      `;
    })
    .join("");
}

function matchesSearchQuery(a, q) {
  if (!q) return true;
  const hay = [
    a.name,
    a.folder,
    a.path,
    a.exe_rel,
    a.source_container,
    ...(a.member_exes || []),
    a.subtitle,
    a.summary,
    a.description,
    a.tech_stack,
    a.license,
    a.notes,
    ...(a.tags || []),
    getAppAllLangText(a),
  ]
    .join(" ")
    .toLowerCase();
  return hay.includes(q);
}

function sortApps(list) {
  const loc = t("locale");
  return list.sort((a, b) => {
    switch (STATE.sort) {
      case "name":
        return a.name.localeCompare(b.name, loc);
      case "updates": {
        const rank = (x) => (x.update_status === "update_available" ? 0 : x.favorite ? 1 : 2);
        return rank(a) - rank(b) || a.name.localeCompare(b.name, loc);
      }
      case "size":
        return (b.size_bytes || 0) - (a.size_bytes || 0);
      case "recent":
        return (b.mtime || 0) - (a.mtime || 0);
      case "launches":
        return (b.launch_count || 0) - (a.launch_count || 0) || a.name.localeCompare(b.name, loc);
      default:
        return (b.favorite ? 1 : 0) - (a.favorite ? 1 : 0) || a.name.localeCompare(b.name, loc);
    }
  });
}

function getFilteredApps() {
  const q = STATE.search.trim().toLowerCase();
  const hasFacetFilter = STATE.category !== "all" || STATE.status !== "all";

  let list = STATE.apps.filter((a) => {
    if (STATE.category !== "all" && a.category !== STATE.category) return false;
    if (STATE.status === "favorite" && !a.favorite) return false;
    if (STATE.status === "update_available" && a.update_status !== "update_available") return false;
    if (STATE.status === "up_to_date" && a.update_status !== "up_to_date") return false;
    if (STATE.status === "unchecked" && a.update_status !== "unchecked") return false;
    if (STATE.status === "vt_clean" && a.vt_report?.status !== "clean") return false;
    if (STATE.status === "vt_alert" && !["warning", "malicious"].includes(a.vt_report?.status)) return false;
    return matchesSearchQuery(a, q);
  });

  // If user is searching and active category/status filter hid all matches, auto-fallback to global search!
  let globalFallback = false;
  let globalMatchCount = list.length;
  if (q && hasFacetFilter) {
    const globalList = STATE.apps.filter((a) => matchesSearchQuery(a, q));
    globalMatchCount = globalList.length;
    if (list.length === 0 && globalList.length > 0) {
      list = globalList;
      globalFallback = true;
    }
  }

  return {
    list: sortApps(list),
    globalFallback,
    globalMatchCount,
    hasFacetFilter,
  };
}

function vtTitleIconHtml(app) {
  const vt = app.vt_report;
  if (!vt || !vt.status || vt.status === "local_only") {
    return `<span class="vt-title-icon vt-none" title="${esc(t("vt_none_title"))}">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/></svg>
    </span>`;
  }
  if (vt.status === "clean") {
    const tip =
      vt.total_engines > 0
        ? t("vt_clean_vt", { total: vt.total_engines })
        : t("vt_clean_local", { signer: vt.sig_status === "Valid" && vt.signer ? ` (${vt.signer})` : "" });
    return `<span class="vt-title-icon vt-ok" title="${esc(tip)}">
      <svg viewBox="0 0 24 24" fill="currentColor"><path d="M12 2 4 5v6.09c0 5.05 3.41 9.76 8 10.91 4.59-1.15 8-5.86 8-10.91V5l-8-3zm-1.2 13.4-3.3-3.3 1.4-1.4 1.9 1.9 4.5-4.5 1.4 1.4-5.9 5.9z"/></svg>
    </span>`;
  }
  if (vt.status === "warning") {
    const det = (vt.malicious || 0) + (vt.suspicious || 0);
    return `<span class="vt-title-icon vt-warn" title="${esc(t("vt_warn_title", { det, total: vt.total_engines || "?" }))}">
      <svg viewBox="0 0 24 24" fill="currentColor"><path d="M12 2 1 21h22L12 2zm1 14h-2v2h2v-2zm0-6h-2v4h2v-4z"/></svg>
    </span>`;
  }
  if (vt.status === "malicious") {
    const lbl = vt.total_engines > 0 ? `${vt.malicious}/${vt.total_engines}` : t("vt_bad_threat");
    return `<span class="vt-title-icon vt-bad" title="${esc(t("vt_bad_title", { lbl }))}">
      <svg viewBox="0 0 24 24" fill="currentColor"><path d="M12 2 4 5v6.09c0 5.05 3.41 9.76 8 10.91 4.59-1.15 8-5.86 8-10.91V5l-8-3zm1 13h-2v-2h2v2zm0-4h-2V7h2v4z"/></svg>
    </span>`;
  }
  return `<span class="vt-title-icon vt-none" title="${esc(t("vt_pending_title"))}">
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/></svg>
  </span>`;
}

function _statusPillHtml(app) {
  if (app.update_status === "update_available") {
    return `<span class="ver-pill update-hot" title="${esc(t("ver_new_title"))}">${esc(t("ver_new", { ver: app.latest_version }))}</span>`;
  }
  if (app.update_status === "up_to_date") {
    return `<span class="ver-pill latest-ok" title="${esc(t("ver_latest_title"))}">${esc(t("ver_latest"))}${app.latest_version ? " v" + esc(app.latest_version) : ""}</span>`;
  }
  if (app.update_status === "ahead") {
    return `<span class="ver-pill ahead" title="${esc(t("ver_ahead_title"))}">${esc(t("ver_ahead"))} · v${esc(app.latest_version)}</span>`;
  }
  if (app.update_status === "error") {
    return `<span class="ver-pill err" title="${esc(t("ver_error_title", { err: app.check_error || "" }))}">${esc(t("ver_error"))}</span>`;
  }
  if (app.latest_version) {
    return `<span class="ver-pill">v${esc(app.latest_version)}</span>`;
  }
  return `<span class="ver-pill ver-muted">${esc(t("ver_unchecked"))}</span>`;
}

function versionStackHtml(app, encFolder) {
  const local = app.local_version ? `v${esc(app.local_version)}` : esc(t("ver_unknown"));
  const autoUpdBtn =
    app.auto_update_supported && app.update_status === "update_available"
      ? `<button class="ver-auto-btn" title="${esc(t("btn_auto_upd_title"))}" onclick="event.stopPropagation(); triggerAutoUpdate('${encFolder}')">⚡</button>`
      : "";
  return `
    <div class="ver-line ver-line-top">
      <span class="ver-pill" title="${esc(t("detail_meta_local_ver"))}">${local}</span>
      <span class="size-chip">${esc(app.size_human || "")}</span>
    </div>
    <div class="ver-line ver-line-bottom">
      ${_statusPillHtml(app)}
      ${autoUpdBtn}
    </div>
  `;
}

function versionBadgesHtml(app) {
  const local = app.local_version ? `v${esc(app.local_version)}` : esc(t("ver_unknown"));
  return `
    <span class="ver-pill" title="${esc(t("detail_meta_local_ver"))}">${local}</span>
    ${_statusPillHtml(app)}
    <span class="size-chip">${esc(app.size_human || "")}</span>
  `;
}

function buildFallbackBanner(app) {
  const initials = (app.name || app.folder).replace(/[^a-zA-Z0-9\u4e00-\u9fa5]/g, "").slice(0, 4).toUpperCase();
  return `
    <div class="card-banner-fallback" style="--card-accent:${esc(app.accent || "#00f0ff")}">
      <div class="fallback-monogram">${esc(initials)}</div>
      <div class="fallback-sub">${esc(app.tech_stack || app.folder)}</div>
    </div>
  `;
}

function onBannerImgError(imgEl) {
  const wrap = imgEl.parentElement;
  if (!wrap) return;
  const fallback = wrap.querySelector(".fallback-holder");
  imgEl.style.display = "none";
  if (fallback) fallback.classList.remove("hidden");
}

function toRelativePath(fullPath) {
  if (!fullPath) return "";
  const root = (STATE.stats.apps_root || "").replace(/[\\/]+$/, "");
  if (root && fullPath.toLowerCase().startsWith(root.toLowerCase())) {
    return fullPath.slice(root.length).replace(/^[\\/]+/, "") || ".";
  }
  return fullPath;
}

function renderApps() {
  const container = document.getElementById("appsContainer");
  container.className = STATE.viewMode === "list" ? "apps-grid list-mode" : "apps-grid";
  document.getElementById("viewGrid").classList.toggle("active", STATE.viewMode === "grid");
  document.getElementById("viewList").classList.toggle("active", STATE.viewMode === "list");

  const { list, globalFallback, globalMatchCount, hasFacetFilter } = getFilteredApps();
  const rcEl = document.getElementById("resultsCount");
  if (globalFallback) {
    rcEl.innerHTML = `${esc(t("results_global_fallback", { shown: list.length, total: STATE.apps.length }))} · <a href="#" style="color:var(--accent-1)" onclick="event.preventDefault(); clearFacetFilters()">${esc(t("btn_reset_filters"))}</a>`;
  } else if (STATE.search.trim() && hasFacetFilter && globalMatchCount > list.length) {
    rcEl.innerHTML = `${esc(t("results_count", { shown: list.length, total: STATE.apps.length }))}${esc(t("results_more_in_all", { global: globalMatchCount }))} · <a href="#" style="color:var(--accent-1)" onclick="event.preventDefault(); clearFacetFilters()">${esc(t("btn_show_all_matches"))}</a>`;
  } else {
    rcEl.textContent = t("results_count", { shown: list.length, total: STATE.apps.length });
  }

  if (!list.length) {
    container.innerHTML = `
      <div class="empty-state">
        <div style="font-size:2rem;margin-bottom:8px;">🛸</div>
        <div>${esc(t("empty_state"))}</div>
        <button class="btn btn-ghost" style="margin-top:14px" onclick="resetFilters()">${esc(t("btn_reset_filters"))}</button>
      </div>
    `;
    return;
  }

  container.innerHTML = list
    .map((app) => {
      const cat = CAT_MAP[app.category] || { id: app.category, name: app.category, color: "#00f0ff" };
      const catDisplayName = getCatName(cat);
      const locSubtitle = getAppLoc(app, "subtitle");
      const locSummary = getAppLoc(app, "summary");
      const locTags = getAppLocList(app, "tags");
      const shots = getAllScreenshots(app);
      const cover = shots[0] || "";
      const hasExe = Boolean(app.exe_path);
      const primaryLink = app.homepage || app.repo_url;

      const bannerInner = cover
        ? `<img class="card-banner-img" src="${esc(cover)}" alt="${esc(app.name)}" loading="lazy" onerror="onBannerImgError(this)" />
           <div class="fallback-holder hidden" style="width:100%;height:100%">${buildFallbackBanner(app)}</div>`
        : buildFallbackBanner(app);

      const iconHtml = app.icon_url
        ? `<img src="${esc(app.icon_url)}" alt="" loading="lazy" onerror="this.remove()" />`
        : `<span class="app-icon-letter">${esc((app.name || "?").slice(0, 1).toUpperCase())}</span>`;

      const tagsHtml = locTags
        .slice(0, 4)
        .map((tg) => `<span class="tag">${esc(tg)}</span>`)
        .join("");

      const encFolder = esc(app.folder);
      const fullPath = app.source_container && app.exe_path ? app.exe_path : app.path || app.folder;
      const relPath = toRelativePath(fullPath);
      const encFullPath = esc(fullPath);
      const encRelPath = esc(relPath);

      return `
        <article class="app-card" data-folder="${encFolder}" onmousemove="cardSpotlight(event, this)" onclick="openDetail('${encFolder}')">
          <div class="card-banner">
            ${bannerInner}
            <div class="banner-scrim"></div>
            <div class="banner-top-row">
              <span class="cat-badge">
                <span class="cat-dot" style="background:${esc(cat.color)}"></span>
                ${esc(catDisplayName)}
              </span>
              <div class="banner-right-badges">
                <button class="fav-btn ${app.favorite ? "active" : ""}" title="${esc(t("btn_fav_title"))}" onclick="event.stopPropagation(); toggleFavorite('${encFolder}')">
                  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polygon points="12 2 15.09 8.26 22 9.27 17 14.14 18.18 21.02 12 17.77 5.82 21.02 7 14.14 2 9.27 8.91 8.26 12 2"/></svg>
                </button>
              </div>
            </div>
          </div>

          <div class="card-body">
            <div class="card-identity">
              <div class="card-header-row">
                <div class="app-icon-box">${iconHtml}</div>
                <div class="card-titles">
                  <div class="card-name" title="${esc(app.name)}">${vtTitleIconHtml(app)}<span class="card-name-text">${esc(app.name)}</span></div>
                  <div class="card-subtitle" title="${esc(locSubtitle)}">${esc(locSubtitle)}</div>
                </div>
              </div>

              <div class="card-path" title="${encFullPath}" onclick="copyAppPath(event, this.dataset.path)" data-path="${encFullPath}">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2z"/></svg>
                <span>${encRelPath}</span>
              </div>
            </div>

            <div class="version-stack">${versionStackHtml(app, encFolder)}</div>

            <p class="card-summary">${esc(locSummary)}</p>

            <div class="card-tags">${tagsHtml}</div>

            <div class="card-actions" onclick="event.stopPropagation()">
              ${
                hasExe
                  ? `<button class="btn btn-primary btn-launch" onclick="launchApp('${encFolder}')">
                      <svg viewBox="0 0 24 24" fill="currentColor"><polygon points="6 4 20 12 6 20 6 4"/></svg>
                      <span>${esc(t("btn_launch"))}</span>
                    </button>`
                  : `<button class="btn btn-ghost btn-launch" onclick="openFolder('${encFolder}')">
                      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2z"/></svg>
                      <span>${esc(t("btn_open_dir"))}</span>
                    </button>`
              }
              <button class="mini-icon-btn" title="${esc(t("btn_open_dir_title"))}" onclick="openFolder('${encFolder}')">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2z"/></svg>
              </button>
              <button class="mini-icon-btn" title="${esc(t("btn_check_upd_title"))}" onclick="checkSingleUpdate('${encFolder}', this)">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 12a9 9 0 0 0-9-9 9.75 9.75 0 0 0-6.74 2.74L3 8"/><path d="M3 3v5h5"/><path d="M3 12a9 9 0 0 0 9 9 9.75 9.75 0 0 0 6.74-2.74L21 16"/><path d="M16 16h5v5"/></svg>
              </button>
              ${
                hasExe
                  ? `<button class="mini-icon-btn" title="${esc(t("detail_sec_local_btn"))}" onclick="runVtScan('${encFolder}', this, 'local')">
                      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/></svg>
                    </button>`
                  : `<button class="mini-icon-btn mini-placeholder" disabled title="${esc(t("detail_sec_no_exe"))}">
                      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/></svg>
                    </button>`
              }
              ${
                primaryLink
                  ? `<a class="mini-icon-btn" href="${esc(primaryLink)}" target="_blank" rel="noopener" title="${esc(t("detail_meta_homepage"))}">
                      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"/><polyline points="15 3 21 3 21 9"/><line x1="10" y1="14" x2="21" y2="3"/></svg>
                    </a>`
                  : `<button class="mini-icon-btn ai-spark" title="${esc(t("btn_ai_title"))}" onclick="openAiModal('${encFolder}')">
                      ✨
                    </button>`
              }
            </div>
          </div>
        </article>
      `;
    })
    .join("");
}

function cardSpotlight(e, el) {
  const rect = el.getBoundingClientRect();
  el.style.setProperty("--mx", `${e.clientX - rect.left}px`);
  el.style.setProperty("--my", `${e.clientY - rect.top}px`);
}

async function copyAppPath(e, pathStr) {
  e.stopPropagation();
  if (!pathStr) return;
  try {
    await navigator.clipboard.writeText(pathStr);
    showToast(`已复制路径：${pathStr}`, "success");
  } catch {
    showToast(pathStr);
  }
}

// ---------- Filter / View Controls ----------
function selectCategory(catId) {
  STATE.category = catId;
  renderCategories();
  renderApps();
}

function setStatusFilter(st) {
  STATE.status = st;
  document.getElementById("statusFilter").value = st;
  renderApps();
}

function onFilterChange() {
  STATE.status = document.getElementById("statusFilter").value;
  STATE.sort = document.getElementById("sortSelect").value;
  renderApps();
}

function setViewMode(mode) {
  STATE.viewMode = mode;
  localStorage.setItem("ph_view", mode);
  renderApps();
}

function clearFacetFilters() {
  STATE.category = "all";
  STATE.status = "all";
  document.getElementById("statusFilter").value = "all";
  renderCategories();
  renderApps();
}

function resetFilters() {
  STATE.category = "all";
  STATE.status = "all";
  STATE.sort = "default";
  STATE.search = "";
  document.getElementById("searchInput").value = "";
  document.getElementById("statusFilter").value = "all";
  document.getElementById("sortSelect").value = "default";
  renderCategories();
  renderApps();
}

// ---------- App Actions ----------
async function launchApp(folder) {
  try {
    await api(`/api/apps/${encodeURIComponent(folder)}/launch`, { method: "POST" });
    showToast(t("toast_launching", { name: folder }), "success");
    loadData(true);
  } catch (e) {
    showToast(e.message, "error");
  }
}

async function openFolder(folder, opener = "auto") {
  try {
    const q = opener && opener !== "auto" ? `?opener=${encodeURIComponent(opener)}` : "";
    const res = await api(`/api/apps/${encodeURIComponent(folder)}/open-folder${q}`, { method: "POST" });
    if (opener === "doublecmd") showToast(t("toast_open_dc", { name: folder }), "success");
    else if (opener === "explorer") showToast(t("toast_open_exp", { name: folder }), "success");
    return res;
  } catch (e) {
    showToast(e.message, "error");
  }
}

async function toggleFavorite(folder) {
  try {
    const res = await api(`/api/apps/${encodeURIComponent(folder)}/favorite`, { method: "POST" });
    const app = STATE.apps.find((a) => a.folder === folder);
    if (app) app.favorite = res.favorite;
    if (res.stats) STATE.stats = res.stats;
    renderStats();
    renderApps();
    if (STATE.activeDetailFolder === folder && app) renderDetailModal(app);
  } catch (e) {
    showToast(e.message, "error");
  }
}

async function checkSingleUpdate(folder, btnEl = null) {
  if (btnEl) {
    btnEl.classList.add("spin");
    btnEl.disabled = true;
  }
  try {
    const res = await api(`/api/apps/${encodeURIComponent(folder)}/check-update`, { method: "POST" });
    const idx = STATE.apps.findIndex((a) => a.folder === folder);
    if (idx >= 0 && res.app) STATE.apps[idx] = res.app;
    if (res.stats) STATE.stats = res.stats;
    renderStats();
    renderApps();
    if (STATE.activeDetailFolder === folder && res.app) renderDetailModal(res.app);

    const st = res.app?.update_status;
    if (st === "update_available") {
      showToast(`${res.app.name} 发现新版本 v${res.app.latest_version}！`, "success");
    } else if (st === "up_to_date") {
      showToast(`${res.app.name} 已是最新版本 (v${res.app.latest_version})`, "success");
    } else if (st === "error") {
      showToast(`${res.app.name} 检查失败: ${res.app.check_error}`, "error");
    } else {
      showToast(`${res.app.name} 检查完成 (${res.app.latest_version || "无可用更新源"})`);
    }
  } catch (e) {
    showToast(`检查更新失败: ${e.message}`, "error");
  } finally {
    if (btnEl) {
      btnEl.classList.remove("spin");
      btnEl.disabled = false;
    }
  }
}

async function scanNewApps() {
  const btn = document.getElementById("btnScanNew");
  if (btn) {
    btn.classList.add("spin");
    btn.disabled = true;
  }
  try {
    const res = await api("/api/scan/new", { method: "POST" });
    STATE.apps = res.apps || [];
    STATE.stats = res.stats || {};
    renderStats();
    renderCategories();
    renderApps();

    const added = res.added || [];
    const migrated = res.migrated || [];
    const parts = [];
    if (added.length) {
      const names = added.slice(0, 5).map((x) => x.name).join("、");
      parts.push(`新增 ${added.length} 款：${names}${added.length > 5 ? " 等" : ""}`);
    }
    if (migrated.length) {
      parts.push(`自动识别改名/升级 ${migrated.length} 款`);
    }
    if (parts.length) {
      showToast(`扫描新增完成 — ${parts.join("；")}`, "success");
    } else {
      showToast(`未发现新增应用（当前共 ${STATE.apps.length} 款）`);
    }
  } catch (e) {
    showToast(`扫描新增失败: ${e.message}`, "error");
  } finally {
    if (btn) {
      btn.classList.remove("spin");
      btn.disabled = false;
    }
  }
}

async function rescanApps() {
  const btn = document.getElementById("btnRescan");
  btn.classList.add("spin");
  btn.disabled = true;
  try {
    const res = await api("/api/scan", { method: "POST" });
    STATE.apps = res.apps || [];
    STATE.stats = res.stats || {};
    renderStats();
    renderCategories();
    renderApps();
    const extra = [];
    if (res.added?.length) extra.push(`新增 ${res.added.length}`);
    if (res.migrated?.length) extra.push(`改名迁移 ${res.migrated.length}`);
    if (res.removed?.length) extra.push(`移除 ${res.removed.length}`);
    const suffix = extra.length ? `（${extra.join("，")}）` : "";
    showToast(`全量扫描完成，共收录 ${STATE.apps.length} 款便携应用${suffix}`, "success");
  } catch (e) {
    showToast(`扫描失败: ${e.message}`, "error");
  } finally {
    btn.classList.remove("spin");
    btn.disabled = false;
  }
}

async function checkAllUpdates() {
  try {
    await api("/api/check-updates-all", { method: "POST" });
    showToast("已启动并发最新版本检查引擎...");
    startTaskPolling();
  } catch (e) {
    showToast(e.message, "error");
  }
}

async function fetchAllScreenshots() {
  try {
    await api("/api/fetch-screenshots-all", { method: "POST" });
    showToast("正在后台自动抓取各项目 GitHub 真实截图...");
    startTaskPolling();
  } catch (e) {
    showToast(e.message, "error");
  }
}

async function createAllShortcuts() {
  const btn = document.getElementById("btnCreateShortcuts");
  if (btn) btn.disabled = true;
  try {
    const lang = typeof getLang === "function" ? getLang() : "zh";
    const res = await api(`/api/shortcuts/create-all?lang=${encodeURIComponent(lang)}`, { method: "POST" });
    showToast(
      `已同步 ${res.total_synced} 个快捷方式 [${res.lang || lang}]（新建 ${res.created_count}，更新 ${res.updated_count}，跳过 ${res.skipped_count}）`,
      "success"
    );
  } catch (e) {
    showToast(`生成快捷方式失败: ${e.message}`, "error");
  } finally {
    if (btn) btn.disabled = false;
  }
}

async function createSingleShortcut(folder) {
  try {
    const lang = typeof getLang === "function" ? getLang() : "zh";
    const res = await api(`/api/apps/${encodeURIComponent(folder)}/shortcut?lang=${encodeURIComponent(lang)}`, { method: "POST" });
    const verb = res.action === "created" ? "已创建" : "已更新";
    showToast(`${verb}快捷方式 [${res.lang || lang}]：${res.shortcut_name}`, "success");
  } catch (e) {
    showToast(`创建快捷方式失败: ${e.message}`, "error");
  }
}

async function triggerAutoUpdate(folder) {
  const app = STATE.apps.find((a) => a.folder === folder);
  if (!app) return;
  const preserveTxt = (app.auto_update_preserve || []).length
    ? t("confirm_auto_upd_preserve", { list: app.auto_update_preserve.join(", ") })
    : "";
  const locNotes = getAutoUpdateNotes(app);
  const noteTxt = locNotes ? t("confirm_auto_upd_notes", { notes: locNotes }) : "";
  const ok = confirm(
    t("confirm_auto_upd", { name: app.name, path: app.path, preserve: preserveTxt, notes: noteTxt })
  );
  if (!ok) return;

  try {
    await api(`/api/apps/${encodeURIComponent(folder)}/auto-update`, { method: "POST" });
    STATE._lastAutoUpdFinished = 0;
    showToast(t("toast_auto_upd_start", { name: app.name }));
    startTaskPolling();
  } catch (e) {
    showToast(t("toast_auto_upd_fail", { msg: e.message }), "error");
  }
}

function startTaskPolling() {
  if (STATE.pollTimer) return;
  const banner = document.getElementById("taskBanner");
  banner.classList.remove("hidden");

  const tick = async () => {
    try {
      const status = await api("/api/tasks/status");
      const u = status.update_all;
      const s = status.screenshots_all;
      const au = status.auto_update;

      if (au && au.running) {
        banner.classList.remove("hidden");
        const pct = Math.max(0, Math.min(100, au.percent || 0));
        document.getElementById("taskLabel").textContent = `⚡ 自动更新 [${au.app_name}] · ${au.stage || ""}`;
        document.getElementById("taskCurrent").textContent = au.detail || "";
        document.getElementById("taskMetrics").textContent = `${pct}%`;
        document.getElementById("taskProgressFill").style.width = `${pct}%`;
        return;
      }

      const active = u.running ? { ...u, kind: "update" } : s.running ? { ...s, kind: "shots" } : null;
      if (active) {
        banner.classList.remove("hidden");
        const pct = active.total > 0 ? Math.round((active.done / active.total) * 100) : 0;
        document.getElementById("taskLabel").textContent =
          active.kind === "update" ? "⚡ 并发检查最新版本中：" : "🖼 正在抓取项目真实截图：";
        document.getElementById("taskCurrent").textContent = active.current || "";
        document.getElementById("taskMetrics").textContent =
          active.kind === "update"
            ? `${active.done} / ${active.total} (${pct}%) · 发现 ${active.updated_found} 个更新`
            : `${active.done} / ${active.total} (${pct}%) · 成功 ${active.fetched} 个`;
        document.getElementById("taskProgressFill").style.width = `${pct}%`;
        loadData(true);
      } else {
        banner.classList.add("hidden");
        clearInterval(STATE.pollTimer);
        STATE.pollTimer = null;
        await loadData(true);

        if (au && au.finished_at && au.finished_at !== STATE._lastAutoUpdFinished) {
          STATE._lastAutoUpdFinished = au.finished_at;
          if (au.error) {
            showToast(`自动更新失败：${au.error}`, "error");
          } else if (au.result_msg) {
            showToast(au.result_msg, "success");
          }
        } else {
          showToast("后台批量任务已全部完成！", "success");
        }
      }
    } catch (e) {
      clearInterval(STATE.pollTimer);
      STATE.pollTimer = null;
    }
  };

  tick();
  STATE.pollTimer = setInterval(tick, 900);
}

// ---------- Detail Modal & Gallery ----------
function openDetail(folder) {
  const app = STATE.apps.find((a) => a.folder === folder);
  if (!app) return;
  STATE.activeDetailFolder = folder;
  STATE.activeGalleryIdx = 0;
  renderDetailModal(app);
  document.getElementById("detailModal").classList.remove("hidden");
}

function closeDetailModal() {
  STATE.activeDetailFolder = null;
  document.getElementById("detailModal").classList.add("hidden");
}

function buildVtPanelHtml(app, encFolder) {
  const vt = app.vt_report;
  const hasExe = Boolean(app.exe_path);
  let verdictHtml = `<span class="ver-pill">${esc(t("ver_unchecked"))}</span>`;
  let bodyHtml = `<div class="form-hint">${esc(t("detail_sec_unchecked"))}</div>`;

  if (vt) {
    if (vt.status === "clean") {
      verdictHtml =
        vt.total_engines > 0
          ? `<span class="ver-pill vt-clean">🛡 0 / ${vt.total_engines}</span>`
          : `<span class="ver-pill vt-clean">🛡 ${esc(t("detail_sec_defender_clean"))}</span>`;
    } else if (vt.status === "warning") {
      const det = (vt.malicious || 0) + (vt.suspicious || 0);
      verdictHtml = `<span class="ver-pill vt-warn">⚠ ${det} / ${vt.total_engines}</span>`;
    } else if (vt.status === "malicious") {
      const lbl = vt.total_engines > 0 ? `${vt.malicious} / ${vt.total_engines}` : t("vt_bad_threat");
      verdictHtml = `<span class="ver-pill vt-danger">☣ ${esc(lbl)}</span>`;
    } else if (vt.status === "queued") {
      verdictHtml = `<span class="ver-pill ahead">⏳ ${esc(t("vt_pending_title"))}</span>`;
    } else {
      verdictHtml = `<span class="ver-pill ahead">SHA-256</span>`;
    }

    const flaggedRows = (vt.flagged_engines || [])
      .map(
        (f) =>
          `<div class="vt-flag-row"><span class="vt-eng">${esc(f.engine)}</span><span class="vt-res ${f.category === "malicious" ? "bad" : "warn"}">${esc(f.result)}</span></div>`
      )
      .join("");

    const defText =
      vt.defender_status === "clean"
        ? `✅ ${t("detail_sec_defender_clean")}`
        : vt.defender_status === "threat"
        ? `☣ ${t("detail_sec_defender_threat")}`
        : vt.defender_output || "--";

    const sigText =
      vt.sig_status === "Valid"
        ? `✅ ${t("detail_sec_sig_valid")} (${vt.signer || "OK"})`
        : vt.sig_status === "HashMismatch"
        ? "☣ HashMismatch"
        : vt.sig_status === "NotSigned"
        ? t("detail_sec_sig_none")
        : vt.signer || "--";

    bodyHtml = `
      <div class="meta-table">
        <div class="meta-row"><span class="meta-key">Status</span><span class="meta-val">${verdictHtml}</span></div>
        ${vt.defender_status ? `<div class="meta-row"><span class="meta-key">Windows Defender</span><span class="meta-val">${esc(defText)}</span></div>` : ""}
        ${vt.sig_status || vt.signer ? `<div class="meta-row"><span class="meta-key">Authenticode</span><span class="meta-val">${esc(sigText)}</span></div>` : ""}
        ${
          vt.sha256
            ? `<div class="meta-row"><span class="meta-key">SHA-256</span><span class="meta-val vt-hash" title="Copy SHA-256" onclick="copyAppPath(event, '${esc(vt.sha256)}')">${esc(vt.sha256.slice(0, 20))}...${esc(vt.sha256.slice(-12))}</span></div>`
            : ""
        }
        ${
          vt.total_engines > 0
            ? `<div class="meta-row"><span class="meta-key">VirusTotal</span><span class="meta-val">${vt.malicious} / ${vt.total_engines} (Clean: ${vt.clean_count})</span></div>`
            : ""
        }
        ${vt.analysis_date ? `<div class="meta-row"><span class="meta-key">${esc(t("detail_meta_checked"))}</span><span class="meta-val">${esc(vt.analysis_date)}</span></div>` : ""}
      </div>
      ${flaggedRows ? `<div class="vt-flagged-box">${flaggedRows}</div>` : ""}
      ${vt.message ? `<div class="vt-msg">${esc(vt.message)}</div>` : ""}
    `;
  }

  return `
    <div class="detail-panel">
      <div class="panel-heading">🛡 ${esc(t("detail_security_title"))}</div>
      ${bodyHtml}
      <div style="display:flex;gap:8px;margin-top:14px;flex-wrap:wrap;">
        ${
          hasExe
            ? `<button class="btn btn-secondary btn-sm" onclick="runVtScan('${encFolder}', this, 'local')">${esc(t("detail_sec_local_btn"))}</button>
               <button class="btn btn-primary btn-sm" onclick="openVtWebReport('${encFolder}', this)">${esc(t("detail_sec_vt_web"))} ↗</button>`
            : `<span class="form-hint">${esc(t("detail_sec_no_exe"))}</span>`
        }
        ${
          hasExe && STATE.settings.has_vt_api_key
            ? `<button class="btn btn-ghost btn-sm" onclick="runVtScan('${encFolder}', this, 'api')">${esc(t("detail_sec_vt_api"))}</button>`
            : ""
        }
      </div>
      ${
        hasExe
          ? `<div class="vt-quick-record">
              <button class="btn btn-ghost btn-sm" onclick="recordVtManual('${encFolder}', 0, 72)">✅ 0/72 Clean</button>
              <button class="btn btn-ghost btn-sm" onclick="promptVtManual('${encFolder}')">${esc(t("detail_sec_vt_record"))}</button>
            </div>`
          : ""
      }
    </div>
  `;
}

function renderDetailModal(app) {
  const cat = CAT_MAP[app.category] || { id: app.category, name: app.category, color: "#00f0ff" };
  const catDisplayName = getCatName(cat);
  const locSubtitle = getAppLoc(app, "subtitle");
  const locDesc = getAppLoc(app, "description") || getAppLoc(app, "summary");
  const locUseCases = getAppLoc(app, "use_cases");
  const locFeatures = getAppLocList(app, "features");
  const locTags = getAppLocList(app, "tags");
  const locAutoNotes = getAutoUpdateNotes(app);
  const shots = getAllScreenshots(app);
  if (STATE.activeGalleryIdx >= shots.length) STATE.activeGalleryIdx = 0;
  const activeShot = shots[STATE.activeGalleryIdx] || "";
  const encFolder = esc(app.folder);

  const stageHtml = activeShot
    ? `<img class="gallery-main-img" src="${esc(activeShot)}" alt="${esc(app.name)}" onclick="openLightbox('${esc(activeShot)}')" onerror="this.outerHTML=buildFallbackBanner(STATE.apps.find(x=>x.folder==='${encFolder}'))" />`
    : buildFallbackBanner(app);

  const thumbsHtml =
    shots.length > 0
      ? `<div class="gallery-thumbs">
          ${shots
            .map(
              (u, i) => `
            <div class="thumb-item ${i === STATE.activeGalleryIdx ? "active" : ""}" onclick="selectGalleryIdx(${i})">
              <img src="${esc(u)}" alt="thumb ${i + 1}" />
            </div>`
            )
            .join("")}
        </div>`
      : "";

  const iconHtml = app.icon_url
    ? `<img src="${esc(app.icon_url)}" alt="" />`
    : `<span class="app-icon-letter" style="font-size:1.8rem">${esc((app.name || "?").slice(0, 1).toUpperCase())}</span>`;

  const featuresHtml = locFeatures.length
    ? `<div class="detail-panel">
        <div class="panel-heading">✦ ${esc(t("detail_features_title"))}</div>
        <ul class="feature-list">
          ${locFeatures.map((f) => `<li>${esc(f)}</li>`).join("")}
        </ul>
      </div>`
    : "";

  const notesHtml = app.notes
    ? `<div class="detail-panel">
        <div class="panel-heading">📝 ${esc(t("detail_notes_title"))}</div>
        <div class="detail-desc"><p>${esc(app.notes)}</p></div>
      </div>`
    : "";

  const releaseHtml = `
    <div class="detail-panel">
      <div class="panel-heading">🚀 ${esc(t("detail_release_notes_title"))}</div>
      <div class="meta-table">
        <div class="meta-row">
          <span class="meta-key">${esc(t("detail_meta_local_ver"))}</span>
          <span class="meta-val">${app.local_version ? "v" + esc(app.local_version) : esc(t("ver_unknown"))}</span>
        </div>
        <div class="meta-row">
          <span class="meta-key">${esc(t("detail_meta_latest_ver"))}</span>
          <span class="meta-val">${app.latest_version ? "v" + esc(app.latest_version) : esc(t("ver_unchecked"))}</span>
        </div>
        <div class="meta-row">
          <span class="meta-key">${esc(t("detail_meta_mtime"))}</span>
          <span class="meta-val">${esc(app.release_date || "--")}</span>
        </div>
        <div class="meta-row">
          <span class="meta-key">${esc(t("detail_meta_checked"))}</span>
          <span class="meta-val">${formatDate(app.last_checked)}</span>
        </div>
      </div>
      <div style="display:flex;gap:8px;margin-top:14px;flex-wrap:wrap;">
        <button class="btn btn-primary btn-sm" onclick="checkSingleUpdate('${encFolder}', this)">${esc(t("btn_check_upd_title"))}</button>
        ${
          app.auto_update_supported
            ? `<button class="btn btn-auto-update btn-sm" onclick="triggerAutoUpdate('${encFolder}')" title="${esc(locAutoNotes || t("btn_auto_upd_title"))}">${esc(t("detail_auto_upd_btn"))}</button>`
            : ""
        }
        ${
          app.release_url
            ? `<a class="btn btn-secondary btn-sm" href="${esc(app.release_url)}" target="_blank" rel="noopener">${esc(t("detail_open_release"))}</a>`
            : ""
        }
      </div>
      ${
        app.auto_update_supported
          ? `<div class="auto-upd-info">
              <span>⚡ ${esc(t("detail_auto_upd_title"))} (<code>${esc(app.auto_update_mode)}</code>)</span>
              ${
                (app.auto_update_preserve || []).length
                  ? `<span>· ${esc(t("detail_auto_upd_preserve"))}<code>${esc(app.auto_update_preserve.join(", "))}</code></span>`
                  : ""
              }
              ${locAutoNotes ? `<div style="width:100%;margin-top:4px;opacity:0.9">${esc(locAutoNotes)}</div>` : ""}
            </div>`
          : ""
      }
      ${
        app.release_notes
          ? `<div class="release-notes-box">${esc(app.release_notes)}</div>`
          : app.check_error
          ? `<div class="release-notes-box" style="color:var(--warning)">${esc(t("ver_error_title", { err: app.check_error }))}</div>`
          : ""
      }
    </div>
  `;

  document.getElementById("detailContent").innerHTML = `
    <div class="detail-gallery">
      <div class="gallery-stage">
        ${stageHtml}
        <div class="gallery-toolbar">
          <button class="btn btn-sm btn-secondary" onclick="fetchOneScreenshots('${encFolder}', this)">
            ${esc(t("detail_fetch_shots"))}
          </button>
          <button class="btn btn-sm btn-ghost" onclick="triggerUploadScreenshot('${encFolder}')">
            ${esc(t("detail_upload_shot"))}
          </button>
          ${
            activeShot
              ? `<button class="btn btn-sm btn-danger" onclick="deleteActiveScreenshot('${encFolder}', '${esc(activeShot)}')">${esc(t("detail_delete_shot"))}</button>`
              : ""
          }
        </div>
      </div>
      ${thumbsHtml}
    </div>

    <div class="detail-body">
      <div class="detail-head">
        <div class="detail-icon">${iconHtml}</div>
        <div class="detail-title-wrap">
          <div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap;">
            <h1>${esc(app.name)}</h1>
            <span class="cat-badge" style="position:static">
              <span class="cat-dot" style="background:${esc(cat.color)}"></span>
              ${esc(catDisplayName)}
            </span>
          </div>
          <div class="subtitle">${esc(locSubtitle)}</div>
          <div class="version-row" style="margin-bottom:0">${versionBadgesHtml(app)}</div>
        </div>
      </div>

      <div class="detail-cta-bar">
        ${
          app.exe_path
            ? `<button class="btn btn-primary glow-btn" onclick="launchApp('${encFolder}')">▶ ${esc(t("btn_launch"))}</button>`
            : ""
        }
        <button class="btn btn-ghost" onclick="openFolder('${encFolder}')">📂 ${esc(t("btn_open_dir"))}</button>
        ${
          app.exe_path
            ? `<button class="btn btn-ghost" onclick="createSingleShortcut('${encFolder}')" title="${esc(t("btn_shortcut_one_title"))}">🔗 ${esc(t("btn_shortcut_one"))}</button>`
            : ""
        }
        ${
          app.homepage
            ? `<a class="btn btn-ghost" href="${esc(app.homepage)}" target="_blank" rel="noopener">🌐 ${esc(t("detail_meta_homepage"))} ↗</a>`
            : ""
        }
        ${
          app.repo_url && app.repo_url !== app.homepage
            ? `<a class="btn btn-ghost" href="${esc(app.repo_url)}" target="_blank" rel="noopener">⌘ ${esc(t("detail_meta_repo"))} ↗</a>`
            : ""
        }
        <button class="btn btn-ghost" onclick="toggleFavorite('${encFolder}')">${app.favorite ? "★" : "☆"} ${esc(t("stat_favs"))}</button>
        <button class="btn btn-secondary" style="margin-left:auto" onclick="openAiModal('${encFolder}')">${esc(t("detail_ai_btn"))}</button>
        <button class="btn btn-ghost" onclick="openEditModal('${encFolder}')">✎ ${esc(t("btn_edit"))}</button>
      </div>

      <div class="detail-grid">
        <div>
          <div class="detail-panel">
            <div class="panel-heading">◈ ${esc(t("detail_intro_title"))}</div>
            <div class="detail-desc">
              <p>${esc(locDesc)}</p>
            </div>
            ${
              locUseCases
                ? `<div style="margin-top:12px;padding-top:12px;border-top:1px dashed var(--glass-border);font-size:0.86rem;color:var(--text-secondary);">
                    <strong style="color:var(--text-primary)">${esc(t("detail_use_cases_title"))}：</strong>${esc(locUseCases)}
                  </div>`
                : ""
            }
          </div>
          ${featuresHtml}
          ${notesHtml}
        </div>

        <div>
          ${releaseHtml}
          ${buildVtPanelHtml(app, encFolder)}
          <div class="detail-panel">
            <div class="panel-heading">⚙ ${esc(t("detail_meta_title"))}</div>
            <div class="meta-table">
              <div class="meta-row"><span class="meta-key">${esc(t("detail_meta_folder"))}</span><span class="meta-val">${esc(app.folder)}</span></div>
              <div class="meta-row"><span class="meta-key">${esc(t("detail_meta_exe"))}</span><span class="meta-val">${esc(app.exe_rel || "--")}</span></div>
              ${
                (app.member_exes || []).length > 1
                  ? `<div class="meta-row"><span class="meta-key">CLI</span><span class="meta-val">${esc(app.member_exes.join(", "))}</span></div>`
                  : ""
              }
              <div class="meta-row"><span class="meta-key">${esc(t("detail_meta_size"))}</span><span class="meta-val">${esc(app.size_human)} (${esc(t("files_count", { n: app.file_count || 0 }))})</span></div>
              <div class="meta-row"><span class="meta-key">${esc(t("detail_meta_stack"))}</span><span class="meta-val">${esc(app.tech_stack || "--")}</span></div>
              <div class="meta-row"><span class="meta-key">${esc(t("detail_meta_license"))}</span><span class="meta-val">${esc(app.license || "--")}</span></div>
              <div class="meta-row"><span class="meta-key">${esc(t("detail_meta_launches"))}</span><span class="meta-val">${esc(t("launches_count", { n: app.launch_count || 0 }))}</span></div>
              <div class="meta-row"><span class="meta-key">${esc(t("detail_meta_mtime"))}</span><span class="meta-val">${formatDate(app.mtime)}</span></div>
              ${
                app.github_repo
                  ? `<div class="meta-row"><span class="meta-key">GitHub</span><span class="meta-val"><a href="https://github.com/${esc(app.github_repo)}" target="_blank">${esc(app.github_repo)}</a></span></div>`
                  : ""
              }
            </div>
            <div class="card-tags" style="margin-top:14px;margin-bottom:0">
              ${locTags.map((tg) => `<span class="tag">${esc(tg)}</span>`).join("")}
            </div>
          </div>
        </div>
      </div>
    </div>
  `;
}

function selectGalleryIdx(idx) {
  STATE.activeGalleryIdx = idx;
  const app = STATE.apps.find((a) => a.folder === STATE.activeDetailFolder);
  if (app) renderDetailModal(app);
}

async function fetchOneScreenshots(folder, btnEl) {
  btnEl.disabled = true;
  btnEl.textContent = "抓取中...";
  try {
    const res = await api(`/api/apps/${encodeURIComponent(folder)}/fetch-screenshots`, { method: "POST" });
    const idx = STATE.apps.findIndex((a) => a.folder === folder);
    if (idx >= 0 && res.app) STATE.apps[idx] = res.app;
    STATE.activeGalleryIdx = 0;
    renderApps();
    if (res.app) renderDetailModal(res.app);
    showToast(`成功缓存 ${(res.local_screenshots || []).length} 张项目截图`, "success");
  } catch (e) {
    showToast(`截图抓取失败: ${e.message}`, "error");
  } finally {
    btnEl.disabled = false;
    btnEl.textContent = "抓取真实截图";
  }
}

function triggerUploadScreenshot(folder) {
  STATE.uploadTargetFolder = folder;
  const input = document.getElementById("screenshotFileInput");
  input.value = "";
  input.click();
}

async function handleScreenshotUpload(event) {
  const file = event.target.files?.[0];
  const folder = STATE.uploadTargetFolder;
  if (!file || !folder) return;

  try {
    const res = await api(`/api/apps/${encodeURIComponent(folder)}/upload-screenshot`, {
      method: "POST",
      headers: { "Content-Type": file.type || "application/octet-stream" },
      body: file,
    });
    const idx = STATE.apps.findIndex((a) => a.folder === folder);
    if (idx >= 0 && res.app) STATE.apps[idx] = res.app;
    STATE.activeGalleryIdx = 0;
    renderApps();
    if (res.app) renderDetailModal(res.app);
    showToast("自定义截图上传成功！", "success");
  } catch (e) {
    showToast(`上传失败: ${e.message}`, "error");
  }
}

async function deleteActiveScreenshot(folder, url) {
  try {
    const res = await api(`/api/apps/${encodeURIComponent(folder)}/delete-screenshot`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ url }),
    });
    const idx = STATE.apps.findIndex((a) => a.folder === folder);
    if (idx >= 0 && res.app) STATE.apps[idx] = res.app;
    STATE.activeGalleryIdx = 0;
    renderApps();
    if (res.app) renderDetailModal(res.app);
    showToast("已移除该截图");
  } catch (e) {
    showToast(`删除失败: ${e.message}`, "error");
  }
}

function openLightbox(url) {
  document.getElementById("lightboxImg").src = url;
  document.getElementById("lightbox").classList.remove("hidden");
}

function closeLightbox() {
  document.getElementById("lightbox").classList.add("hidden");
}

// ---------- Edit Modal (Trilingual zh / en / ja) ----------
function _readEditLangFieldsIntoDraft() {
  if (!STATE.editI18nDraft) return;
  const lg = STATE.editLang || "zh";
  STATE.editI18nDraft[lg] = {
    subtitle: document.getElementById("editSubtitle").value.trim(),
    tags: document
      .getElementById("editTags")
      .value.split(/[,，、]/)
      .map((s) => s.trim())
      .filter(Boolean),
    summary: document.getElementById("editSummary").value.trim(),
    description: document.getElementById("editDescription").value.trim(),
    features: document
      .getElementById("editFeatures")
      .value.split("\n")
      .map((s) => s.trim())
      .filter(Boolean),
    use_cases: document.getElementById("editUseCases").value.trim(),
  };
}

function _loadEditLangFieldsFromDraft(lg) {
  const blk = (STATE.editI18nDraft && STATE.editI18nDraft[lg]) || {};
  document.getElementById("editSubtitle").value = blk.subtitle || "";
  document.getElementById("editTags").value = (blk.tags || []).join(", ");
  document.getElementById("editSummary").value = blk.summary || "";
  document.getElementById("editDescription").value = blk.description || "";
  document.getElementById("editFeatures").value = (blk.features || []).join("\n");
  document.getElementById("editUseCases").value = blk.use_cases || "";
  document.querySelectorAll("#editLangTabs .edit-lang-tab").forEach((el) => {
    el.classList.toggle("active", el.getAttribute("data-edit-lang") === lg);
  });
}

function switchEditLang(lg) {
  if (!SUPPORTED_LANGS.includes(lg)) return;
  _readEditLangFieldsIntoDraft();
  STATE.editLang = lg;
  _loadEditLangFieldsFromDraft(lg);
}

function openEditModal(folder) {
  const app = STATE.apps.find((a) => a.folder === folder);
  if (!app) return;

  const catSel = document.getElementById("editCategory");
  catSel.innerHTML = STATE.categories
    .filter((c) => c.id !== "all")
    .map((c) => `<option value="${esc(c.id)}">${esc(getCatName(c))}</option>`)
    .join("");

  document.getElementById("editFolder").value = app.folder;
  document.getElementById("editName").value = app.name || "";
  catSel.value = app.category || "system";
  document.getElementById("editHomepage").value = app.homepage || "";
  document.getElementById("editRepoUrl").value = app.repo_url || "";
  document.getElementById("editGithubRepo").value = app.github_repo || "";
  document.getElementById("editManualVersion").value = app.manual_version || "";
  document.getElementById("editExeRel").value = app.exe_rel || "";
  document.getElementById("editNotes").value = app.notes || "";

  // Prepare trilingual draft
  const srcI18n = app.i18n || {};
  STATE.editI18nDraft = {
    zh: {
      subtitle: srcI18n.zh?.subtitle || app.subtitle || "",
      tags: Array.isArray(srcI18n.zh?.tags) ? [...srcI18n.zh.tags] : [...(app.tags || [])],
      summary: srcI18n.zh?.summary || app.summary || "",
      description: srcI18n.zh?.description || app.description || "",
      features: Array.isArray(srcI18n.zh?.features) ? [...srcI18n.zh.features] : [...(app.features || [])],
      use_cases: srcI18n.zh?.use_cases || app.use_cases || "",
    },
    en: {
      subtitle: srcI18n.en?.subtitle || "",
      tags: Array.isArray(srcI18n.en?.tags) ? [...srcI18n.en.tags] : [],
      summary: srcI18n.en?.summary || "",
      description: srcI18n.en?.description || "",
      features: Array.isArray(srcI18n.en?.features) ? [...srcI18n.en.features] : [],
      use_cases: srcI18n.en?.use_cases || "",
    },
    ja: {
      subtitle: srcI18n.ja?.subtitle || "",
      tags: Array.isArray(srcI18n.ja?.tags) ? [...srcI18n.ja.tags] : [],
      summary: srcI18n.ja?.summary || "",
      description: srcI18n.ja?.description || "",
      features: Array.isArray(srcI18n.ja?.features) ? [...srcI18n.ja.features] : [],
      use_cases: srcI18n.ja?.use_cases || "",
    },
  };
  STATE.editLang = getLang();
  _loadEditLangFieldsFromDraft(STATE.editLang);

  document.getElementById("editModal").classList.remove("hidden");
}

async function saveAppEdits(e) {
  e.preventDefault();
  _readEditLangFieldsIntoDraft();
  const folder = document.getElementById("editFolder").value;
  const zhBlk = STATE.editI18nDraft?.zh || {};
  const payload = {
    name: document.getElementById("editName").value.trim(),
    category: document.getElementById("editCategory").value,
    homepage: document.getElementById("editHomepage").value.trim(),
    repo_url: document.getElementById("editRepoUrl").value.trim(),
    github_repo: document.getElementById("editGithubRepo").value.trim(),
    manual_version: document.getElementById("editManualVersion").value.trim(),
    exe_rel: document.getElementById("editExeRel").value.trim(),
    notes: document.getElementById("editNotes").value.trim(),
    subtitle: zhBlk.subtitle || "",
    tags: zhBlk.tags || [],
    summary: zhBlk.summary || "",
    description: zhBlk.description || "",
    features: zhBlk.features || [],
    use_cases: zhBlk.use_cases || "",
    i18n: STATE.editI18nDraft,
  };

  try {
    const res = await api(`/api/apps/${encodeURIComponent(folder)}`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const idx = STATE.apps.findIndex((a) => a.folder === folder);
    if (idx >= 0 && res.app) STATE.apps[idx] = res.app;
    if (res.stats) STATE.stats = res.stats;
    closeModal("editModal");
    renderStats();
    renderCategories();
    renderApps();
    if (STATE.activeDetailFolder === folder && res.app) renderDetailModal(res.app);
    showToast(t("toast_saved"), "success");
  } catch (err) {
    showToast(`${err.message}`, "error");
  }
}

// ---------- AI Prompt Copy & Reply Import Assistant ----------
STATE.aiTargetFolder = null;

async function openAiModal(folder) {
  const app = STATE.apps.find((a) => a.folder === folder);
  if (!app) return;
  STATE.aiTargetFolder = folder;

  document.getElementById("aiAppTitle").textContent = `${app.name} (${app.folder})`;
  document.getElementById("aiPromptText").value = t("ai_prompt_loading");
  document.getElementById("aiPromptText").classList.add("hidden");
  document.getElementById("aiReplyInput").value = "";
  document.getElementById("aiPreviewBox").classList.add("hidden");
  document.getElementById("aiPreviewBox").innerHTML = "";
  document.getElementById("aiCluesBar").innerHTML = `<span class="clue-chip">${esc(t("ai_clue_loading"))}</span>`;
  document.getElementById("aiModal").classList.remove("hidden");

  try {
    const res = await api(`/api/apps/${encodeURIComponent(folder)}/ai-prompt?lang=${encodeURIComponent(getLang())}`);
    document.getElementById("aiPromptText").value = res.prompt || "";
    const c = res.clues || {};
    const chips = [
      `📁 ${c.folder || folder}`,
      c.exe_rel ? `⚙ ${c.exe_rel}` : null,
      c.local_version ? `🏷 v${c.local_version}` : null,
      c.size_human ? `💾 ${c.size_human}` : null,
      c.doc_snippets?.length ? `📄 ${c.doc_snippets.length} docs` : null,
    ].filter(Boolean);
    document.getElementById("aiCluesBar").innerHTML = chips.map((ch) => `<span class="clue-chip">${esc(ch)}</span>`).join("");
  } catch (e) {
    showToast(`${e.message}`, "error");
  }
}

function openAiModalFromEdit() {
  const folder = document.getElementById("editFolder").value;
  closeModal("editModal");
  if (folder) openAiModal(folder);
}

function toggleAiPromptPreview() {
  document.getElementById("aiPromptText").classList.toggle("hidden");
}

async function copyAiPrompt() {
  const txt = document.getElementById("aiPromptText").value;
  if (!txt) return;
  try {
    await navigator.clipboard.writeText(txt);
    const btn = document.getElementById("btnCopyAiPrompt");
    const old = btn.textContent;
    btn.textContent = "✅ 已复制！去粘贴给 ChatGPT / Gemini / DeepSeek 吧";
    showToast("专属提示词已复制到剪贴板！", "success");
    setTimeout(() => {
      btn.textContent = old;
    }, 2600);
  } catch {
    // Fallback selection copy
    const ta = document.getElementById("aiPromptText");
    ta.classList.remove("hidden");
    ta.select();
    document.execCommand("copy");
    showToast("提示词已选中并复制到剪贴板！", "success");
  }
}

async function pasteFromClipboard() {
  try {
    const txt = await navigator.clipboard.readText();
    if (txt) {
      document.getElementById("aiReplyInput").value = txt;
      await previewAiReply();
    } else {
      showToast("剪贴板为空");
    }
  } catch {
    showToast("浏览器未授予剪贴板读取权限，请直接在文本框内按 Ctrl+V 粘贴", "info");
    document.getElementById("aiReplyInput").focus();
  }
}

function clearAiReply() {
  document.getElementById("aiReplyInput").value = "";
  document.getElementById("aiPreviewBox").classList.add("hidden");
}

async function previewAiReply() {
  const folder = STATE.aiTargetFolder;
  const raw = document.getElementById("aiReplyInput").value.trim();
  const box = document.getElementById("aiPreviewBox");
  if (!raw) {
    showToast("请先粘贴 AI 的回复内容", "error");
    return false;
  }
  try {
    const res = await api(`/api/apps/${encodeURIComponent(folder)}/parse-ai-reply`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ raw_text: raw }),
    });
    const f = res.fields || {};
    const catName = CAT_MAP[f.category] ? getCatName(CAT_MAP[f.category]) : f.category || "--";
    const langs = res.i18n_langs || Object.keys(f.i18n || {});
    const langLabels = { zh: "中文 ✓", en: "EN ✓", ja: "日本語 ✓" };
    const langBadgesHtml = langs.length
      ? `<span class="ai-lang-badges">${langs.map((lg) => `<span class="ai-lang-badge">${esc(langLabels[lg] || lg)}</span>`).join("")}</span>`
      : "";
    const i18nRowsHtml = langs
      .map((lg) => {
        const blk = (f.i18n && f.i18n[lg]) || {};
        return `<div class="ai-preview-item" style="grid-column:1/-1"><strong>[${lg.toUpperCase()}]</strong> ${esc(blk.subtitle || "--")} — ${esc(blk.summary || "")}</div>`;
      })
      .join("");
    box.innerHTML = `
      <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap;">
        <strong style="color:#34d399">✅ ${esc(t("ai_preview_ok", { count: res.field_count }))}${langBadgesHtml}</strong>
      </div>
      <div class="ai-preview-grid">
        <div class="ai-preview-item"><strong>${esc(t("edit_name"))}：</strong>${esc(f.name || "--")}</div>
        <div class="ai-preview-item"><strong>${esc(t("edit_category"))}：</strong>${esc(catName)}</div>
        <div class="ai-preview-item"><strong>${esc(t("detail_meta_license"))} / ${esc(t("detail_meta_stack"))}：</strong>${esc([f.license, f.tech_stack].filter(Boolean).join(" · ") || "--")}</div>
        <div class="ai-preview-item"><strong>${esc(t("detail_meta_homepage"))}：</strong>${esc(f.homepage || "--")}</div>
        <div class="ai-preview-item" style="grid-column:1/-1"><strong>Repo / Update：</strong>${esc(f.github_repo || f.update_url || f.repo_url || "--")} (${esc(f.update_source || "none")})</div>
        ${i18nRowsHtml || `<div class="ai-preview-item" style="grid-column:1/-1"><strong>${esc(t("edit_summary"))}：</strong>${esc(f.summary || "--")}</div>`}
      </div>
      ${
        (res.warnings || []).length
          ? `<div class="ai-preview-warn">⚠ ${esc(t("ai_preview_warn"))}${res.warnings.map((w) => esc(w)).join("; ")}</div>`
          : ""
      }
    `;
    box.classList.remove("hidden");
    return true;
  } catch (e) {
    box.innerHTML = `<div class="ai-preview-warn" style="margin-top:0;color:var(--danger);background:rgba(244,63,94,0.14)">✕ 解析失败：${esc(e.message)}</div>`;
    box.classList.remove("hidden");
    return false;
  }
}

async function importAiReply() {
  const folder = STATE.aiTargetFolder;
  const raw = document.getElementById("aiReplyInput").value.trim();
  if (!raw) {
    showToast("请先粘贴网页版 AI 的回复内容", "error");
    return;
  }
  const btn = document.getElementById("btnImportAi");
  btn.disabled = true;
  btn.textContent = "正在写入并同步版本/截图...";
  try {
    const res = await api(`/api/apps/${encodeURIComponent(folder)}/import-ai-reply`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        raw_text: raw,
        auto_check_update: document.getElementById("aiAutoUpdate").checked,
        auto_fetch_screenshots: document.getElementById("aiAutoShots").checked,
      }),
    });
    const idx = STATE.apps.findIndex((a) => a.folder === folder);
    if (idx >= 0 && res.app) STATE.apps[idx] = res.app;
    if (res.stats) STATE.stats = res.stats;
    closeModal("aiModal");
    renderStats();
    renderCategories();
    renderApps();
    if (STATE.activeDetailFolder === folder && res.app) renderDetailModal(res.app);
    const extra = (res.post_actions || []).length ? `（${res.post_actions.join("，")}）` : "";
    showToast(`成功导入 ${res.field_count} 项 AI 资料！${extra}`, "success");
  } catch (e) {
    showToast(`导入失败: ${e.message}`, "error");
    await previewAiReply();
  } finally {
    btn.disabled = false;
    btn.textContent = "✅ 提取并保存应用资料";
  }
}

// ---------- Settings & Themes ----------
function applyTheme(theme, persist = true) {
  document.documentElement.setAttribute("data-theme", theme);
  localStorage.setItem("ph_theme", theme);
  document.querySelectorAll(".theme-chip").forEach((el) => {
    el.classList.toggle("active", el.dataset.themeVal === theme);
  });
  if (persist) {
    api("/api/settings", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ theme }),
    }).catch(() => {});
  }
}

function selectTheme(t) {
  applyTheme(t, true);
}

function cycleTheme() {
  const order = ["cyber", "aurora", "light"];
  const cur = document.documentElement.getAttribute("data-theme") || "cyber";
  const next = order[(order.indexOf(cur) + 1) % order.length];
  applyTheme(next, true);
  const names = { cyber: t("theme_cyber"), aurora: t("theme_aurora"), light: t("theme_light") };
  showToast(t("toast_theme_switched", { name: names[next] }));
}

async function runVtScan(folder, btnEl = null, mode = "local") {
  if (btnEl) {
    btnEl.classList.add("spin");
    btnEl.disabled = true;
  }
  try {
    const res = await api(`/api/apps/${encodeURIComponent(folder)}/vt-scan?mode=${encodeURIComponent(mode)}`, {
      method: "POST",
    });
    const idx = STATE.apps.findIndex((a) => a.folder === folder);
    if (idx >= 0 && res.app) STATE.apps[idx] = res.app;
    renderApps();
    if (STATE.activeDetailFolder === folder && res.app) renderDetailModal(res.app);

    const r = res.report || {};
    if (r.status === "clean") {
      const sigTxt = r.sig_status === "Valid" && r.signer ? ` · 有效签名 (${r.signer})` : "";
      const detail = r.total_engines > 0 ? `0/${r.total_engines} 报毒` : `Windows Defender 安全通过${sigTxt}`;
      showToast(`${res.app.name} 安全体检通过（${detail}）`, "success");
    } else if (r.status === "warning") {
      showToast(`${res.app.name} 存在 ${(r.malicious || 0) + (r.suspicious || 0)}/${r.total_engines} 项轻度告警，请打开详情查看`, "error");
    } else if (r.status === "malicious") {
      showToast(`警告：${res.app.name} 检测到安全威胁！请立即打开详情核查`, "error");
    } else {
      showToast(r.message || "安全检查完成", "info");
    }
  } catch (e) {
    showToast(`安全检查失败: ${e.message}`, "error");
  } finally {
    if (btnEl) {
      btnEl.classList.remove("spin");
      btnEl.disabled = false;
    }
  }
}

async function openVtWebReport(folder, btnEl = null) {
  if (btnEl) btnEl.disabled = true;
  try {
    const res = await api(`/api/apps/${encodeURIComponent(folder)}/vt-hash`, { method: "POST" });
    const idx = STATE.apps.findIndex((a) => a.folder === folder);
    if (idx >= 0 && res.app) STATE.apps[idx] = res.app;
    if (STATE.activeDetailFolder === folder && res.app) renderDetailModal(res.app);
    window.open(res.vt_url, "_blank", "noopener");
    showToast("已打开 VirusTotal 官方完整报告页（不消耗 API 额度）", "success");
  } catch (e) {
    showToast(`计算 SHA-256 失败: ${e.message}`, "error");
  } finally {
    if (btnEl) btnEl.disabled = false;
  }
}

async function recordVtManual(folder, malicious, totalEngines) {
  try {
    const res = await api(`/api/apps/${encodeURIComponent(folder)}/vt-record`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ malicious, total_engines: totalEngines }),
    });
    const idx = STATE.apps.findIndex((a) => a.folder === folder);
    if (idx >= 0 && res.app) STATE.apps[idx] = res.app;
    renderApps();
    if (STATE.activeDetailFolder === folder && res.app) renderDetailModal(res.app);
    showToast(`已保存 VirusTotal 核验结果：${malicious}/${totalEngines}`, "success");
  } catch (e) {
    showToast(`保存失败: ${e.message}`, "error");
  }
}

function promptVtManual(folder) {
  const val = prompt("请输入 VirusTotal 官方页面显示的报毒比例（格式如 0/72 或 1/71）：", "0/72");
  if (!val) return;
  const m = val.trim().match(/^(\d+)\s*\/\s*(\d+)$/);
  if (!m) {
    showToast("格式错误，请输入如 0/72", "error");
    return;
  }
  recordVtManual(folder, parseInt(m[1], 10), parseInt(m[2], 10));
}

async function runVtUpload(folder, btnEl = null) {
  const ok = confirm("将把该主程序文件上传至 VirusTotal 云端进行多引擎公开扫描（文件需 ≤32MB），确认继续？");
  if (!ok) return;
  if (btnEl) {
    btnEl.disabled = true;
    btnEl.textContent = "上传中...";
  }
  try {
    const res = await api(`/api/apps/${encodeURIComponent(folder)}/vt-upload`, { method: "POST" });
    const idx = STATE.apps.findIndex((a) => a.folder === folder);
    if (idx >= 0 && res.app) STATE.apps[idx] = res.app;
    if (STATE.activeDetailFolder === folder && res.app) renderDetailModal(res.app);
    showToast("已上传至 VirusTotal 云端扫描队列，稍候再点查杀查看结果！", "success");
  } catch (e) {
    showToast(`上传失败: ${e.message}`, "error");
  } finally {
    if (btnEl) {
      btnEl.disabled = false;
      btnEl.textContent = "⬆ 上传文件扫描 (≤32MB)";
    }
  }
}

function openSettingsModal() {
  const cur = document.documentElement.getAttribute("data-theme") || "cyber";
  document.querySelectorAll("#themePicker .theme-chip").forEach((el) => {
    el.classList.toggle("active", el.dataset.themeVal === cur);
  });
  document.querySelectorAll("#langPicker .theme-chip").forEach((el) => {
    el.classList.toggle("active", el.dataset.langVal === getLang());
  });
  document.getElementById("settingsGithubToken").value = "";
  document.getElementById("tokenStatusHint").textContent = STATE.settings.has_github_token
    ? t("settings_gh_saved")
    : t("settings_gh_hint");
  document.getElementById("settingsVtKey").value = "";
  document.getElementById("vtKeyStatusHint").textContent = STATE.settings.has_vt_api_key
    ? t("settings_vt_saved")
    : t("settings_vt_hint");
  document.getElementById("settingsModal").classList.remove("hidden");
}

async function saveSettings(e) {
  e.preventDefault();
  const token = document.getElementById("settingsGithubToken").value.trim();
  const vtKey = document.getElementById("settingsVtKey").value.trim();
  const theme = document.documentElement.getAttribute("data-theme") || "cyber";
  const payload = { theme, language: getLang() };
  if (token) payload.github_token = token;
  if (vtKey) payload.virustotal_api_key = vtKey;
  try {
    const res = await api("/api/settings", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    STATE.settings = res.settings;
    closeModal("settingsModal");
    showToast(t("toast_settings_saved"), "success");
  } catch (err) {
    showToast(`${err.message}`, "error");
  }
}

function closeModal(id) {
  document.getElementById(id).classList.add("hidden");
}

function closeModalOnBackdrop(e, id) {
  if (e.target.id === id) {
    if (id === "detailModal") closeDetailModal();
    else closeModal(id);
  }
}

// ---------- Keyboard Shortcuts ----------
document.addEventListener("DOMContentLoaded", () => {
  const searchInput = document.getElementById("searchInput");
  searchInput.addEventListener("input", (e) => {
    STATE.search = e.target.value;
    renderApps();
  });

  document.addEventListener("keydown", (e) => {
    const launcherOpen = !document.getElementById("launcherOverlay").classList.contains("hidden");

    // Global Flow Launcher trigger: Ctrl+K or Alt+K (works anywhere except inside edit/ai/settings modals)
    if ((e.ctrlKey || e.metaKey || e.altKey) && e.key.toLowerCase() === "k" && !e.shiftKey) {
      if (_isEditingModalOpen()) return;
      e.preventDefault();
      if (launcherOpen) closeLauncher();
      else openLauncher();
      return;
    }

    if (launcherOpen) {
      handleLauncherGlobalKeydown(e);
      return;
    }

    if (e.key === "Escape") {
      if (!document.getElementById("lightbox").classList.contains("hidden")) {
        closeLightbox();
      } else if (!document.getElementById("mergeModal").classList.contains("hidden")) {
        closeModal("mergeModal");
      } else if (!document.getElementById("aiModal").classList.contains("hidden")) {
        closeModal("aiModal");
      } else if (!document.getElementById("editModal").classList.contains("hidden")) {
        closeModal("editModal");
      } else if (!document.getElementById("settingsModal").classList.contains("hidden")) {
        closeModal("settingsModal");
      } else if (!document.getElementById("detailModal").classList.contains("hidden")) {
        closeDetailModal();
      }
      return;
    }

    if (e.key === "/" && document.activeElement.tagName !== "INPUT" && document.activeElement.tagName !== "TEXTAREA") {
      e.preventDefault();
      searchInput.focus();
      searchInput.select();
    }
  });

  applyStaticI18n();
  initLauncherEvents();
  initMergeDropzone();
  loadData();
  startLiveHotReloadWatcher();
});

// ---------- Live Hot-Reload Watcher (CSS hot-swap + JS/HTML/Python reload) ----------
let _LIVE_SIG = null;

function _isEditingModalOpen() {
  return (
    !document.getElementById("editModal").classList.contains("hidden") ||
    !document.getElementById("aiModal").classList.contains("hidden") ||
    !document.getElementById("settingsModal").classList.contains("hidden") ||
    !document.getElementById("mergeModal").classList.contains("hidden") ||
    !document.getElementById("launcherManageView").classList.contains("hidden")
  );
}

function startLiveHotReloadWatcher() {
  const check = async () => {
    if (document.hidden) return;
    try {
      const sig = await api("/api/dev/version");
      if (!_LIVE_SIG) {
        _LIVE_SIG = sig;
        return;
      }
      // 1. CSS-only change -> live hot-swap stylesheet without page reload!
      if (sig.css !== _LIVE_SIG.css && sig.js === _LIVE_SIG.js && sig.html === _LIVE_SIG.html) {
        const link = document.querySelector('link[rel="stylesheet"][href*="/static/styles.css"]');
        if (link) link.href = `/static/styles.css?v=${sig.css}`;
        _LIVE_SIG.css = sig.css;
        showToast(t("toast_hot_css"));
        return;
      }
      // 2. Config JSON changed -> silently reload app data in place
      if (sig.config !== _LIVE_SIG.config && sig.js === _LIVE_SIG.js && sig.html === _LIVE_SIG.html && sig.boot_id === _LIVE_SIG.boot_id) {
        _LIVE_SIG.config = sig.config;
        loadData(true);
        showToast(t("toast_hot_cfg"));
        return;
      }
      // 3. Backend Python reloaded or HTML/JS changed
      if (sig.html !== _LIVE_SIG.html || sig.js !== _LIVE_SIG.js || sig.boot_id !== _LIVE_SIG.boot_id) {
        _LIVE_SIG = sig;
        if (_isEditingModalOpen()) {
          showToast(t("toast_hot_editing"));
        } else {
          showToast(t("toast_hot_reload"));
          setTimeout(() => location.reload(), 350);
        }
      }
    } catch {
      // Server may be momentarily restarting during Python hot-reload; retry on next tick
    }
  };
  setInterval(check, 2500);
}


/* ==========================================================================
   Flow Launcher Style Quick Command Palette & Custom Actions
   ========================================================================== */
const LAUNCHER = {
  mode: "apps", // "apps" | "actions" | "manage"
  query: "",
  savedAppQuery: "",
  selectedIdx: 0,
  selectedApp: null,
  results: [],
  actionsList: [],
  lastFocusedFieldId: "laExecutable",
  isComposing: false,
};

function initLauncherEvents() {
  const input = document.getElementById("launcherInput");
  if (!input) return;

  input.addEventListener("compositionstart", () => {
    LAUNCHER.isComposing = true;
  });
  input.addEventListener("compositionend", () => {
    LAUNCHER.isComposing = false;
    LAUNCHER.query = input.value;
    LAUNCHER.selectedIdx = 0;
    renderLauncherView();
  });
  input.addEventListener("input", () => {
    if (LAUNCHER.isComposing) return;
    LAUNCHER.query = input.value;
    LAUNCHER.selectedIdx = 0;
    renderLauncherView();
  });

  // Track last focused input inside custom action form for clickable {var} insertion
  ["laExecutable", "laArgs", "laCwd", "laUrl", "laText", "laSubtitle"].forEach((id) => {
    const el = document.getElementById(id);
    if (el) {
      el.addEventListener("focus", () => {
        LAUNCHER.lastFocusedFieldId = id;
      });
    }
  });
}

function openLauncher(initialQuery = "") {
  const overlay = document.getElementById("launcherOverlay");
  const input = document.getElementById("launcherInput");
  LAUNCHER.mode = "apps";
  LAUNCHER.selectedApp = null;
  LAUNCHER.query = initialQuery;
  LAUNCHER.savedAppQuery = initialQuery;
  LAUNCHER.selectedIdx = 0;

  overlay.classList.remove("hidden");
  document.getElementById("launcherManageView").classList.add("hidden");
  document.getElementById("launcherListView").classList.remove("hidden");
  document.getElementById("btnLauncherManageActions").classList.remove("active");
  document.getElementById("launcherAppChip").classList.add("hidden");
  document.getElementById("launcherLead").classList.remove("hidden");

  input.value = initialQuery;
  input.disabled = false;
  input.placeholder = t("launcher_ph_apps");

  renderLauncherView();
  requestAnimationFrame(() => {
    input.focus();
    input.select();
  });
}

function closeLauncher() {
  document.getElementById("launcherOverlay").classList.add("hidden");
  LAUNCHER.mode = "apps";
  LAUNCHER.selectedApp = null;
}

function closeLauncherOnBackdrop(e) {
  if (e.target.id === "launcherOverlay") closeLauncher();
}

function enterLauncherActionMode(app) {
  if (!app) return;
  const input = document.getElementById("launcherInput");
  LAUNCHER.savedAppQuery = LAUNCHER.query;
  LAUNCHER.mode = "actions";
  LAUNCHER.selectedApp = app;
  LAUNCHER.query = "";
  LAUNCHER.selectedIdx = 0;

  document.getElementById("launcherManageView").classList.add("hidden");
  document.getElementById("launcherListView").classList.remove("hidden");
  document.getElementById("btnLauncherManageActions").classList.remove("active");

  const chip = document.getElementById("launcherAppChip");
  const chipIcon = document.getElementById("launcherChipIcon");
  const chipName = document.getElementById("launcherChipName");
  chipIcon.innerHTML = app.icon_url
    ? `<img src="${esc(app.icon_url)}" alt="" />`
    : `<span>${esc((app.name || "?")[0].toUpperCase())}</span>`;
  chipName.textContent = app.name || app.folder;
  chip.classList.remove("hidden");
  document.getElementById("launcherLead").classList.add("hidden");

  input.disabled = false;
  input.value = "";
  input.placeholder = t("launcher_ph_actions");
  renderLauncherView();
  requestAnimationFrame(() => input.focus());
}

function exitLauncherActionMode() {
  const input = document.getElementById("launcherInput");
  LAUNCHER.mode = "apps";
  LAUNCHER.selectedApp = null;
  LAUNCHER.query = LAUNCHER.savedAppQuery || "";
  LAUNCHER.selectedIdx = 0;

  document.getElementById("launcherAppChip").classList.add("hidden");
  document.getElementById("launcherLead").classList.remove("hidden");
  document.getElementById("launcherManageView").classList.add("hidden");
  document.getElementById("launcherListView").classList.remove("hidden");
  document.getElementById("btnLauncherManageActions").classList.remove("active");

  input.disabled = false;
  input.value = LAUNCHER.query;
  input.placeholder = t("launcher_ph_apps");
  renderLauncherView();
  requestAnimationFrame(() => {
    input.focus();
    input.setSelectionRange(input.value.length, input.value.length);
  });
}

function toggleLauncherManageView(forceState = null) {
  const toManage = forceState !== null ? forceState : LAUNCHER.mode !== "manage";
  const manageEl = document.getElementById("launcherManageView");
  const listEl = document.getElementById("launcherListView");
  const btn = document.getElementById("btnLauncherManageActions");
  const input = document.getElementById("launcherInput");

  if (toManage) {
    LAUNCHER.mode = "manage";
    manageEl.classList.remove("hidden");
    listEl.classList.add("hidden");
    btn.classList.add("active");
    input.disabled = true;
    renderExistingLauncherActions();
    renderLauncherFooter();
  } else {
    if (LAUNCHER.selectedApp) {
      enterLauncherActionMode(LAUNCHER.selectedApp);
    } else {
      exitLauncherActionMode();
    }
  }
}

// ---------- Fuzzy & Acronym Scoring (Flow Launcher style) ----------
function _extractAcronym(text) {
  if (!text) return "";
  // Words split by space/dash/underscore OR CamelCase boundaries (e.g. KuroCat -> kc, ScreenToGif -> stg)
  const parts = String(text)
    .replace(/([a-z0-9])([A-Z])/g, "$1 $2")
    .split(/[\s\-_.:/\\()]+/)
    .filter(Boolean);
  return parts.map((p) => p[0]).join("").toLowerCase();
}

function _fuzzySubseqScore(target, query) {
  let ti = 0;
  let qi = 0;
  let streak = 0;
  let score = 0;
  let firstHit = -1;
  while (ti < target.length && qi < query.length) {
    if (target[ti] === query[qi]) {
      if (firstHit < 0) firstHit = ti;
      streak += 1;
      score += 10 + streak * 4;
      if (ti === 0 || /[\s\-_./\\]/.test(target[ti - 1])) score += 8;
      qi += 1;
    } else {
      streak = 0;
    }
    ti += 1;
  }
  if (qi < query.length) return 0;
  // Penalize wide gaps
  return Math.max(1, score - Math.min(25, firstHit));
}

function scoreLauncherApp(app, rawQuery) {
  const q = rawQuery.trim().toLowerCase();
  const usageBoost =
    Math.min(40, (app.launch_count || 0) * 6) +
    (app.favorite ? 18 : 0) +
    (app.exe_path ? 6 : 0);

  if (!q) {
    return 100 + usageBoost;
  }

  const name = (app.name || "").toLowerCase();
  const folder = (app.folder || "").toLowerCase();
  const exeName = (app.exe_rel || "").split(/[\\/]/).pop().toLowerCase();
  const exeStem = exeName.replace(/\.(exe|bat|cmd)$/i, "");
  const subtitle = (getAppLoc(app, "subtitle") || "").toLowerCase();
  const tags = getAppLocList(app, "tags").join(" ").toLowerCase();
  const allLangText = getAppAllLangText(app).toLowerCase();
  const members = (app.member_exes || []).join(" ").toLowerCase();

  let best = 0;

  // 1. Exact match
  if (name === q || folder === q || exeStem === q) best = Math.max(best, 1000);

  // 2. Prefix match (strongest practical match like Flow Launcher)
  if (name.startsWith(q)) best = Math.max(best, 860 - Math.min(80, name.length - q.length));
  if (exeStem && exeStem.startsWith(q)) best = Math.max(best, 840 - Math.min(80, exeStem.length - q.length));
  if (folder.startsWith(q)) best = Math.max(best, 820 - Math.min(80, folder.length - q.length));

  // 3. Acronym match (e.g., "dc" -> Double Commander, "kc" -> KuroCat, "stg" -> ScreenToGif)
  const acName = _extractAcronym(app.name || "");
  const acExe = _extractAcronym(exeStem);
  if (acName && acName.startsWith(q)) best = Math.max(best, 760 - Math.min(40, acName.length - q.length));
  if (acExe && acExe.startsWith(q)) best = Math.max(best, 740 - Math.min(40, acExe.length - q.length));

  // 4. Substring match (including all zh/en/ja localized descriptions!)
  const idxName = name.indexOf(q);
  if (idxName >= 0) best = Math.max(best, 660 - Math.min(80, idxName * 4));
  const idxExe = exeStem.indexOf(q);
  if (idxExe >= 0) best = Math.max(best, 640 - Math.min(80, idxExe * 4));
  const idxFolder = folder.indexOf(q);
  if (idxFolder >= 0) best = Math.max(best, 620 - Math.min(80, idxFolder * 4));
  if (members.includes(q)) best = Math.max(best, 560);
  if (tags.includes(q)) best = Math.max(best, 500);
  if (subtitle.includes(q)) best = Math.max(best, 460);
  if (allLangText.includes(q)) best = Math.max(best, 430);

  // 5. Fuzzy subsequence match
  if (best === 0 && q.length >= 2) {
    const fz = Math.max(
      _fuzzySubseqScore(name, q),
      _fuzzySubseqScore(exeStem, q),
      _fuzzySubseqScore(folder, q)
    );
    if (fz > 0) best = 240 + fz;
  }

  // Multi-word space-separated query fallback
  if (best === 0 && q.includes(" ")) {
    const words = q.split(/\s+/).filter(Boolean);
    const hay = `${name} ${folder} ${exeName} ${members} ${subtitle} ${tags} ${allLangText}`;
    if (words.every((w) => hay.includes(w))) {
      best = 420;
    }
  }

  if (best <= 0) return 0;
  return best + usageBoost;
}

function highlightMatch(text, query) {
  const safe = esc(text || "");
  const q = (query || "").trim();
  if (!q) return safe;
  const lowText = String(text || "").toLowerCase();
  const lowQ = q.toLowerCase();
  const idx = lowText.indexOf(lowQ);
  if (idx >= 0) {
    return (
      esc(text.slice(0, idx)) +
      `<mark>${esc(text.slice(idx, idx + q.length))}</mark>` +
      esc(text.slice(idx + q.length))
    );
  }
  return safe;
}

function _renderTemplatePreview(tpl, app) {
  if (!tpl) return "";
  const exePath = app.exe_path || "";
  const exeName = exePath ? exePath.split(/[\\/]/).pop() : "";
  const dir = app.path || "";
  const vars = {
    exe: exePath,
    exe_name: exeName,
    dir,
    path: dir,
    folder: app.folder || "",
    name: app.name || app.folder || "",
    version: app.local_version || "",
    homepage: app.homepage || app.repo_url || "",
    repo_url: app.repo_url || app.homepage || "",
  };
  return String(tpl).replace(/\{([a-z_]+)\}/g, (m, k) => (k in vars ? vars[k] : m));
}

function buildActionsForApp(app) {
  const actions = [];
  const hasExe = Boolean(app.exe_path);
  const hasHomepage = Boolean(app.homepage || app.repo_url);
  const hasRepo = Boolean(app.repo_url || app.homepage);

  // Built-in core actions
  actions.push({
    id: "__builtin_launch",
    builtin: true,
    icon: "▶",
    name: t("la_act_launch", { name: app.name }),
    subtitle: app.exe_rel ? t("la_act_launch_sub", { exe: app.exe_rel }) : t("la_act_launch_sub_def"),
    shortcut: "Enter",
    keywords: ["run", "launch", "start", "open", "exec", "运行", "启动", "打开", "起動"],
    disabled: !hasExe,
    exec: () => {
      closeLauncher();
      launchApp(app.folder);
    },
  });

  actions.push({
    id: "__builtin_open_dc",
    builtin: true,
    icon: "📂",
    name: t("la_act_dc"),
    subtitle: app.path,
    shortcut: "Ctrl+Enter",
    keywords: ["dc", "double", "doublecmd", "commander", "dir", "folder", "目录", "位置", "フォルダ"],
    exec: () => {
      closeLauncher();
      openFolder(app.folder, "doublecmd");
    },
  });

  actions.push({
    id: "__builtin_open_explorer",
    builtin: true,
    icon: "🗂️",
    name: t("la_act_explorer"),
    subtitle: app.exe_path ? t("la_act_explorer_sub", { exe: app.exe_rel || app.folder }) : app.path,
    shortcut: "Ctrl+Shift+Enter",
    keywords: ["explorer", "exp", "win", "folder", "dir", "reveal", "资源管理器", "位置", "目录", "エクスプローラー"],
    exec: () => {
      closeLauncher();
      openFolder(app.folder, "explorer");
    },
  });

  actions.push({
    id: "__builtin_check_update",
    builtin: true,
    icon: "🔄",
    name: t("la_act_check"),
    subtitle: app.local_version ? t("la_act_check_sub", { ver: app.local_version }) : t("la_act_check_sub_none"),
    shortcut: "Ctrl+U",
    keywords: ["check", "update", "version", "ver", "检查", "更新", "版本", "確認"],
    exec: () => {
      closeLauncher();
      checkSingleUpdate(app.folder);
    },
  });

  if (app.auto_update_supported) {
    const isHot = app.update_status === "update_available";
    actions.push({
      id: "__builtin_auto_update",
      builtin: true,
      icon: "⚡",
      name: isHot ? t("la_act_auto_hot", { ver: app.latest_version }) : t("la_act_auto"),
      subtitle: getAutoUpdateNotes(app) || t("la_act_auto_sub_def"),
      badge: isHot ? "NEW" : "AUTO",
      badgeClass: isHot ? "hot" : "auto",
      shortcut: "Ctrl+Shift+U",
      keywords: ["auto", "upgrade", "update", "install", "自动更新", "升级", "更新", "自動更新"],
      exec: () => {
        closeLauncher();
        triggerAutoUpdate(app.folder);
      },
    });
  }

  actions.push({
    id: "__builtin_vt_scan",
    builtin: true,
    icon: "🛡️",
    name: t("la_act_vt"),
    subtitle: t("la_act_vt_sub"),
    keywords: ["vt", "virus", "scan", "defender", "security", "安全", "查杀", "杀毒", "検査"],
    disabled: !hasExe,
    exec: () => {
      closeLauncher();
      runVtScan(app.folder, null, "local");
    },
  });

  actions.push({
    id: "__builtin_copy_path",
    builtin: true,
    icon: "📋",
    name: hasExe ? t("la_act_copy_exe") : t("la_act_copy_dir"),
    subtitle: app.exe_path || app.path,
    keywords: ["copy", "path", "clipboard", "exe", "复制", "路径", "コピー"],
    exec: async () => {
      const target = app.exe_path || app.path || "";
      try {
        await navigator.clipboard.writeText(target);
        showToast(t("toast_copied", { val: target }), "success");
      } catch {
        showToast(t("toast_copy_fail"), "error");
      }
      closeLauncher();
    },
  });

  actions.push({
    id: "__builtin_detail",
    builtin: true,
    icon: "🔎",
    name: t("la_act_detail"),
    subtitle: t("la_act_detail_sub"),
    keywords: ["detail", "info", "edit", "详情", "编辑", "詳細"],
    exec: () => {
      closeLauncher();
      openDetail(app.folder);
    },
  });

  // Custom & config actions
  for (const act of STATE.launcherActions || []) {
    const cond = act.only_when || "always";
    if (cond === "has_exe" && !hasExe) continue;
    if (cond === "has_homepage" && !hasHomepage) continue;
    if (cond === "has_repo" && !hasRepo) continue;

    const actName = getActionLoc(act, "name");
    const actSub = getActionLoc(act, "subtitle");
    actions.push({
      id: act.id,
      builtin: false,
      source: act.source || "user",
      icon: act.icon || "⚡",
      name: actName,
      subtitle: _renderTemplatePreview(
        actSub || (act.type === "url" ? act.url : act.type === "copy" ? act.text : `${act.executable} ${act.args || ""}`),
        app
      ),
      badge: act.source === "user" ? t("la_badge_user") : t("la_badge_config"),
      badgeClass: "custom",
      keywords: [...(act.keywords || []), act.type || "", act.executable || "", act.name || ""],
      exec: () => executeCustomLauncherAction(app, act),
    });
  }

  // Always offer quick jump to add custom action
  actions.push({
    id: "__builtin_add_action",
    builtin: true,
    icon: "➕",
    name: t("la_act_add"),
    subtitle: t("la_act_add_sub"),
    keywords: ["add", "new", "custom", "action", "manage", "添加", "新增", "自定义", "追加"],
    exec: () => {
      toggleLauncherManageView(true);
    },
  });

  return actions;
}

async function executeCustomLauncherAction(app, act) {
  closeLauncher();
  try {
    const res = await api(`/api/apps/${encodeURIComponent(app.folder)}/run-action`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ action_id: act.id }),
    });
    if (res.type === "url" && res.url) {
      window.open(res.url, "_blank", "noopener");
      showToast(`已打开: ${act.name}`, "success");
    } else if (res.type === "copy" && res.text !== undefined) {
      await navigator.clipboard.writeText(res.text);
      showToast(`已复制: ${res.text}`, "success");
    } else {
      showToast(res.message || `已执行: ${act.name}`, "success");
    }
  } catch (e) {
    showToast(e.message, "error");
  }
}

function renderLauncherView() {
  if (LAUNCHER.mode === "manage") {
    renderLauncherFooter();
    return;
  }

  const listEl = document.getElementById("launcherList");
  const q = LAUNCHER.query.trim();

  if (LAUNCHER.mode === "apps") {
    const scored = [];
    for (const app of STATE.apps) {
      const s = scoreLauncherApp(app, q);
      if (s > 0) scored.push({ app, score: s });
    }
    scored.sort((a, b) => b.score - a.score || (a.app.name || "").localeCompare(b.app.name || "", "zh-CN"));
    LAUNCHER.results = scored.slice(0, 24).map((x) => x.app);

    if (LAUNCHER.selectedIdx >= LAUNCHER.results.length) {
      LAUNCHER.selectedIdx = Math.max(0, LAUNCHER.results.length - 1);
    }

    if (!LAUNCHER.results.length) {
      listEl.innerHTML = `<div class="launcher-empty">${esc(t("launcher_empty_apps", { q }))}</div>`;
      renderLauncherFooter();
      return;
    }

    listEl.innerHTML = LAUNCHER.results
      .map((app, idx) => {
        const selected = idx === LAUNCHER.selectedIdx ? "selected" : "";
        const iconHtml = app.icon_url
          ? `<img src="${esc(app.icon_url)}" alt="" />`
          : `<span>${esc((app.name || "?")[0].toUpperCase())}</span>`;
        const verTag = app.local_version ? `<span class="launcher-mini-tag">v${esc(app.local_version)}</span>` : "";
        const updTag =
          app.update_status === "update_available"
            ? `<span class="launcher-mini-tag hot">NEW v${esc(app.latest_version)}</span>`
            : "";
        const autoTag = app.auto_update_supported
          ? `<span class="launcher-mini-tag auto" title="${esc(t("btn_auto_upd_title"))}">⚡</span>`
          : "";
        const subParts = [app.exe_rel || app.folder, getAppLoc(app, "subtitle")].filter(Boolean).join(" · ");
        const rankHint = idx < 9 ? `<span class="launcher-kbd-hint">${idx === 0 ? "↵" : `Alt+${idx + 1}`}</span>` : "";

        return `
          <div class="launcher-row ${selected}"
               data-lidx="${idx}"
               onclick="onLauncherAppRowClick(event, ${idx})"
               oncontextmenu="onLauncherAppRowContext(event, ${idx})"
               onmousemove="onLauncherRowHover(${idx})">
            <div class="launcher-row-icon">${iconHtml}</div>
            <div class="launcher-row-main">
              <div class="launcher-row-title-line">
                <span class="launcher-row-title">${highlightMatch(app.name, q)}</span>
                ${verTag}${updTag}${autoTag}
              </div>
              <div class="launcher-row-sub">${esc(subParts)}</div>
            </div>
            <div class="launcher-row-right">
              <button type="button" class="launcher-quick-btn" title="${esc(t("la_act_dc"))} (Ctrl+Enter)" onclick="event.stopPropagation(); launcherQuickOp(${idx}, 'dc')">DC</button>
              <button type="button" class="launcher-quick-btn" title="${esc(t("la_act_explorer"))} (Ctrl+Shift+Enter)" onclick="event.stopPropagation(); launcherQuickOp(${idx}, 'explorer')">📁</button>
              <button type="button" class="launcher-quick-btn" title="${esc(t("la_hint_menu"))} (Tab)" onclick="event.stopPropagation(); enterLauncherActionMode(LAUNCHER.results[${idx}])">⋯</button>
              ${rankHint}
            </div>
          </div>
        `;
      })
      .join("");
  } else if (LAUNCHER.mode === "actions" && LAUNCHER.selectedApp) {
    const allActions = buildActionsForApp(LAUNCHER.selectedApp);
    const lowQ = q.toLowerCase();
    LAUNCHER.actionsList = !lowQ
      ? allActions
      : allActions.filter((act) => {
          const hay = [act.name, act.subtitle, ...(act.keywords || [])].join(" ").toLowerCase();
          return hay.includes(lowQ) || _fuzzySubseqScore(hay, lowQ) > 0;
        });

    if (LAUNCHER.selectedIdx >= LAUNCHER.actionsList.length) {
      LAUNCHER.selectedIdx = Math.max(0, LAUNCHER.actionsList.length - 1);
    }

    if (!LAUNCHER.actionsList.length) {
      listEl.innerHTML = `<div class="launcher-empty">${esc(t("launcher_empty_actions", { q }))}</div>`;
      renderLauncherFooter();
      return;
    }

    listEl.innerHTML = LAUNCHER.actionsList
      .map((act, idx) => {
        const selected = idx === LAUNCHER.selectedIdx ? "selected" : "";
        const badgeHtml = act.badge
          ? `<span class="launcher-mini-tag ${esc(act.badgeClass || "")}">${esc(act.badge)}</span>`
          : "";
        const hint = act.shortcut
          ? `<span class="launcher-kbd-hint">${esc(act.shortcut)}</span>`
          : idx < 9
            ? `<span class="launcher-kbd-hint">Alt+${idx + 1}</span>`
            : "";
        return `
          <div class="launcher-row ${selected}"
               data-lidx="${idx}"
               style="${act.disabled ? "opacity:0.48" : ""}"
               onclick="executeLauncherActionAt(${idx})"
               onmousemove="onLauncherRowHover(${idx})">
            <div class="launcher-row-icon"><span>${esc(act.icon || "⚡")}</span></div>
            <div class="launcher-row-main">
              <div class="launcher-row-title-line">
                <span class="launcher-row-title">${highlightMatch(act.name, q)}</span>
                ${badgeHtml}
              </div>
              <div class="launcher-row-sub">${esc(act.subtitle || "")}</div>
            </div>
            <div class="launcher-row-right">${hint}</div>
          </div>
        `;
      })
      .join("");
  }

  renderLauncherFooter();
  scrollLauncherSelectedIntoView();
}

function renderLauncherFooter() {
  const footer = document.getElementById("launcherFooter");
  if (!footer) return;
  if (LAUNCHER.mode === "apps") {
    footer.innerHTML = `
      <div class="launcher-hints-group">
        <span class="launcher-hint-item"><kbd>Enter</kbd> ${esc(t("la_hint_run"))}</span>
        <span class="launcher-hint-item"><kbd>↑↓</kbd> ${esc(t("la_hint_move"))}</span>
        <span class="launcher-hint-item"><kbd>Tab</kbd> / <kbd>⇧Enter</kbd> ${esc(t("la_hint_menu"))}</span>
        <span class="launcher-hint-item"><kbd>Ctrl+↵</kbd> ${esc(t("la_hint_dc"))}</span>
        <span class="launcher-hint-item"><kbd>Ctrl+⇧↵</kbd> ${esc(t("la_hint_exp"))}</span>
        <span class="launcher-hint-item"><kbd>Ctrl+U</kbd> ${esc(t("la_hint_upd"))}</span>
      </div>
      <div class="launcher-hints-group">
        <span class="launcher-hint-item"><kbd>Alt+1~9</kbd> ${esc(t("la_hint_jump"))}</span>
        <span class="launcher-hint-item"><kbd>Esc</kbd> ${esc(t("la_hint_close"))}</span>
      </div>
    `;
  } else if (LAUNCHER.mode === "actions") {
    footer.innerHTML = `
      <div class="launcher-hints-group">
        <span class="launcher-hint-item"><kbd>Enter</kbd> ${esc(t("la_hint_exec"))}</span>
        <span class="launcher-hint-item"><kbd>↑↓</kbd> ${esc(t("la_hint_move"))}</span>
        <span class="launcher-hint-item"><kbd>Backspace</kbd> / <kbd>←</kbd> ${esc(t("la_hint_back"))}</span>
      </div>
      <div class="launcher-hints-group">
        <span class="launcher-hint-item"><kbd>Esc</kbd> ${esc(t("la_hint_return"))}</span>
      </div>
    `;
  } else {
    footer.innerHTML = `
      <div class="launcher-hints-group">
        <span class="launcher-hint-item">${esc(t("la_hint_manage_tip"))}</span>
      </div>
      <div class="launcher-hints-group">
        <span class="launcher-hint-item"><kbd>Esc</kbd> ${esc(t("la_hint_return"))}</span>
      </div>
    `;
  }
}

function scrollLauncherSelectedIntoView() {
  const row = document.querySelector(`#launcherList .launcher-row[data-lidx="${LAUNCHER.selectedIdx}"]`);
  if (row) row.scrollIntoView({ block: "nearest" });
}

function _updateLauncherSelectionClass(newIdx) {
  const listEl = document.getElementById("launcherList");
  const prev = listEl.querySelector(".launcher-row.selected");
  if (prev) prev.classList.remove("selected");
  LAUNCHER.selectedIdx = newIdx;
  const next = listEl.querySelector(`.launcher-row[data-lidx="${newIdx}"]`);
  if (next) next.classList.add("selected");
}

function onLauncherRowHover(idx) {
  if (idx !== LAUNCHER.selectedIdx) {
    _updateLauncherSelectionClass(idx);
  }
}

function onLauncherAppRowClick(e, idx) {
  const app = LAUNCHER.results[idx];
  if (!app) return;
  if (e.shiftKey) {
    enterLauncherActionMode(app);
    return;
  }
  closeLauncher();
  if (app.exe_path) launchApp(app.folder);
  else openFolder(app.folder, "auto");
}

function onLauncherAppRowContext(e, idx) {
  e.preventDefault();
  const app = LAUNCHER.results[idx];
  if (app) enterLauncherActionMode(app);
}

function launcherQuickOp(idx, op) {
  const app = LAUNCHER.results[idx];
  if (!app) return;
  closeLauncher();
  if (op === "dc") openFolder(app.folder, "doublecmd");
  else if (op === "explorer") openFolder(app.folder, "explorer");
  else if (op === "check") checkSingleUpdate(app.folder);
  else if (op === "auto") {
    if (app.auto_update_supported) triggerAutoUpdate(app.folder);
    else showToast(`${app.name} 暂未配置自动更新配方，已转为检查版本`, "info"), checkSingleUpdate(app.folder);
  }
}

function executeLauncherActionAt(idx) {
  const act = LAUNCHER.actionsList[idx];
  if (!act) return;
  if (act.disabled) {
    showToast("该应用未配置可执行程序，无法执行此操作", "error");
    return;
  }
  act.exec();
}

function handleLauncherGlobalKeydown(e) {
  if (LAUNCHER.isComposing || e.isComposing || e.keyCode === 229) return;

  if (e.key === "Escape") {
    e.preventDefault();
    if (LAUNCHER.mode === "manage") toggleLauncherManageView(false);
    else if (LAUNCHER.mode === "actions") exitLauncherActionMode();
    else closeLauncher();
    return;
  }

  // In Manage mode, let normal form inputs handle typing/Enter
  if (LAUNCHER.mode === "manage") return;

  const input = document.getElementById("launcherInput");
  const total = LAUNCHER.mode === "apps" ? LAUNCHER.results.length : LAUNCHER.actionsList.length;

  // Alt+1 .. Alt+9 quick jump (Flow Launcher classic)
  if (e.altKey && !e.ctrlKey && !e.metaKey && /^[1-9]$/.test(e.key)) {
    const idx = parseInt(e.key, 10) - 1;
    if (idx < total) {
      e.preventDefault();
      if (LAUNCHER.mode === "apps") {
        const app = LAUNCHER.results[idx];
        closeLauncher();
        if (app.exe_path) launchApp(app.folder);
        else openFolder(app.folder, "auto");
      } else {
        executeLauncherActionAt(idx);
      }
    }
    return;
  }

  // Up / Down navigation (also Ctrl+P / Ctrl+N)
  if (e.key === "ArrowDown" || (e.ctrlKey && e.key.toLowerCase() === "n")) {
    e.preventDefault();
    if (total > 0) {
      _updateLauncherSelectionClass((LAUNCHER.selectedIdx + 1) % total);
      scrollLauncherSelectedIntoView();
    }
    return;
  }
  if (e.key === "ArrowUp" || (e.ctrlKey && e.key.toLowerCase() === "p")) {
    e.preventDefault();
    if (total > 0) {
      _updateLauncherSelectionClass((LAUNCHER.selectedIdx - 1 + total) % total);
      scrollLauncherSelectedIntoView();
    }
    return;
  }

  // Mode-specific keys
  if (LAUNCHER.mode === "apps") {
    const curApp = LAUNCHER.results[LAUNCHER.selectedIdx];

    // Tab / Shift+Enter / ArrowRight (at end of input) -> Open Action Menu
    if (
      e.key === "Tab" ||
      (e.key === "Enter" && e.shiftKey && !e.ctrlKey) ||
      (e.key === "ArrowRight" && input.selectionStart === input.value.length && input.selectionEnd === input.value.length)
    ) {
      if (curApp) {
        e.preventDefault();
        enterLauncherActionMode(curApp);
      }
      return;
    }

    // Ctrl+Shift+Enter -> Windows Explorer
    if (e.key === "Enter" && e.ctrlKey && e.shiftKey) {
      e.preventDefault();
      if (curApp) launcherQuickOp(LAUNCHER.selectedIdx, "explorer");
      return;
    }

    // Ctrl+Enter -> Double Commander
    if (e.key === "Enter" && e.ctrlKey && !e.shiftKey) {
      e.preventDefault();
      if (curApp) launcherQuickOp(LAUNCHER.selectedIdx, "dc");
      return;
    }

    // Ctrl+U / Ctrl+Shift+U -> Check update / Auto-update
    if (e.ctrlKey && e.key.toLowerCase() === "u") {
      e.preventDefault();
      if (curApp) launcherQuickOp(LAUNCHER.selectedIdx, e.shiftKey ? "auto" : "check");
      return;
    }

    // Plain Enter -> Run the selected item (defaults to #1!)
    if (e.key === "Enter") {
      e.preventDefault();
      if (curApp) {
        closeLauncher();
        if (curApp.exe_path) launchApp(curApp.folder);
        else openFolder(curApp.folder, "auto");
      }
      return;
    }
  } else if (LAUNCHER.mode === "actions") {
    // Backspace when input empty or ArrowLeft at position 0 -> back to apps
    if (
      (e.key === "Backspace" && input.value === "") ||
      (e.key === "ArrowLeft" && input.selectionStart === 0 && input.selectionEnd === 0)
    ) {
      e.preventDefault();
      exitLauncherActionMode();
      return;
    }

    if (e.key === "Enter") {
      e.preventDefault();
      executeLauncherActionAt(LAUNCHER.selectedIdx);
      return;
    }
  }
}

// ---------- Custom Action Manager ----------
function renderExistingLauncherActions() {
  const box = document.getElementById("launcherExistingActions");
  const list = STATE.launcherActions || [];
  if (!list.length) {
    box.innerHTML = `<div class="form-hint">${esc(t("la_no_actions"))}</div>`;
    return;
  }
  box.innerHTML = list
    .map((a) => {
      const isUser = a.source === "user";
      const actName = getActionLoc(a, "name");
      const summary =
        a.type === "url"
          ? a.url
          : a.type === "copy"
            ? `Copy: ${a.text}`
            : `${a.executable}${a.args ? " " + a.args : ""}${a.run_as_admin ? " [UAC]" : ""}`;
      return `
        <div class="la-item-card">
          <div class="la-item-left">
            <span class="la-item-icon">${esc(a.icon || "⚡")}</span>
            <div class="la-item-info">
              <div class="la-item-name">
                <span>${esc(actName)}</span>
                <span class="launcher-mini-tag ${isUser ? "custom" : ""}">${esc(isUser ? t("la_badge_user") : t("la_badge_config"))}</span>
              </div>
              <div class="la-item-cmd">${esc(summary)}</div>
            </div>
          </div>
          <div class="la-item-btns">
            <button type="button" class="btn btn-ghost btn-sm" onclick="editLauncherAction('${esc(a.id)}')">${esc(isUser ? t("la_btn_edit") : t("la_btn_fork"))}</button>
            ${isUser ? `<button type="button" class="btn btn-ghost btn-sm" style="color:var(--danger)" onclick="deleteCustomLauncherAction('${esc(a.id)}')">${esc(t("la_btn_del"))}</button>` : ""}
          </div>
        </div>
      `;
    })
    .join("");
}

function onLauncherActionTypeChange() {
  const t = document.getElementById("laType").value;
  document.getElementById("laFieldCommand").classList.toggle("hidden", t !== "command");
  document.getElementById("laFieldUrl").classList.toggle("hidden", t !== "url");
  document.getElementById("laFieldCopy").classList.toggle("hidden", t !== "copy");
}

function resetLauncherActionForm() {
  document.getElementById("laEditId").value = "";
  document.getElementById("laFormTitle").textContent = "➕ 新增自定义 Action";
  document.getElementById("laSubmitBtn").textContent = "保存自定义 Action";
  document.getElementById("laName").value = "";
  document.getElementById("laIcon").value = "⚡";
  document.getElementById("laType").value = "command";
  document.getElementById("laOnlyWhen").value = "always";
  document.getElementById("laExecutable").value = "";
  document.getElementById("laArgs").value = "";
  document.getElementById("laCwd").value = "{dir}";
  document.getElementById("laUrl").value = "";
  document.getElementById("laText").value = "";
  document.getElementById("laSubtitle").value = "";
  document.getElementById("laKeywords").value = "";
  document.getElementById("laRunAdmin").checked = false;
  document.getElementById("laTerminal").checked = false;
  onLauncherActionTypeChange();
}

function editLauncherAction(actionId) {
  const act = (STATE.launcherActions || []).find((a) => a.id === actionId);
  if (!act) return;
  document.getElementById("laEditId").value = act.id;
  document.getElementById("laFormTitle").textContent = `✏️ 编辑 Action · ${act.name}`;
  document.getElementById("laSubmitBtn").textContent = "保存修改";
  document.getElementById("laName").value = act.name || "";
  document.getElementById("laIcon").value = act.icon || "⚡";
  document.getElementById("laType").value = act.type || "command";
  document.getElementById("laOnlyWhen").value = act.only_when || "always";
  document.getElementById("laExecutable").value = act.executable || "";
  document.getElementById("laArgs").value = act.args || "";
  document.getElementById("laCwd").value = act.cwd || "{dir}";
  document.getElementById("laUrl").value = act.url || "";
  document.getElementById("laText").value = act.text || "";
  document.getElementById("laSubtitle").value = act.subtitle || "";
  document.getElementById("laKeywords").value = (act.keywords || []).join(", ");
  document.getElementById("laRunAdmin").checked = Boolean(act.run_as_admin);
  document.getElementById("laTerminal").checked = Boolean(act.terminal);
  onLauncherActionTypeChange();
  document.getElementById("laName").focus();
}

function applyLauncherActionPreset(preset) {
  resetLauncherActionForm();
  if (preset === "vscode") {
    document.getElementById("laName").value = "用 VS Code 打开目录";
    document.getElementById("laIcon").value = "📝";
    document.getElementById("laType").value = "command";
    document.getElementById("laExecutable").value = "code";
    document.getElementById("laArgs").value = '"{dir}"';
    document.getElementById("laSubtitle").value = "在 VS Code 中打开 {dir}";
    document.getElementById("laKeywords").value = "vscode, code, edit, 编辑";
  } else if (preset === "cmd") {
    document.getElementById("laName").value = "在此处打开 CMD";
    document.getElementById("laIcon").value = "⬛";
    document.getElementById("laType").value = "command";
    document.getElementById("laExecutable").value = "cmd.exe";
    document.getElementById("laArgs").value = '/K cd /d "{dir}"';
    document.getElementById("laTerminal").checked = true;
    document.getElementById("laSubtitle").value = "在 {dir} 启动命令提示符";
    document.getElementById("laKeywords").value = "cmd, dos, shell, 命令行";
  } else if (preset === "google") {
    document.getElementById("laName").value = "Google 搜索该软件";
    document.getElementById("laIcon").value = "🔍";
    document.getElementById("laType").value = "url";
    document.getElementById("laUrl").value = "https://www.google.com/search?q={name}";
    document.getElementById("laSubtitle").value = "搜索 {name} 相关资料";
    document.getElementById("laKeywords").value = "google, search, 搜索";
  } else if (preset === "copy_cd") {
    document.getElementById("laName").value = "复制 cd 进入目录命令";
    document.getElementById("laIcon").value = "📋";
    document.getElementById("laType").value = "copy";
    document.getElementById("laText").value = 'cd /d "{dir}"';
    document.getElementById("laSubtitle").value = '复制 cd /d "{dir}"';
    document.getElementById("laKeywords").value = "cd, copy, dir, 复制";
  }
  onLauncherActionTypeChange();
}

function insertLauncherVar(v) {
  const t = document.getElementById("laType").value;
  let targetId = LAUNCHER.lastFocusedFieldId;
  if (t === "url" && targetId !== "laUrl" && targetId !== "laSubtitle") targetId = "laUrl";
  if (t === "copy" && targetId !== "laText" && targetId !== "laSubtitle") targetId = "laText";
  const el = document.getElementById(targetId) || document.getElementById("laExecutable");
  if (!el) return;
  const start = el.selectionStart ?? el.value.length;
  const end = el.selectionEnd ?? el.value.length;
  el.value = el.value.slice(0, start) + v + el.value.slice(end);
  el.focus();
  el.setSelectionRange(start + v.length, start + v.length);
}

async function saveCustomLauncherAction(e) {
  e.preventDefault();
  const editId = document.getElementById("laEditId").value.trim();
  const payload = {
    name: document.getElementById("laName").value.trim(),
    icon: document.getElementById("laIcon").value.trim() || "⚡",
    type: document.getElementById("laType").value,
    only_when: document.getElementById("laOnlyWhen").value,
    executable: document.getElementById("laExecutable").value.trim(),
    args: document.getElementById("laArgs").value.trim(),
    cwd: document.getElementById("laCwd").value.trim() || "{dir}",
    url: document.getElementById("laUrl").value.trim(),
    text: document.getElementById("laText").value.trim(),
    subtitle: document.getElementById("laSubtitle").value.trim(),
    run_as_admin: document.getElementById("laRunAdmin").checked,
    terminal: document.getElementById("laTerminal").checked,
    keywords: document
      .getElementById("laKeywords")
      .value.split(/[,，]/)
      .map((s) => s.trim())
      .filter(Boolean),
  };

  try {
    const url = editId ? `/api/launcher/actions/${encodeURIComponent(editId)}` : "/api/launcher/actions";
    const method = editId ? "PUT" : "POST";
    const res = await api(url, {
      method,
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    STATE.launcherActions = res.actions || [];
    resetLauncherActionForm();
    renderExistingLauncherActions();
    showToast(editId ? "自定义 Action 已更新！" : "已新增自定义 Action！", "success");
  } catch (err) {
    showToast(`保存失败: ${err.message}`, "error");
  }
}

async function deleteCustomLauncherAction(actionId) {
  if (!confirm("确定删除这个自定义 Action 吗？")) return;
  try {
    const res = await api(`/api/launcher/actions/${encodeURIComponent(actionId)}`, { method: "DELETE" });
    STATE.launcherActions = res.actions || [];
    renderExistingLauncherActions();
    showToast("已删除自定义 Action", "success");
  } catch (err) {
    showToast(`删除失败: ${err.message}`, "error");
  }
}


/* ==========================================================================
   Cross-PC JSON Merge & AI Batch Multilingual Translation
   ========================================================================== */
const MERGE_STATE = {
  rawText: "",
  fileName: "",
  preview: null,
  selectedKeys: new Set(),
  missingItems: [],
  batchIndex: 0,
  batchSize: 12,
  totalBatches: 1,
};

function initMergeDropzone() {
  const dz = document.getElementById("mergeDropzone");
  if (!dz) return;
  dz.addEventListener("dragover", (e) => {
    e.preventDefault();
    dz.classList.add("dragover");
  });
  dz.addEventListener("dragleave", () => dz.classList.remove("dragover"));
  dz.addEventListener("drop", (e) => {
    e.preventDefault();
    dz.classList.remove("dragover");
    const file = e.dataTransfer?.files?.[0];
    if (file) readMergeJsonFile(file);
  });
}

const PROMOTE_STATE = {
  preview: null,
  selectedKeys: new Set(),
};

function openMergeModal(initialTab = "import") {
  document.getElementById("mergeModal").classList.remove("hidden");
  switchMergeTab(initialTab);
  // Refresh missing & user-promote counts in background
  loadMissingTranslations(initialTab === "translate");
  loadPromotePreview();
}

function switchMergeTab(tab) {
  const isImp = tab === "import";
  const isTr = tab === "translate";
  const isProm = tab === "promote";
  document.getElementById("mergeTabBtnImport").classList.toggle("active", isImp);
  document.getElementById("mergeTabBtnTranslate").classList.toggle("active", isTr);
  const promBtn = document.getElementById("mergeTabBtnPromote");
  if (promBtn) promBtn.classList.toggle("active", isProm);
  document.getElementById("mergePanelImport").classList.toggle("hidden", !isImp);
  document.getElementById("mergePanelTranslate").classList.toggle("hidden", !isTr);
  const promPanel = document.getElementById("mergePanelPromote");
  if (promPanel) promPanel.classList.toggle("hidden", !isProm);
  if (isTr) {
    loadMissingTranslations(true);
  } else if (isProm) {
    loadPromotePreview();
  }
}

function handleMergeFileSelect(event) {
  const file = event.target.files?.[0];
  if (file) readMergeJsonFile(file);
  event.target.value = "";
}

function readMergeJsonFile(file) {
  const reader = new FileReader();
  reader.onload = () => {
    MERGE_STATE.rawText = String(reader.result || "");
    MERGE_STATE.fileName = file.name;
    document.getElementById("mergeFileLabel").textContent = `📄 ${file.name} (${Math.round(file.size / 1024)} KB)`;
    refreshMergePreview();
  };
  reader.onerror = () => showToast("读取文件失败", "error");
  reader.readAsText(file, "utf-8");
}

async function refreshMergePreview() {
  if (!MERGE_STATE.rawText) return;
  const mode = document.getElementById("mergeModeSelect").value;
  try {
    const res = await api("/api/merge/preview", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ raw_text: MERGE_STATE.rawText, mode }),
    });
    MERGE_STATE.preview = res;
    MERGE_STATE.selectedKeys = new Set(
      (res.items || []).filter((it) => it.status === "new" || it.status === "update" || it.local_will_update).map((it) => it.incoming_key)
    );
    renderMergePreview();
  } catch (e) {
    showToast(e.message, "error");
    document.getElementById("mergePreviewArea").classList.add("hidden");
  }
}

function renderMergePreview() {
  const p = MERGE_STATE.preview;
  if (!p) return;
  const area = document.getElementById("mergePreviewArea");
  area.classList.remove("hidden");

  const c = p.counts || {};
  document.getElementById("mergeSummaryText").textContent = t("merge_summary_fmt", {
    fmt: p.detected_format === "apps_db" ? "apps_db.json" : "catalog.json",
    total: p.total_incoming || 0,
    nNew: c.new || 0,
    nUpd: c.update || 0,
    nSame: c.unchanged || 0,
    nTr: c.needs_translation || 0,
  });

  // Sort: new first, then update, then unchanged
  const order = { new: 0, update: 1, unchanged: 2 };
  const sorted = [...(p.items || [])].sort(
    (a, b) => (order[a.status] ?? 9) - (order[b.status] ?? 9) || a.name.localeCompare(b.name, t("locale"))
  );

  const listEl = document.getElementById("mergeItemsList");
  listEl.innerHTML = sorted
    .map((it) => {
      const checked = MERGE_STATE.selectedKeys.has(it.incoming_key) ? "checked" : "";
      const stLabel =
        it.status === "new"
          ? t("merge_status_new")
          : it.status === "update"
            ? t("merge_status_update")
            : t("merge_status_unchanged");
      const localPill = it.local_will_update ? `<span class="merge-pill update">${esc(t("merge_badge_local"))}</span>` : "";
      const trPill =
        it.missing_langs && it.missing_langs.length
          ? `<span class="merge-pill warn">${esc(t("merge_badge_untrans"))} (${esc(it.missing_langs.join("/"))})</span>`
          : "";
      const fieldHint =
        it.status === "update" && it.changed_fields?.length
          ? ` [${it.changed_fields.slice(0, 6).join(", ")}${it.changed_fields.length > 6 ? "…" : ""}]`
          : "";
      return `
        <label class="merge-item-row">
          <input type="checkbox" ${checked} onchange="toggleMergeItemKey('${esc(it.incoming_key)}', this.checked)" />
          <div class="merge-item-main">
            <div class="merge-item-title">
              <span>${esc(it.name)}</span>
              <span class="launcher-mini-tag">${esc(it.incoming_key)}</span>
              <span class="merge-pill ${esc(it.status)}">${esc(stLabel)}</span>
              ${localPill}${trPill}
            </div>
            <div class="merge-item-sub">${esc(it.subtitle || "--")}${esc(fieldHint)}</div>
          </div>
        </label>
      `;
    })
    .join("");
}

function toggleMergeItemKey(key, checked) {
  if (checked) MERGE_STATE.selectedKeys.add(key);
  else MERGE_STATE.selectedKeys.delete(key);
}

function selectMergeItems(which) {
  const p = MERGE_STATE.preview;
  if (!p) return;
  if (which === "none") {
    MERGE_STATE.selectedKeys = new Set();
  } else {
    MERGE_STATE.selectedKeys = new Set(
      (p.items || []).filter((it) => it.status === "new" || it.status === "update" || it.local_will_update).map((it) => it.incoming_key)
    );
  }
  renderMergePreview();
}

async function applyMergeNow() {
  if (!MERGE_STATE.rawText) return;
  const selected = Array.from(MERGE_STATE.selectedKeys);
  if (!selected.length) {
    showToast("请至少勾选 1 个要合并的软件条目", "error");
    return;
  }
  const btn = document.getElementById("btnApplyMerge");
  btn.disabled = true;
  try {
    const toSysEl = document.getElementById("mergeTargetSystem");
    const targetCatalog = toSysEl && toSysEl.checked ? "system" : "user";
    const res = await api("/api/merge/apply", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        raw_text: MERGE_STATE.rawText,
        mode: document.getElementById("mergeModeSelect").value,
        selected_keys: selected,
        merge_to_catalog: document.getElementById("mergeTargetCatalog").checked,
        sync_to_local_db: document.getElementById("mergeTargetLocalDb").checked,
        target_catalog: targetCatalog,
      }),
    });
    if (res.apps) STATE.apps = res.apps;
    if (res.stats) STATE.stats = res.stats;
    renderStats();
    renderCategories();
    renderApps();

    showToast(
      t("merge_done_toast", {
        added: (res.added_to_catalog || []).length,
        updCat: (res.updated_in_catalog || []).length,
        updDb: (res.updated_in_local_db || []).length,
      }),
      "success"
    );

    await refreshMergePreview();
    await loadMissingTranslations(false);
    await loadPromotePreview();

    const needTr = res.needs_translation_keys || [];
    if (needTr.length > 0) {
      showToast(t("merge_need_tr_hint", { n: needTr.length }), "info");
      switchMergeTab("translate");
    }
  } catch (e) {
    showToast(e.message, "error");
  } finally {
    btn.disabled = false;
  }
}

async function loadMissingTranslations(renderPrompt = true) {
  try {
    const res = await api("/api/i18n/missing");
    MERGE_STATE.missingItems = res.items || [];
    const cnt = MERGE_STATE.missingItems.length;

    const badge = document.getElementById("mergeMissingBadge");
    if (badge) {
      badge.textContent = String(cnt);
      badge.classList.toggle("hidden", cnt === 0);
    }

    if (!renderPrompt) return;

    const banner = document.getElementById("trStatusBanner");
    const workArea = document.getElementById("trWorkArea");
    if (cnt === 0) {
      banner.textContent = t("tr_all_done");
      workArea.classList.add("hidden");
      return;
    }

    banner.textContent = t("tr_missing_banner", { n: cnt });
    workArea.classList.remove("hidden");
    MERGE_STATE.batchIndex = 0;
    await loadBatchTrPrompt();
  } catch (e) {
    showToast(e.message, "error");
  }
}

function onTrBatchSizeChange() {
  MERGE_STATE.batchSize = parseInt(document.getElementById("trBatchSize").value, 10) || 0;
  MERGE_STATE.batchIndex = 0;
  loadBatchTrPrompt();
}

function shiftTrBatch(delta) {
  const next = MERGE_STATE.batchIndex + delta;
  if (next < 0 || next >= MERGE_STATE.totalBatches) return;
  MERGE_STATE.batchIndex = next;
  loadBatchTrPrompt();
}

async function loadBatchTrPrompt() {
  const sizeVal = parseInt(document.getElementById("trBatchSize").value, 10);
  MERGE_STATE.batchSize = Number.isNaN(sizeVal) ? 12 : sizeVal;
  try {
    const res = await api("/api/i18n/translation-prompt", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        batch_index: MERGE_STATE.batchIndex,
        batch_size: MERGE_STATE.batchSize,
        lang: getLang(),
      }),
    });
    MERGE_STATE.totalBatches = res.total_batches || 1;
    MERGE_STATE.batchIndex = res.batch_index || 0;

    document.getElementById("trBatchLabel").textContent = t("tr_batch_label", {
      cur: MERGE_STATE.batchIndex + 1,
      total: MERGE_STATE.totalBatches,
      count: (res.batch_keys || []).length,
    });
    document.getElementById("btnTrPrev").disabled = MERGE_STATE.batchIndex <= 0;
    document.getElementById("btnTrNext").disabled = MERGE_STATE.batchIndex >= MERGE_STATE.totalBatches - 1;
    document.getElementById("trBatchKeysChips").innerHTML = (res.batch_keys || [])
      .map((k) => `<span class="tr-key-chip">${esc(k)}</span>`)
      .join("");
    document.getElementById("trPromptArea").value = res.prompt || "";
  } catch (e) {
    showToast(e.message, "error");
  }
}

async function copyBatchTrPrompt() {
  const txt = document.getElementById("trPromptArea").value;
  if (!txt) return;
  try {
    await navigator.clipboard.writeText(txt);
    const btn = document.getElementById("btnCopyTrPrompt");
    const old = btn.textContent;
    btn.textContent = t("tr_copied_prompt");
    showToast(t("tr_copied_prompt"), "success");
    setTimeout(() => {
      btn.textContent = old;
    }, 2400);
  } catch {
    const ta = document.getElementById("trPromptArea");
    ta.select();
    document.execCommand("copy");
    showToast(t("tr_copied_prompt"), "success");
  }
}

async function pasteBatchTrClipboard() {
  try {
    const txt = await navigator.clipboard.readText();
    if (txt) {
      document.getElementById("trReplyInput").value = txt;
      await previewBatchTrReply();
    }
  } catch {
    document.getElementById("trReplyInput").focus();
  }
}

async function previewBatchTrReply() {
  const raw = document.getElementById("trReplyInput").value.trim();
  const box = document.getElementById("trPreviewBox");
  if (!raw) {
    showToast("请先粘贴 AI 返回的 JSON", "error");
    return;
  }
  try {
    const res = await api("/api/i18n/import-translations", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ raw_text: raw, preview_only: true }),
    });
    const rows = (res.entries || [])
      .map(
        (e) =>
          `<div class="ai-preview-item" style="grid-column:1/-1"><strong>${esc(e.key)}</strong> (${esc(e.langs.join("/"))}) · EN: ${esc(e.en_subtitle || "--")} · JA: ${esc(e.ja_subtitle || "--")}</div>`
      )
      .join("");
    const warns = (res.warnings || []).length
      ? `<div class="ai-preview-warn">⚠ ${res.warnings.map((w) => esc(w)).join("; ")}</div>`
      : "";
    box.innerHTML = `
      <strong style="color:#34d399">${esc(t("tr_preview_ok", { count: res.matched_count }))}</strong>
      <div class="ai-preview-grid" style="margin-top:8px;">${rows}</div>
      ${warns}
    `;
    box.classList.remove("hidden");
  } catch (e) {
    box.innerHTML = `<div class="ai-preview-warn" style="margin-top:0;color:var(--danger)">✕ ${esc(e.message)}</div>`;
    box.classList.remove("hidden");
  }
}

async function importBatchTrReply() {
  const raw = document.getElementById("trReplyInput").value.trim();
  if (!raw) {
    showToast("请先粘贴 AI 返回的 JSON", "error");
    return;
  }
  const btn = document.getElementById("btnImportTrBatch");
  btn.disabled = true;
  try {
    const res = await api("/api/i18n/import-translations", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ raw_text: raw, preview_only: false }),
    });
    if (res.apps) STATE.apps = res.apps;
    if (res.stats) STATE.stats = res.stats;
    renderStats();
    renderCategories();
    renderApps();

    document.getElementById("trReplyInput").value = "";
    document.getElementById("trPreviewBox").classList.add("hidden");
    showToast(t("tr_import_done", { count: res.matched_count, rem: res.remaining_missing }), "success");
    await loadMissingTranslations(true);
    await loadPromotePreview();
  } catch (e) {
    showToast(e.message, "error");
    await previewBatchTrReply();
  } finally {
    btn.disabled = false;
  }
}

async function loadPromotePreview() {
  const modeEl = document.getElementById("promoteModeSelect");
  const mode = modeEl ? modeEl.value : "prefer_incoming";
  try {
    const res = await api(`/api/user-catalog/preview?mode=${encodeURIComponent(mode)}`);
    PROMOTE_STATE.preview = res;
    PROMOTE_STATE.selectedKeys = new Set(
      (res.items || []).filter((it) => it.status === "new" || it.status === "update").map((it) => it.incoming_key)
    );
    const badge = document.getElementById("mergePromoteBadge");
    if (badge) {
      const cnt = res.total_user || 0;
      badge.textContent = String(cnt);
      badge.classList.toggle("hidden", cnt <= 0);
    }
    renderPromotePreview();
  } catch (e) {
    showToast(e.message, "error");
  }
}

function renderPromotePreview() {
  const p = PROMOTE_STATE.preview;
  const emptyEl = document.getElementById("promoteEmptyHint");
  const areaEl = document.getElementById("promotePreviewArea");
  if (!emptyEl || !areaEl) return;
  if (!p || !(p.items || []).length) {
    emptyEl.classList.remove("hidden");
    areaEl.classList.add("hidden");
    return;
  }
  emptyEl.classList.add("hidden");
  areaEl.classList.remove("hidden");

  const c = p.counts || {};
  document.getElementById("promoteSummaryText").textContent = t("promote_summary_fmt", {
    total: p.total_user || 0,
    nNew: c.new || 0,
    nUpd: c.update || 0,
    nSame: c.unchanged || 0,
    nTr: c.needs_translation || 0,
  });

  const order = { new: 0, update: 1, unchanged: 2 };
  const sorted = [...(p.items || [])].sort(
    (a, b) => (order[a.status] ?? 9) - (order[b.status] ?? 9) || a.name.localeCompare(b.name, t("locale"))
  );
  const listEl = document.getElementById("promoteItemsList");
  listEl.innerHTML = sorted
    .map((it) => {
      const checked = PROMOTE_STATE.selectedKeys.has(it.incoming_key) ? "checked" : "";
      const stLabel =
        it.status === "new"
          ? t("merge_status_new")
          : it.status === "update"
            ? t("merge_status_update")
            : t("merge_status_unchanged");
      const trPill =
        it.missing_langs && it.missing_langs.length
          ? `<span class="merge-pill warn">${esc(t("merge_badge_untrans"))} (${esc(it.missing_langs.join("/"))})</span>`
          : "";
      const fieldHint =
        it.status === "update" && it.changed_fields?.length
          ? ` [${it.changed_fields.slice(0, 6).join(", ")}${it.changed_fields.length > 6 ? "…" : ""}]`
          : "";
      return `
        <label class="merge-item-row">
          <input type="checkbox" ${checked} onchange="togglePromoteKey('${esc(it.incoming_key)}', this.checked)" />
          <div class="merge-item-main">
            <div class="merge-item-title">
              <span>${esc(it.name)}</span>
              <span class="launcher-mini-tag">${esc(it.incoming_key)}</span>
              <span class="merge-pill ${esc(it.status)}">${esc(stLabel)}</span>
              ${trPill}
            </div>
            <div class="merge-item-sub">${esc(it.subtitle || "--")}${esc(fieldHint)}</div>
          </div>
        </label>
      `;
    })
    .join("");
}

function togglePromoteKey(key, checked) {
  if (checked) PROMOTE_STATE.selectedKeys.add(key);
  else PROMOTE_STATE.selectedKeys.delete(key);
}

function selectPromoteItems(which) {
  const p = PROMOTE_STATE.preview;
  if (!p) return;
  if (which === "none") {
    PROMOTE_STATE.selectedKeys = new Set();
  } else {
    PROMOTE_STATE.selectedKeys = new Set(
      (p.items || []).filter((it) => it.status === "new" || it.status === "update").map((it) => it.incoming_key)
    );
  }
  renderPromotePreview();
}

async function applyPromoteNow() {
  const selected = Array.from(PROMOTE_STATE.selectedKeys);
  if (!selected.length) {
    showToast("请至少勾选 1 个要合并到系统知识库的条目", "error");
    return;
  }
  const btn = document.getElementById("btnApplyPromote");
  if (btn) btn.disabled = true;
  try {
    const res = await api("/api/user-catalog/promote", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        mode: document.getElementById("promoteModeSelect").value,
        selected_keys: selected,
        clear_merged: document.getElementById("promoteClearMerged").checked,
      }),
    });
    if (res.apps) STATE.apps = res.apps;
    if (res.stats) STATE.stats = res.stats;
    renderStats();
    renderCategories();
    renderApps();

    showToast(
      t("promote_done_toast", {
        added: (res.added_to_system || []).length,
        upd: (res.updated_in_system || []).length,
        rem: res.remaining_user_count || 0,
      }),
      "success"
    );
    await loadPromotePreview();
    await loadMissingTranslations(false);
  } catch (e) {
    showToast(e.message, "error");
  } finally {
    if (btn) btn.disabled = false;
  }
}
