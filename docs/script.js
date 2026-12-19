/* PortableHub Showcase Interactivity: Theme Toggle, Screenshot Tabs, Lightbox, Recipes Filter & Ctrl+K Demo */

(function () {
  const SHOTS = {
    grid: {
      src: "assets/desktop-cyber-grid.png",
      title: "Cyber Obsidian · Card Grid + Collapsible Detail Inspector",
      sub: "Zero web server overhead · Native Win11 borderless window · 26px crisp vector action icons",
    },
    list: {
      src: "assets/desktop-cyber-list.png",
      title: "Cyber Obsidian · Pixel-Aligned Compact List View",
      sub: "Virtualized ImGuiListClipper rows · Stacked versions with inline ⚡ auto-update triggers",
    },
    launcher: {
      src: "assets/desktop-launcher.png",
      title: "Built-In Flow Launcher Command Palette (Ctrl+K)",
      sub: "Fuzzy & acronym search across zh/en/ja · Enter launches #1 · Tab opens extensible Action Menu",
    },
    light: {
      src: "assets/desktop-light-zh.png",
      title: "Light Theme & Instant Trilingual UI (zh / EN / ja)",
      sub: "13 built-in themes · Live CJK & monospace font reload (Aa) · Zero restart required",
    },
  };

  const RECIPES = [
    { name: "Visual Studio Code", mode: "zip_replace", source: "Microsoft Official JSON API + SHA-256", preserve: "data/" },
    { name: "Blender", mode: "zip_replace", source: "download.blender.org dir_index", preserve: "portable/, config/" },
    { name: "FreeCAD", mode: "zip_replace", source: "GitHub Releases (.7z via 7-Zip)", preserve: "user_data/, portable*" },
    { name: "Krita", mode: "zip_replace", source: "KDE Official CDN ZIP", preserve: "config/, data/, brushes/" },
    { name: "Double Commander", mode: "zip_overlay", source: "GitHub Releases (win64 ZIP)", preserve: "settings/, plugins/" },
    { name: "AutoHotkey v2", mode: "zip_overlay", source: "GitHub Releases (v2 ZIP)", preserve: "*.ahk scripts, Lib/" },
    { name: "CudaText", mode: "zip_overlay", source: "SourceForge RSS (amd64 ZIP)", preserve: "settings/, py/ plugins" },
    { name: "WinMerge", mode: "zip_overlay", source: "GitHub Releases (x64 ZIP)", preserve: "*.ini, custom filters" },
    { name: "PCSX2", mode: "zip_replace", source: "GitHub Releases (Qt .7z)", preserve: "bios/, memcards/, sstates/" },
    { name: "Rufus", mode: "single_exe_replace", source: "GitHub Releases (portable .exe)", preserve: "Rufus/, rufus.ini" },
    { name: "Clink", mode: "zip_replace", source: "GitHub Releases (portable ZIP)", preserve: "themes/, clink_settings" },
    { name: "ScreenToGif", mode: "zip_replace", source: "GitHub Releases (Light Portable)", preserve: "Settings.xaml, Logs/" },
    { name: "MusicPlayer2", mode: "zip_replace", source: "GitHub Releases (x64 ZIP)", preserve: "playlists, lyrics, covers" },
    { name: "Sysinternals Autoruns", mode: "zip_replace", source: "Microsoft Sysinternals Direct ZIP", preserve: "Clean replace" },
    { name: "uv (bin/)", mode: "zip_extract_files", source: "GitHub Releases (selective extract)", preserve: "Other bin/ tools untouched" },
    { name: "Pandoc (bin/)", mode: "zip_extract_files", source: "GitHub Releases (selective extract)", preserve: "Other bin/ tools untouched" },
    { name: "PhoneBox", mode: "zip_replace", source: "GitHub Releases (win-x64 ZIP)", preserve: "config.json, data/, *.db" },
    { name: "KuroCat", mode: "zip_extract_files", source: "GitHub NSIS .exe (7-Zip unpack)", preserve: "Never executes installer" },
    { name: "Jwno", mode: "single_exe_replace", source: "GitHub Releases (jwno.exe)", preserve: "*.janet configs" },
    { name: "SolidCraft", mode: "zip_replace", source: "GitHub Releases (x64 portable)", preserve: "*Data/, portable.txt" },
    { name: "CADCraft", mode: "zip_replace", source: "GitHub Releases (x64 portable)", preserve: "*Data/, portable.txt" },
    { name: "DeckCraft", mode: "zip_replace", source: "GitHub Releases (x64 portable)", preserve: "*Data/, portable.txt" },
    { name: "GridCraft", mode: "zip_replace", source: "GitHub Releases (x64 portable)", preserve: "*Data/, portable.txt" },
    { name: "LightCraft", mode: "zip_replace", source: "GitHub Releases (x64 portable)", preserve: "*Data/, portable.txt" },
    { name: "PhotoCraft", mode: "zip_replace", source: "GitHub Releases (x64 portable)", preserve: "PhotoCraftData/" },
    { name: "VectorCraft", mode: "zip_replace", source: "GitHub Releases (x64 portable)", preserve: "VectorCraftData/" },
    { name: "WordCraft", mode: "zip_replace", source: "GitHub Releases (x64 portable)", preserve: "*Data/, portable.txt" },
  ];

  const DEMO_APPS = [
    { name: "Double Commander", acronym: "dc", exe: "doublecmd.exe", ver: "v1.2.12", latest: null, desc: "Dual-pane open-source file manager with TC plugins" },
    { name: "Visual Studio Code", acronym: "vsc", exe: "Code.exe", ver: "v1.151.0", latest: null, desc: "Portable code editor with isolated data/ directory" },
    { name: "Blender", acronym: "bl", exe: "blender.exe", ver: "v5.3.0", latest: "v5.3.1", desc: "Open-source 3D creation, animation & rendering suite" },
    { name: "FreeCAD", acronym: "fc", exe: "bin\\FreeCAD.exe", ver: "v1.1.4", latest: "v26.3", desc: "Parametric 3D CAD engineering & BIM platform" },
    { name: "Krita", acronym: "kr", exe: "bin\\krita.exe", ver: "v5.3.4.1", latest: "v5.3.5", desc: "Professional digital painting & 2D animation studio" },
    { name: "CudaText", acronym: "ct", exe: "cudatext.exe", ver: "v1.242.0", latest: "v1.242.1.5", desc: "Ultra-fast native Pascal code editor with Python plugins" },
    { name: "AutoHotkey v2", acronym: "ahk", exe: "AutoHotkey64.exe", ver: "v2.0.32", latest: "v2.0.34", desc: "Windows desktop automation & global hotkey scripting" },
    { name: "PCSX2", acronym: "ps2", exe: "pcsx2-qt.exe", ver: "v2.7.1", latest: "v2.7.9", desc: "PlayStation 2 emulator with protected bios & memcards" },
  ];

  // ---------- 1. Theme Switcher ----------
  const root = document.documentElement;
  const themeBtn = document.getElementById("btn-theme-toggle");
  const sunIcon = document.getElementById("theme-icon-sun");
  const moonIcon = document.getElementById("theme-icon-moon");

  function applyTheme(t) {
    root.setAttribute("data-theme", t);
    sunIcon.style.display = t === "cyber" ? "block" : "none";
    moonIcon.style.display = t === "light" ? "block" : "none";
  }

  themeBtn.addEventListener("click", () => {
    const next = root.getAttribute("data-theme") === "cyber" ? "light" : "cyber";
    applyTheme(next);
  });

  // ---------- 2. Screenshot Tabs & Lightbox ----------
  const tabBtns = Array.from(document.querySelectorAll(".tab-btn"));
  const shotImg = document.getElementById("showcase-img");
  const capTitle = document.getElementById("showcase-caption-title");
  const capSub = document.getElementById("showcase-caption-sub");
  let currentShot = SHOTS.grid;

  function selectShot(key) {
    const info = SHOTS[key];
    if (!info) return;
    currentShot = info;
    shotImg.src = info.src;
    shotImg.alt = info.title;
    capTitle.textContent = info.title;
    capSub.textContent = info.sub;
    tabBtns.forEach((b) => {
      const on = b.dataset.shot === key;
      b.classList.toggle("active", on);
      b.setAttribute("aria-selected", on ? "true" : "false");
    });
  }

  tabBtns.forEach((b) => b.addEventListener("click", () => selectShot(b.dataset.shot)));

  const lightbox = document.getElementById("lightbox");
  const lbImg = document.getElementById("lightbox-img");
  const lbCap = document.getElementById("lightbox-caption");

  function openLightbox() {
    lbImg.src = currentShot.src;
    lbCap.textContent = currentShot.title;
    lightbox.hidden = false;
  }

  document.getElementById("btn-zoom-shot").addEventListener("click", openLightbox);
  shotImg.addEventListener("click", openLightbox);
  document.getElementById("lightbox-close").addEventListener("click", () => (lightbox.hidden = true));
  lightbox.addEventListener("click", (e) => {
    if (e.target === lightbox) lightbox.hidden = true;
  });

  // ---------- 3. Recipes Grid & Filter Chips ----------
  const recipesGrid = document.getElementById("recipes-grid");
  const filterChips = Array.from(document.querySelectorAll(".filter-chip"));

  function renderRecipes(mode) {
    const list = mode === "all" ? RECIPES : RECIPES.filter((r) => r.mode === mode);
    recipesGrid.innerHTML = list
      .map(
        (r) => `
      <div class="recipe-card">
        <div class="recipe-top">
          <span class="recipe-name">${r.name}</span>
          <span class="recipe-mode">${r.mode}</span>
        </div>
        <div class="recipe-meta">${r.source}</div>
        <div class="recipe-preserve">Preserves: ${r.preserve}</div>
      </div>`
      )
      .join("");
  }

  filterChips.forEach((chip) => {
    chip.addEventListener("click", () => {
      filterChips.forEach((c) => c.classList.remove("active"));
      chip.classList.add("active");
      renderRecipes(chip.dataset.mode);
    });
  });
  renderRecipes("all");

  // ---------- 4. Copy Code Buttons ----------
  document.querySelectorAll(".btn-copy").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const pre = document.getElementById(btn.dataset.copyTarget);
      if (!pre) return;
      try {
        await navigator.clipboard.writeText(pre.innerText);
        const orig = btn.textContent;
        btn.textContent = "Copied!";
        setTimeout(() => (btn.textContent = orig), 1600);
      } catch (_) {}
    });
  });

  // ---------- 5. Interactive Mini Ctrl+K Flow Launcher Demo ----------
  const lModal = document.getElementById("launcher-modal");
  const lInput = document.getElementById("launcher-input");
  const lResults = document.getElementById("launcher-results");
  const lToast = document.getElementById("launcher-toast");
  let lSel = 0;
  let lActionMode = false;
  let lFiltered = DEMO_APPS.slice();

  function showLauncherToast(msg) {
    lToast.textContent = msg;
    lToast.hidden = false;
  }

  function filterDemoApps(q) {
    const s = q.trim().toLowerCase();
    if (!s) return DEMO_APPS.slice();
    return DEMO_APPS.filter((a) => {
      const hay = `${a.name} ${a.acronym} ${a.exe} ${a.desc}`.toLowerCase();
      return hay.includes(s);
    });
  }

  function renderLauncher() {
    if (lActionMode) {
      const app = lFiltered[lSel] || DEMO_APPS[0];
      const actions = [
        { k: "▶ Launch", d: `Run ${app.exe}` },
        { k: "📂 Open in Double Commander", d: `doublecmd.exe -C -T <app_dir>` },
        { k: "⚡ Auto-Update Now", d: app.latest ? `Upgrade ${app.ver} → ${app.latest} with config preservation` : `Check latest online release` },
        { k: "🛡 Local Security Audit", d: `Windows Defender + Authenticode + SHA-256` },
      ];
      lResults.innerHTML = actions
        .map(
          (act, i) => `
        <div class="launcher-row ${i === 0 ? "selected" : ""}" data-act-idx="${i}">
          <div class="launcher-row-main">
            <div class="launcher-row-title">${act.k} · ${app.name}</div>
            <div class="launcher-row-sub">${act.d}</div>
          </div>
          <span class="launcher-hint-key">${i === 0 ? "↵" : ""}</span>
        </div>`
        )
        .join("");
      lResults.querySelectorAll(".launcher-row").forEach((el) => {
        el.addEventListener("click", () => {
          const idx = Number(el.dataset.actIdx);
          showLauncherToast(`[Demo] Executed "${actions[idx].k}" on ${app.name}`);
          lActionMode = false;
          renderLauncher();
        });
      });
      return;
    }

    lFiltered = filterDemoApps(lInput.value);
    if (lSel >= lFiltered.length) lSel = Math.max(0, lFiltered.length - 1);
    if (!lFiltered.length) {
      lResults.innerHTML = `<div class="launcher-row"><div class="launcher-row-sub">No matching demo apps — try "dc", "blender", "freecad", or "vsc".</div></div>`;
      return;
    }
    lResults.innerHTML = lFiltered
      .map(
        (a, i) => `
      <div class="launcher-row ${i === lSel ? "selected" : ""}" data-idx="${i}">
        <div class="launcher-row-main">
          <div class="launcher-row-title">
            <span>${a.name}</span>
            <span class="mono" style="font-size:0.78rem;color:var(--fg-dim)">${a.ver}</span>
            ${a.latest ? `<span class="launcher-badge-new">[NEW ${a.latest}] ⚡</span>` : ""}
          </div>
          <div class="launcher-row-sub">${a.exe} · ${a.desc}</div>
        </div>
        <span class="launcher-hint-key">${i === 0 ? "↵" : `Alt+${i + 1}`}</span>
      </div>`
      )
      .join("");
    lResults.querySelectorAll(".launcher-row").forEach((el) => {
      el.addEventListener("click", () => {
        const app = lFiltered[Number(el.dataset.idx)];
        if (app) showLauncherToast(`[Demo] Launching ${app.name} (${app.exe})`);
      });
    });
  }

  function openLauncher() {
    lModal.hidden = false;
    lToast.hidden = true;
    lActionMode = false;
    lInput.value = "";
    lSel = 0;
    renderLauncher();
    setTimeout(() => lInput.focus(), 20);
  }

  function closeLauncher() {
    lModal.hidden = true;
    lActionMode = false;
  }

  document.getElementById("btn-open-launcher").addEventListener("click", openLauncher);
  document.getElementById("btn-hero-launcher").addEventListener("click", openLauncher);
  document.getElementById("launcher-close").addEventListener("click", closeLauncher);
  lModal.addEventListener("click", (e) => {
    if (e.target === lModal) closeLauncher();
  });

  lInput.addEventListener("input", () => {
    lActionMode = false;
    lSel = 0;
    renderLauncher();
  });

  lInput.addEventListener("keydown", (e) => {
    if (e.key === "Escape") {
      e.preventDefault();
      if (lActionMode) {
        lActionMode = false;
        renderLauncher();
      } else {
        closeLauncher();
      }
    } else if (e.key === "ArrowDown") {
      e.preventDefault();
      if (lFiltered.length) lSel = (lSel + 1) % lFiltered.length;
      renderLauncher();
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      if (lFiltered.length) lSel = (lSel - 1 + lFiltered.length) % lFiltered.length;
      renderLauncher();
    } else if (e.key === "Tab") {
      e.preventDefault();
      if (lFiltered.length) {
        lActionMode = !lActionMode;
        renderLauncher();
      }
    } else if (e.key === "Enter") {
      e.preventDefault();
      const app = lFiltered[lSel];
      if (app) {
        showLauncherToast(`[Demo] Launched ${app.name} (${app.exe}) — press Tab for Action Menu!`);
        lActionMode = false;
        renderLauncher();
      }
    }
  });

  // Global Ctrl+K shortcut on the website
  window.addEventListener("keydown", (e) => {
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
      e.preventDefault();
      if (lModal.hidden) openLauncher();
      else closeLauncher();
    } else if (e.key === "Escape" && !lightbox.hidden) {
      lightbox.hidden = true;
    }
  });
})();
