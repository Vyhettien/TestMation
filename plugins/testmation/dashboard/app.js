"use strict";

// Translation helpers from i18n.js (loaded first). UI texts are written in Vietnamese and go
// through t(); i18n.js gives their English version when the dashboard is set to English.
// i18n-ignore-start: shown when i18n.js itself is missing, so it carries both languages
if (!window.tmI18n) {
  // A dashboard server older than i18n.js answers 404 for it. Reopening the launcher would reuse
  // that same server, so offer to stop it here (the old server has /api/shutdown) instead of a blank page.
  const box = document.createElement("div");
  box.style.cssText = "max-width:560px;margin:15vh auto;padding:24px;font:15px/1.6 system-ui,sans-serif";
  const note = document.createElement("p");
  note.textContent =
    "TestMation Dashboard đã được cập nhật nhưng server cũ vẫn đang chạy. Bấm nút dưới để tắt nó, rồi mở lại TestMationDashboard.exe. / " +
    "TestMation Dashboard was updated but the old server is still running. Stop it below, then reopen TestMationDashboard.exe.";
  const stop = document.createElement("button");
  stop.textContent = "Tắt server cũ / Stop the old server";
  stop.style.cssText = "padding:8px 16px;font:inherit;cursor:pointer";
  stop.addEventListener("click", async () => {
    stop.disabled = true;
    try {
      const res = await fetch("/api/shutdown", {
        method: "POST",
        headers: { "X-TM-Request": "1", "Content-Type": "application/json" },
        body: "{}",
      });
      note.textContent = res.ok
        ? "Đã tắt. Giờ mở lại TestMationDashboard.exe. / Stopped. Now reopen TestMationDashboard.exe."
        : `Không tắt được (HTTP ${res.status}). Chạy: tm.py dashboard --stop`;
    } catch (err) {
      note.textContent = `Không tắt được: ${err.message}. Chạy: tm.py dashboard --stop`;
    }
  });
  box.append(note, stop);
  document.body.replaceChildren(box);
  throw new Error("i18n.js did not load");
}
// i18n-ignore-end
const { t, tText, plainText } = window.tmI18n;

const state = {
  overview: null,
  projects: [],
  activeTab: "projects",
  promptAttachments: [],
  projectSearch: "",
  projectFilter: "all",
  projectView: localStorage.getItem("tm_dash_view") || "grid",
  selectedProject: null,
  selectedExamStem: null,
  previewIndex: 0,
  previewZoom: "fit",
  reportMode: "rendered",
  mdOnlyUnknown: false,
  currentMdContent: "",
  pendingSettings: {},
  studioScheme: "light",
  studioColors: { light: {}, dark: {} },
  studioColorKeys: [],
  studioStrings: {},
  cmdkItems: [],
  cmdkIndex: 0,
  activeModal: null,
  lastFocused: null,
  eventSource: null,
  activeJobSource: null,
  promptAgents: [],
  promptAgent: "agy",
  promptHistory: [],
  activePromptRunId: null,
  activePromptSource: null,
  activeConversationId: "",
  promptElapsedTimer: null,
  promptStartedAt: 0,
  promptResponseMode: "rendered",
  promptResponseRaw: "",
  systemData: null,
};

// Built on every render, not once, so their titles follow the dashboard language.
function settingGroups() {
  return [
    {
      id: "general",
      title: t("Chung & Thư mục"),
      keys: ["language", "projects_root", "merge_sources"],
    },
    {
      id: "platform",
      title: t("Nền tảng & Mẫu"),
      keys: ["platform", "extra_platforms", "reference_docx", "azota_answer_style"],
    },
    {
      id: "structure",
      title: t("Cấu trúc đề & Lời giải"),
      keys: ["numbering", "groups", "solution_detail", "equivalent_question", "translation", "essay_numeric"],
    },
    {
      id: "figures",
      title: t("Hình vẽ & Hoạt ảnh"),
      keys: [
        "tex_engine",
        "figures.solution_figures",
        "figures.animation",
        "figures.animation_format",
        "figures.web_images",
        "figures.ai_images",
      ],
    },
    {
      id: "outputs",
      title: t("Đầu ra & File Word"),
      keys: ["outputs.md_base64", "metadata.author", "metadata.status"],
    },
    {
      // Everything about the offline test page, apart from the exam settings
      id: "testywhere",
      title: t("Trang Testywhere"),
      keys: ["outputs.testywhere", "testywhere.theme", "testywhere.language", "testywhere.subexam"],
    },
  ];
}

// A short name for each setting, shown above its key (the key is what config set takes)
function settingName(key) {
  const names = {
    "language": t("Ngôn ngữ"),
    "projects_root": t("Thư mục dự án"),
    "merge_sources": t("Gom file nguồn"),
    "platform": t("Mẫu đang dùng"),
    "extra_platforms": t("Nền tảng làm thêm"),
    "reference_docx": t("File Word mẫu"),
    "azota_answer_style": t("Kiểu đánh dấu đáp án Azota"),
    "numbering": t("Đánh số câu"),
    "groups": t("Câu chùm"),
    "solution_detail": t("Lời giải"),
    "equivalent_question": t("Câu hỏi tương đương"),
    "translation": t("Dòng dịch trong lời giải"),
    "essay_numeric": t("Câu tự luận có đáp số"),
    "tex_engine": t("Trình biên dịch TeX"),
    "figures.solution_figures": t("Hình cho lời giải"),
    "figures.animation": t("Hình động"),
    "figures.animation_format": t("Định dạng hình động"),
    "figures.web_images": t("Ảnh minh hoạ từ web"),
    "figures.ai_images": t("Ảnh do AI tạo"),
    "outputs.md_base64": t("File .md nhúng ảnh"),
    "outputs.testywhere": t("Tạo trang Testywhere"),
    "testywhere.theme": t("Giao diện của trang"),
    "testywhere.language": t("Ngôn ngữ của trang"),
    "testywhere.subexam": t("Đề con ngẫu nhiên"),
    "metadata.author": t("Tác giả"),
    "metadata.status": t("Trạng thái đề"),
  };
  return names[key] || "";
}

function colorGroups() {
  return [
    {
      title: t("Bề mặt & Văn bản"),
      keys: ["bg", "surface", "surface2", "text", "muted", "line"],
    },
    {
      title: t("Thương hiệu & Tương tác"),
      keys: ["primary", "primary-soft", "primary-ink", "on-primary", "accent", "pick", "pick-soft", "on-pick"],
    },
    {
      title: t("Trạng thái Đúng / Sai / Phần"),
      keys: ["ok", "ok-soft", "bad", "bad-soft", "part", "part-soft"],
    },
  ];
}

const $ = (sel) => document.querySelector(sel);
const $$ = (sel) => Array.from(document.querySelectorAll(sel));

function esc(str) {
  return String(str ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

// A translated sentence as HTML: the sentence is escaped and its {values} are inserted as given,
// so the caller passes values it already escaped (or HTML it built on purpose).
function tHtml(vi, html = {}) {
  return esc(t(vi)).replace(/\{(\w+)\}/g, (match, key) => (key in html ? String(html[key]) : match));
}

function fmtSize(bytes) {
  if (!bytes) return "0 B";
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

function projKey(p) {
  return p ? (p.id || p.name || "") : "";
}

function projDisplayName(key) {
  const found = state.projects.find((p) => projKey(p) === key || p.name === key);
  return found ? found.name : key;
}

// Lower case, no Vietnamese accents: "du an" finds "Dự án", "thiet lap" finds "Thiết lập".
function foldSearch(s) {
  return String(s || "").toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/\u0111/g, "d");
}

const MAX_TOASTS = 4;
const toastLive = { polite: null, assertive: null };
const toastQueue = { polite: [], assertive: [] };

function ensureToastLiveRegions() {
  for (const level of ["polite", "assertive"]) {
    if (toastLive[level] && toastLive[level].isConnected) continue;
    const region = document.createElement("div");
    region.className = "visually-hidden";
    region.setAttribute("aria-live", level);
    region.setAttribute("aria-atomic", "true");
    if (level === "assertive") region.setAttribute("role", "alert");
    document.body.appendChild(region);
    toastLive[level] = region;
  }
  return toastLive;
}

function announceToast(text, kind) {
  const level = kind === "bad" ? "assertive" : "polite";
  const region = ensureToastLiveRegions()[level];
  const queue = toastQueue[level];
  queue.push(text);
  if (queue.length > 1) return;
  region.textContent = "";
  setTimeout(() => {
    region.textContent = queue.splice(0).join(" · ");
  }, 60);
}

function dismissToast(el) {
  if (!el || el.dataset.leaving) return;
  el.dataset.leaving = "1";
  clearTimeout(Number(el.dataset.timer));
  el.classList.add("leaving");
  setTimeout(() => el.remove(), 160);
}

function toast(text, kind = "info") {
  const iconName = kind === "ok" ? "checkCircle" : kind === "bad" ? "xCircle" : "sparkles";
  const box = $("#toast-container");
  const el = document.createElement("div");
  el.className = `toast ${kind}`;
  el.setAttribute("aria-hidden", "true");
  el.innerHTML = `${window.tmIcon(iconName, 16)}<span>${esc(text)}</span>`;
  el.addEventListener("click", () => dismissToast(el));
  box.appendChild(el);
  announceToast(String(text), kind);
  const live = box.querySelectorAll(".toast:not([data-leaving])");
  for (let i = 0; i < live.length - MAX_TOASTS; i++) dismissToast(live[i]);
  el.dataset.timer = String(setTimeout(() => dismissToast(el), 4200));
}

async function api(path, options = {}) {
  const headers = Object.assign({ "X-TM-Request": "1" }, options.headers || {});
  if (options.json !== undefined) {
    headers["Content-Type"] = "application/json";
    options.body = JSON.stringify(options.json);
    delete options.json;
  }
  const resp = await fetch(path, { ...options, headers, credentials: "same-origin" });
  const data = await resp.json().catch(() => ({}));
  // A route the server does not know: maybe it runs older code than this page
  if (resp.status === 404 && data.error === "Not found") checkServerFreshness();
  if (!resp.ok) {
    throw new Error(data.error || data.message || `HTTP ${resp.status}`);
  }
  return data;
}

// --- Bootstrap & Theme ---

function bootstrap() {
  window.tmHydrateIcons();
  window.tmI18n.onChange(redrawForLanguage);
  initTheme();
  applySavedNav();
  NARROW_WINDOW.addEventListener("change", applySavedNav);
  applyProjectViewToggle();
  bindEvents();

  if (window.__TM_BOOTSTRAP__) {
    state.overview = window.__TM_BOOTSTRAP__.overview;
    state.projects = window.__TM_BOOTSTRAP__.projects?.projects || [];
    renderAllViews();
  } else {
    refreshAll();
  }

  connectGlobalSSE();
  loadPromptAgents(false);
  loadPromptHistory();
  setInterval(() => {
    if (state.serverStopped) return;
    fetch("/api/ping", { credentials: "same-origin" }).catch(() => {});
  }, 30000);
  checkServerFreshness();
  setInterval(checkServerFreshness, 60000);
  document.addEventListener("visibilitychange", () => {
    if (document.visibilityState === "visible") checkServerFreshness();
  });
}

// Shows the "updated, restart" banner while the running server's code is older than the code on disk.
// A server older than /api/server-status answers 404: that also means it must be restarted.
async function checkServerFreshness() {
  if (state.serverStopped) return;
  let outdated = false;
  try {
    const resp = await fetch("/api/server-status", { headers: { "X-TM-Request": "1" }, credentials: "same-origin" });
    if (resp.status === 404) outdated = true;
    else if (resp.ok) outdated = (await resp.json()).outdated === true;
  } catch {
    return; // server stopped or unreachable: the connection dot already says so
  }
  $("#stale-banner").classList.toggle("hidden", !outdated);
}

function initTheme() {
  const current = document.documentElement.dataset.theme;
  const saved = localStorage.getItem("tm_dash_theme");
  const initial = (saved === "light" || saved === "dark")
    ? saved
    : (current === "dark" || current === "light")
      ? current
      : (window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light");
  setTheme(initial, false);
}

function setTheme(theme, persist = true) {
  document.documentElement.dataset.theme = theme;
  if (persist) localStorage.setItem("tm_dash_theme", theme);
  const slot = $("#theme-icon-slot");
  if (slot) slot.innerHTML = window.tmIcon(theme === "dark" ? "sun" : "moon", 15);
  // Theme cards show the background of the scheme in use.
  if (state.overview) renderThemes();
}

// The menu button folds the sidebar like YouTube's: on a wide window to a rail of icons with small
// names, on a narrow one (where the sidebar is a bar across the top) to its first row. Each width
// keeps its own choice: open by default when wide, folded by default when narrow so the page keeps
// the window.
const NARROW_WINDOW = window.matchMedia("(max-width: 900px)");

function navStorageKey() {
  return NARROW_WINDOW.matches ? "tm_dash_nav_narrow" : "tm_dash_nav_wide";
}

function applySavedNav() {
  const saved = localStorage.getItem(navStorageKey());
  setNavOpen(saved ? saved === "open" : !NARROW_WINDOW.matches, false);
}

// `remember`: a click on the menu button, which is also when the change is animated (not when
// the page opens or the window crosses the narrow width).
let navAnimationTimer = 0;
function setNavOpen(open, remember = true) {
  const root = document.documentElement;
  if (remember) {
    clearTimeout(navAnimationTimer);
    // Restart the fade if the button is clicked again before it ends.
    root.classList.remove("nav-animating");
    void root.offsetWidth;
    root.classList.add("nav-animating");
    navAnimationTimer = setTimeout(() => {
      root.classList.remove("nav-animating");
      moveNavIndicator();
    }, 340);
  }
  root.classList.toggle("nav-collapsed", !open);
  $("#btn-nav-toggle").setAttribute("aria-expanded", String(open));
  if (remember) localStorage.setItem(navStorageKey(), open ? "open" : "closed");
  requestAnimationFrame(moveNavIndicator);
}

function renderAllViews() {
  renderOverviewChrome();
  renderKpis();
  renderProjectsView();
  renderPromptProjectOptions();
  renderSettings();
  renderTemplates();
  renderThemes();
}

// i18n.js has already translated the static page; redraw every part app.js wrote itself.
function redrawForLanguage() {
  if (state.overview) renderAllViews();
  if (state.selectedProject && !$("#project-detail-view").classList.contains("hidden")) renderProjectDetail();
  renderPromptAgentControls();
  renderPromptHistory();
  if (state.activePromptRunId || state.promptResponseRaw) updatePromptOutputView();
  if (state.studioColorKeys.length) {
    renderStudioColors();
    applyStudioMockColors();
  }
  if (state.systemData) renderSystem(state.systemData);
  moveNavIndicator();
}

// --- Modal Focus Trap & Keyboard Accessibility ---

function openModal(id, focusSelector = null) {
  state.lastFocused = document.activeElement;
  state.activeModal = id;
  const backdrop = document.getElementById(id);
  backdrop.classList.remove("hidden");
  const target = focusSelector ? backdrop.querySelector(focusSelector) : backdrop.querySelector("button, input, select");
  if (target) target.focus();
}

function closeModal(id) {
  const backdrop = document.getElementById(id);
  if (backdrop) backdrop.classList.add("hidden");
  if (state.activeModal === id) state.activeModal = null;
  if (state.lastFocused && typeof state.lastFocused.focus === "function") {
    state.lastFocused.focus();
  }
  state.lastFocused = null;
}

function trapModalTab(e) {
  if (!state.activeModal) return;
  const modal = document.querySelector(`#${state.activeModal} [role="dialog"]`);
  if (!modal) return;
  const focusables = Array.from(
    modal.querySelectorAll('button:not(:disabled), input:not(:disabled), select:not(:disabled), textarea:not(:disabled), [tabindex]:not([tabindex="-1"])')
  );
  if (!focusables.length) return;
  const first = focusables[0];
  const last = focusables[focusables.length - 1];
  if (e.shiftKey && document.activeElement === first) {
    e.preventDefault();
    last.focus();
  } else if (!e.shiftKey && document.activeElement === last) {
    e.preventDefault();
    first.focus();
  }
}

// --- Event Binding ---

function bindEvents() {
  // Global keyboard shortcuts (Ctrl+K, Escape, Modal Focus Trap, Preview Page Arrows)
  document.addEventListener("keydown", (e) => {
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
      e.preventDefault();
      openCommandPalette();
      return;
    }
    if (e.key === "Escape" && state.activeModal) {
      e.preventDefault();
      closeModal(state.activeModal);
      return;
    }
    if (e.key === "Tab" && state.activeModal) {
      trapModalTab(e);
      return;
    }
    if (
      !state.activeModal &&
      state.selectedProject &&
      $("#subpanel-preview").classList.contains("active") &&
      !["INPUT", "TEXTAREA", "SELECT"].includes(document.activeElement?.tagName)
    ) {
      if (e.key === "ArrowLeft") stepPreviewPage(-1);
      if (e.key === "ArrowRight") stepPreviewPage(1);
    }
  });

  // Main sidebar tabs (click + WAI-ARIA arrow navigation)
  const navTabs = $$("#main-nav [role='tab']");
  navTabs.forEach((btn, idx) => {
    btn.addEventListener("click", () => switchTab(btn.dataset.tab));
    btn.addEventListener("keydown", (e) => {
      if (e.key === "ArrowDown" || e.key === "ArrowRight") {
        e.preventDefault();
        const next = navTabs[(idx + 1) % navTabs.length];
        next.focus();
        switchTab(next.dataset.tab);
      } else if (e.key === "ArrowUp" || e.key === "ArrowLeft") {
        e.preventDefault();
        const prev = navTabs[(idx - 1 + navTabs.length) % navTabs.length];
        prev.focus();
        switchTab(prev.dataset.tab);
      }
    });
  });

  $("#btn-nav-toggle").addEventListener("click", () => {
    setNavOpen(document.documentElement.classList.contains("nav-collapsed"));
  });
  $("#btn-open-cmdk").addEventListener("click", openCommandPalette);
  $("#btn-theme-toggle").addEventListener("click", () => {
    setTheme(document.documentElement.dataset.theme === "dark" ? "light" : "dark");
  });
  $("#btn-refresh").addEventListener("click", (e) => withBusy(e.currentTarget, refreshAll));
  $("#btn-shutdown").addEventListener("click", async () => {
    if (!confirm(t("Tắt máy chủ bảng điều khiển TestMation ngay bây giờ?"))) return;
    try {
      await api("/api/shutdown", { method: "POST", json: {} });
      toast(t("Đã tắt bảng điều khiển TestMation. Bạn có thể đóng tab này."), "ok");
      // Stop calling a server that is gone: the event stream would retry every few seconds forever
      state.serverStopped = true;
      state.eventSource?.close();
      setSseConnected(false);
    } catch (err) {
      toast(err.message, "bad");
    }
  });

  // Command palette input
  $("#cmdk-input").addEventListener("input", renderCmdkList);
  $("#cmdk-input").addEventListener("keydown", (e) => {
    if (e.key === "ArrowDown") {
      e.preventDefault();
      state.cmdkIndex = Math.min(state.cmdkIndex + 1, Math.max(0, state.cmdkItems.length - 1));
      highlightCmdkItem();
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      state.cmdkIndex = Math.max(0, state.cmdkIndex - 1);
      highlightCmdkItem();
    } else if (e.key === "Enter" && state.cmdkItems[state.cmdkIndex]) {
      e.preventDefault();
      const item = state.cmdkItems[state.cmdkIndex];
      closeModal("modal-cmdk");
      item.run();
    }
  });

  // Modal close buttons & backdrop click
  $$("[data-close-modal]").forEach((btn) => {
    btn.addEventListener("click", () => closeModal(btn.dataset.closeModal));
  });
  $$(".modal-backdrop").forEach((backdrop) => {
    backdrop.addEventListener("click", (e) => {
      if (e.target === backdrop) closeModal(backdrop.id);
    });
  });

  // Root folder editor
  $("#btn-toggle-root-edit").addEventListener("click", () => {
    const form = $("#root-edit-form");
    const open = form.classList.toggle("hidden");
    $("#btn-toggle-root-edit").setAttribute("aria-expanded", String(!open));
    if (!open) $("#input-projects-root").focus();
  });
  $("#btn-cancel-root-edit").addEventListener("click", () => {
    $("#root-edit-form").classList.add("hidden");
    $("#btn-toggle-root-edit").setAttribute("aria-expanded", "false");
  });
  $("#btn-apply-root").addEventListener("click", async () => {
    const val = $("#input-projects-root").value.trim();
    if (!val) return;
    await updateSettingsImmediate({ projects_root: val });
    $("#root-edit-form").classList.add("hidden");
    $("#btn-toggle-root-edit").setAttribute("aria-expanded", "false");
    state.selectedProject = null;
    await refreshAll();
  });
  $("#btn-reset-root").addEventListener("click", async () => {
    await updateSettingsImmediate({ projects_root: "~/Documents/TestMation" });
    state.selectedProject = null;
    await refreshAll();
  });

  // Project search, filters & view mode
  $("#project-search").addEventListener("input", (e) => {
    state.projectSearch = e.target.value.trim().toLowerCase();
    renderProjectsView();
  });
  $$("#project-filters .chip").forEach((chip) => {
    chip.addEventListener("click", () => {
      state.projectFilter = chip.dataset.filter;
      $$("#project-filters .chip").forEach((c) => c.setAttribute("aria-pressed", String(c === chip)));
      renderProjectsView();
    });
  });
  $("#view-grid").addEventListener("click", () => {
    state.projectView = "grid";
    localStorage.setItem("tm_dash_view", "grid");
    applyProjectViewToggle();
    renderProjectsView();
  });
  $("#view-table").addEventListener("click", () => {
    state.projectView = "table";
    localStorage.setItem("tm_dash_view", "table");
    applyProjectViewToggle();
    renderProjectsView();
  });

  // New project modal
  const openNewProject = () => {
    const sel = $("#select-new-project-tpl");
    const tpls = state.overview?.templates || [];
    sel.innerHTML =
      `<option value="">${tHtml("(Dùng mẫu đang chọn ở Thiết lập)")}</option>` +
      tpls.map((tpl) => `<option value="${esc(tpl.name)}">${esc(tpl.name)} (${esc(tpl.platform)})</option>`).join("");
    $("#input-new-project-name").value = "";
    openModal("modal-new-project", "#input-new-project-name");
  };
  $("#btn-new-project").addEventListener("click", openNewProject);
  $("#btn-empty-new-project").addEventListener("click", openNewProject);
  $("#btn-confirm-new-project").addEventListener("click", async () => {
    const name = $("#input-new-project-name").value.trim();
    const template = $("#select-new-project-tpl").value;
    if (!name) return toast(t("Hãy nhập tên dự án."), "bad");
    try {
      const res = await api("/api/projects", { method: "POST", json: { name, template: template || null } });
      toast(res.message || t("Đã tạo dự án."), "ok");
      closeModal("modal-new-project");
      await refreshProjects();
      openProject(name);
    } catch (err) {
      toast(err.message, "bad");
    }
  });

  const openExternalModal = () => {
    $("#input-external-project-path").value = "";
    openModal("modal-open-external", "#input-external-project-path");
  };
  $("#btn-open-external").addEventListener("click", openExternalModal);
  $("#btn-empty-open-external").addEventListener("click", openExternalModal);
  $("#btn-pick-external-folder").addEventListener("click", (e) =>
    withBusy(e.currentTarget, async () => {
      try {
        const res = await api("/api/pick-folder", { method: "POST", json: {} });
        if (!res.cancelled && res.path) {
          $("#input-external-project-path").value = res.path;
          $("#input-external-project-path").focus();
        }
      } catch (err) {
        toast(err.message, "bad");
      }
    })
  );
  $("#btn-confirm-open-external").addEventListener("click", (e) =>
    withBusy(e.currentTarget, async () => {
      const path = $("#input-external-project-path").value.trim();
      if (!path) return toast(t("Hãy nhập hoặc chọn đường dẫn thư mục dự án."), "bad");
      try {
        const res = await api("/api/projects/open-external", { method: "POST", json: { path } });
        closeModal("modal-open-external");
        toast(t("Đã mở dự án \"{name}\".", { name: res.name }), "ok");
        await refreshProjects();
        openProject(res.id || res.name);
      } catch (err) {
        const msg = err.message || "";
        if (msg.startsWith("parent_folder:")) {
          const n = msg.split(":")[1] || "";
          return toast(t("Thư mục này chứa {count} dự án con — hãy chọn trực tiếp thư mục dự án con hoặc dùng \"Đổi thư mục\".", { count: n }), "bad");
        }
        const reasons = {
          empty_path: t("Hãy nhập hoặc chọn đường dẫn thư mục dự án."),
          folder_not_found: t("Không tìm thấy thư mục này trên máy."),
          symlink_rejected: t("Không mở thư mục dạng liên kết (symlink/junction); hãy chọn thư mục thật."),
          not_project: t("Thư mục này không phải dự án TestMation (không có .testmation/project.json)."),
        };
        toast(reasons[msg] || msg, "bad");
      }
    })
  );
  $("#btn-unlink-project").addEventListener("click", async () => {
    const p = state.selectedProject;
    if (!p || !p.external) return;
    await unlinkExternalProject(projKey(p), p.name);
  });

  $("#btn-stale-restart").addEventListener("click", async () => {
    const btn = $("#btn-stale-restart");
    const label = btn.querySelector("span:last-child");
    const prev = label ? label.textContent : "";
    btn.disabled = true;
    if (label) label.textContent = t("Đang khởi động lại...");
    try {
      const resp = await fetch("/api/restart", {
        method: "POST",
        headers: { "X-TM-Request": "1", "Content-Type": "application/json" },
        credentials: "same-origin",
        body: "{}",
      });
      if (resp.status === 404) {
        // Older server without /api/restart: stop it so reopening the launcher starts the new one.
        await api("/api/shutdown", { method: "POST", json: {} });
        state.serverStopped = true;
        if (state.sse) { state.sse.close(); state.sse = null; }
        toast(t("Đã tắt máy chủ cũ. Hãy mở lại TestMationDashboard.exe."), "ok");
        return;
      }
      const data = await resp.json().catch(() => ({}));
      if (!resp.ok || !data.url) {
        throw new Error(data.error || `HTTP ${resp.status}`);
      }
      state.serverStopped = true;
      if (state.sse) { state.sse.close(); state.sse = null; }
      window.location.href = data.url;
    } catch (err) {
      btn.disabled = false;
      if (label) label.textContent = prev;
      toast(t("Không khởi động lại được máy chủ: {error}", { error: err.message }), "bad");
    }
  });

  // The logo leads home: the list of exam projects, from any tab or an open project
  $("#btn-home").addEventListener("click", goHome);

  // Project detail controls
  $("#btn-back-projects").addEventListener("click", () => {
    state.selectedProject = null;
    $("#project-detail-view").classList.add("hidden");
    $("#projects-list-view").classList.remove("hidden");
  });
  $("#btn-open-folder").addEventListener("click", () => openLocal("folder"));
  $("#btn-project-settings").addEventListener("click", () => {
    if (state.selectedProject) openProjectSettings(projKey(state.selectedProject));
  });
  $("#btn-save-project-settings").addEventListener("click", saveProjectSettings);
  $("#btn-rename-project").addEventListener("click", () => {
    if (state.selectedProject) renameProject(projKey(state.selectedProject));
  });
  $("#btn-delete-project").addEventListener("click", () => {
    const p = state.selectedProject;
    if (!p) return;
    if (confirmProjectDelete(p.name)) runJob({ action: "project_delete", project: projKey(p) });
  });
  $("#btn-open-word").addEventListener("click", () => {
    const exam = currentExam();
    if (!exam || !exam.docx) return toast(t("Chưa có file .docx cho bộ đề này."), "bad");
    openLocal("docx", exam.docx);
  });
  $("#btn-banner-sync").addEventListener("click", () => triggerProjectJob("sync"));
  $$(".command-ribbon [data-job]").forEach((btn) => {
    btn.addEventListener("click", () => triggerProjectJob(btn.dataset.job));
  });

  // Subtabs with WAI-ARIA arrow keys
  const subtabs = $$("#project-subtabs [role='tab']");
  subtabs.forEach((btn, idx) => {
    btn.addEventListener("click", () => switchSubtab(btn.dataset.subtab));
    btn.addEventListener("keydown", (e) => {
      if (e.key === "ArrowRight") {
        e.preventDefault();
        const next = subtabs[(idx + 1) % subtabs.length];
        next.focus();
        switchSubtab(next.dataset.subtab);
      } else if (e.key === "ArrowLeft") {
        e.preventDefault();
        const prev = subtabs[(idx - 1 + subtabs.length) % subtabs.length];
        prev.focus();
        switchSubtab(prev.dataset.subtab);
      }
    });
  });

  // Raw file upload
  const dz = $("#raw-dropzone");
  const fileInput = $("#raw-file-input");
  $("#btn-pick-raw").addEventListener("click", (e) => {
    e.stopPropagation();
    fileInput.click();
  });
  dz.addEventListener("click", () => fileInput.click());
  dz.addEventListener("dragover", (e) => {
    e.preventDefault();
    dz.classList.add("dragover");
  });
  dz.addEventListener("dragleave", () => dz.classList.remove("dragover"));
  dz.addEventListener("drop", (e) => {
    e.preventDefault();
    dz.classList.remove("dragover");
    uploadRawFiles(e.dataTransfer.files);
  });
  fileInput.addEventListener("change", () => {
    uploadRawFiles(fileInput.files);
    fileInput.value = "";
  });
  $("#btn-import-raw-paths").addEventListener("click", (e) =>
    withBusy(e.currentTarget, importRawPaths)
  );
  $("#raw-paths-input").addEventListener("keydown", (e) => {
    if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) {
      e.preventDefault();
      $("#btn-import-raw-paths").click();
    }
  });

  // AI Prompt & Report & Markdown controls
  $("#prompt-preset").addEventListener("change", updatePromptBuilder);
  $("#prompt-extra").addEventListener("input", updatePromptBuilder);
  $("#btn-copy-prompt").addEventListener("click", () => copyText($("#prompt-output").value));
  $("#btn-run-project-prompt").addEventListener("click", runProjectPromptInWorkbench);
  $("#btn-copy-report").addEventListener("click", () => copyText($("#report-viewer").textContent));
  $("#btn-copy-md").addEventListener("click", () => copyText(state.currentMdContent));
  $("#btn-modal-copy-code").addEventListener("click", () => copyText($("#modal-code-content").textContent));

  // AI Prompt Workbench bindings
  $$("#prompt-agent-seg .seg-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.promptAgent = btn.dataset.agent;
      renderPromptAgentControls();
    });
  });
  $("#prompt-model-select").addEventListener("change", renderPromptEffortOptions);
  $("#btn-refresh-agents").addEventListener("click", (e) => withBusy(e.currentTarget, () => loadPromptAgents(true)));
  $("#btn-refresh-history").addEventListener("click", (e) => withBusy(e.currentTarget, loadPromptHistory));
  $("#btn-clear-history").addEventListener("click", clearPromptHistory);
  $("#btn-new-thread").addEventListener("click", () => setActiveConversation(""));
  $("#btn-run-prompt").addEventListener("click", executePrompt);
  $("#btn-cancel-prompt").addEventListener("click", cancelPrompt);
  $("#btn-attach-prompt-files").addEventListener("click", () => $("#prompt-file-input").click());
  $("#prompt-file-input").addEventListener("change", async (e) => {
    const files = Array.from(e.target.files || []);
    e.target.value = "";
    if (files.length) await uploadPromptAttachments(files);
  });
  const promptInput = $("#prompt-input");
  promptInput.addEventListener("keydown", (e) => {
    if ((e.ctrlKey || e.metaKey) && e.key === "Enter") {
      e.preventDefault();
      executePrompt();
    }
  });
  promptInput.addEventListener("dragover", (e) => {
    e.preventDefault();
    promptInput.classList.add("is-drop-target");
  });
  promptInput.addEventListener("dragleave", () => promptInput.classList.remove("is-drop-target"));
  promptInput.addEventListener("drop", async (e) => {
    e.preventDefault();
    promptInput.classList.remove("is-drop-target");
    const files = Array.from(e.dataTransfer?.files || []);
    if (files.length) await uploadPromptAttachments(files);
  });
  promptInput.addEventListener("paste", async (e) => {
    const files = Array.from(e.clipboardData?.files || []);
    if (files.length) {
      e.preventDefault();
      await uploadPromptAttachments(files);
    }
  });
  $$("#prompt-skill-chips .chip").forEach((chip) => {
    if (FIGURE_SKILLS.includes(chip.dataset.skill)) chip.setAttribute("aria-pressed", "false");
    chip.addEventListener("click", () => insertSkillStarter(chip.dataset.skill));
  });
  $("#prompt-project-select").addEventListener("change", refreshFigurePrompt);
  $("#btn-pout-rendered").addEventListener("click", () => {
    state.promptResponseMode = "rendered";
    $("#btn-pout-rendered").setAttribute("aria-pressed", "true");
    $("#btn-pout-raw").setAttribute("aria-pressed", "false");
    $("#prompt-response-rendered").classList.remove("hidden");
    $("#prompt-response-raw").classList.add("hidden");
  });
  $("#btn-pout-raw").addEventListener("click", () => {
    state.promptResponseMode = "raw";
    $("#btn-pout-rendered").setAttribute("aria-pressed", "false");
    $("#btn-pout-raw").setAttribute("aria-pressed", "true");
    $("#prompt-response-rendered").classList.add("hidden");
    $("#prompt-response-raw").classList.remove("hidden");
  });
  $("#btn-copy-pout").addEventListener("click", () => copyText(state.promptResponseRaw));

  $("#btn-report-rendered").addEventListener("click", () => {
    state.reportMode = "rendered";
    $("#btn-report-rendered").setAttribute("aria-pressed", "true");
    $("#btn-report-raw").setAttribute("aria-pressed", "false");
    $("#report-rendered").classList.remove("hidden");
    $("#report-viewer").classList.add("hidden");
  });
  $("#btn-report-raw").addEventListener("click", () => {
    state.reportMode = "raw";
    $("#btn-report-rendered").setAttribute("aria-pressed", "false");
    $("#btn-report-raw").setAttribute("aria-pressed", "true");
    $("#report-rendered").classList.add("hidden");
    $("#report-viewer").classList.remove("hidden");
  });

  $("#md-search").addEventListener("input", renderFilteredMarkdown);
  $("#btn-md-only-unknown").addEventListener("click", () => {
    state.mdOnlyUnknown = !state.mdOnlyUnknown;
    $("#btn-md-only-unknown").setAttribute("aria-pressed", String(state.mdOnlyUnknown));
    renderFilteredMarkdown();
  });

  // Preview pagination & zoom presets
  $("#btn-prev-page").addEventListener("click", () => stepPreviewPage(-1));
  $("#btn-next-page").addEventListener("click", () => stepPreviewPage(1));
  $$("[data-zoom]").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.previewZoom = btn.dataset.zoom;
      $$("[data-zoom]").forEach((b) => b.setAttribute("aria-pressed", String(b === btn)));
      renderPreviewStage();
    });
  });

  // Settings save/discard (the Settings tab and the Testywhere settings tab)
  ["#btn-settings-save", "#btn-tw-settings-save"].forEach((id) => $(id).addEventListener("click", savePendingSettings));
  ["#btn-settings-discard", "#btn-tw-settings-discard"].forEach((id) =>
    $(id).addEventListener("click", () => {
      state.pendingSettings = {};
      renderSettings();
    })
  );

  // Templates actions
  $("#btn-check-all-templates").addEventListener("click", () => runJob({ action: "template_check" }));
  $$("[data-official-tpl]").forEach((btn) => {
    btn.addEventListener("click", () =>
      runJob({ action: "template_add_official", name: btn.dataset.officialTpl, replace: true })
    );
  });
  $("#btn-add-tpl-source").addEventListener("click", () => {
    const source = $("#input-tpl-source").value.trim();
    if (!source) return toast(t("Hãy nhập đường dẫn mẫu."), "bad");
    runJob({ action: "template_add_source", source, replace: $("#chk-tpl-replace").checked });
  });
  $("#btn-copy-word-tpl").addEventListener("click", () => {
    const name = $("#input-word-copy-name").value.trim();
    if (!name) return toast(t("Hãy nhập tên file Word mẫu mới."), "bad");
    runJob({ action: "template_copy_word", name });
  });
  $("#btn-add-word-tpl").addEventListener("click", () => {
    const source = $("#input-word-add-path").value.trim();
    if (!source) return toast(t("Hãy nhập đường dẫn file .docx."), "bad");
    runJob({ action: "template_add_source", source, replace: true });
  });

  // Studio controls
  $("#studio-base").addEventListener("change", () => loadThemeIntoStudio($("#studio-base").value));
  $$("#studio-scheme-tabs .seg-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.studioScheme = btn.dataset.scheme;
      $$("#studio-scheme-tabs .seg-btn").forEach((b) => b.setAttribute("aria-pressed", String(b === btn)));
      renderStudioColors();
      applyStudioMockColors();
    });
  });
  $("#studio-title").addEventListener("input", () => {
    $("#mock-title").textContent = $("#studio-title").value.trim() || t("Đề thi thử Toán 12 — Học kỳ 1");
  });
  $("#sim-desktop").addEventListener("click", () => {
    $("#sim-desktop").setAttribute("aria-pressed", "true");
    $("#sim-mobile").setAttribute("aria-pressed", "false");
    $("#sim-frame").classList.remove("mobile");
  });
  $("#sim-mobile").addEventListener("click", () => {
    $("#sim-desktop").setAttribute("aria-pressed", "false");
    $("#sim-mobile").setAttribute("aria-pressed", "true");
    $("#sim-frame").classList.add("mobile");
  });
  $("#btn-studio-install").addEventListener("click", installStudioTheme);

  // System recheck & Job drawer
  $("#btn-recheck-system").addEventListener("click", (e) => withBusy(e.currentTarget, refreshSystem));
  $("#btn-desktop-shortcut")?.addEventListener("click", (e) =>
    withBusy(e.currentTarget, async () => {
      try {
        const res = await api("/api/dashboard/shortcut", { method: "POST", json: {} });
        toast(t("Đã tạo shortcut trên Desktop: {path}", { path: res.path }), "ok");
      } catch (err) {
        toast(err.message, "bad");
      }
    })
  );
  $("#job-drawer-toggle").addEventListener("click", () => toggleJobDrawer());
}

// --- Command Palette ---

function openCommandPalette() {
  $("#cmdk-input").value = "";
  state.cmdkIndex = 0;
  renderCmdkList();
  openModal("modal-cmdk", "#cmdk-input");
}

function buildCmdkItems() {
  const items = [
    { label: t("Mở tab Dự án đề cương"), icon: "folder", hint: "Tab", run: () => switchTab("projects") },
    { label: t("Mở trang Chạy câu lệnh AI"), icon: "sparkles", hint: "Tab", run: () => switchTab("prompts") },
    { label: t("Mở tab Thiết lập (tm_settings.json)"), icon: "sliders", hint: "Tab", run: () => switchTab("settings") },
    { label: t("Mở trang Mẫu & File Word"), icon: "fileText", hint: "Tab", run: () => switchTab("templates") },
    { label: t("Mở Giao diện Testywhere"), icon: "palette", hint: "Tab", run: () => switchTab("studio") },
    { label: t("Mở tab Thiết lập Testywhere"), icon: "sliders", hint: "Tab", run: () => switchTab("twsettings") },
    { label: t("Mở tab Kiểm tra hệ thống"), icon: "activity", hint: "Tab", run: () => switchTab("system") },
    {
      label: t("Đổi giao diện Sáng / Tối"),
      icon: "moon",
      hint: t("Giao diện"),
      run: () => setTheme(document.documentElement.dataset.theme === "dark" ? "light" : "dark"),
    },
    {
      label: t("Đổi ngôn ngữ bảng điều khiển (Tiếng Việt / English)"),
      icon: "globe",
      hint: t("Giao diện"),
      run: () => window.tmI18n.setLang(window.tmI18n.lang() === "en" ? "vi" : "en"),
    },
    { label: t("Mở dự án có sẵn ở nơi khác"), icon: "folder", hint: t("Lệnh"), run: () => { switchTab("projects"); $("#btn-open-external").click(); } },
    { label: t("Kiểm tra tất cả mẫu nền tảng"), icon: "shieldCheck", hint: t("Lệnh"), run: () => runJob({ action: "template_check" }) },
    { label: t("Làm mới toàn bộ dữ liệu"), icon: "refresh", hint: t("Lệnh"), run: () => refreshAll() },
  ];
  for (const p of state.projects) {
    items.unshift({
      label: t("Mở dự án: {name}", { name: p.name }),
      icon: "folder",
      hint: (p.platforms || []).join(", ").toUpperCase() || t("Dự án"),
      keywords: [p.path || "", p.external ? "external ngoai" : ""],
      run: () => {
        switchTab("projects");
        openProject(projKey(p));
      },
    });
  }
  return items;
}

function renderCmdkList() {
  const tokens = foldSearch($("#cmdk-input").value).split(/\s+/).filter(Boolean);
  const all = buildCmdkItems();
  if (!tokens.length) {
    state.cmdkItems = all;
  } else {
    const scored = [];
    all.forEach((item, order) => {
      const label = foldSearch(item.label);
      const extra = foldSearch([item.hint, ...(item.keywords || [])].join(" "));
      const hay = label + " " + extra;
      if (!tokens.every((tk) => hay.includes(tk))) return;
      const inLabel = tokens.every((tk) => label.includes(tk));
      scored.push({ item, rank: inLabel ? 0 : 1, order });
    });
    scored.sort((a, b) => a.rank - b.rank || a.order - b.order);
    state.cmdkItems = scored.map((s) => s.item);
  }
  state.cmdkIndex = Math.min(state.cmdkIndex, Math.max(0, state.cmdkItems.length - 1));
  const list = $("#cmdk-list");
  if (!state.cmdkItems.length) {
    list.innerHTML = `<li class="muted small" style="padding:12px">${tHtml("Không tìm thấy lệnh phù hợp.")}</li>`;
    return;
  }
  list.innerHTML = state.cmdkItems
    .map(
      (item, idx) => `<li role="option" aria-selected="${idx === state.cmdkIndex}">
        <button type="button" class="cmdk-item ${idx === state.cmdkIndex ? "active" : ""}" data-cmdk-idx="${idx}">
          <span class="cmdk-item-left">${window.tmIcon(item.icon, 15)}<span>${esc(item.label)}</span></span>
          <span class="pill">${esc(item.hint)}</span>
        </button>
      </li>`
    )
    .join("");
  list.querySelectorAll("[data-cmdk-idx]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const idx = Number(btn.dataset.cmdkIdx);
      const item = state.cmdkItems[idx];
      closeModal("modal-cmdk");
      if (item) item.run();
    });
  });
}

function highlightCmdkItem() {
  $$("#cmdk-list .cmdk-item").forEach((el, idx) => {
    el.classList.toggle("active", idx === state.cmdkIndex);
    el.parentElement.setAttribute("aria-selected", String(idx === state.cmdkIndex));
    if (idx === state.cmdkIndex) el.scrollIntoView({ block: "nearest" });
  });
}

// --- Navigation & Data Refresh ---

// The highlight bar slides to the selected page instead of jumping there.
function moveNavIndicator() {
  const bar = $("#nav-indicator");
  const item = $("#main-nav [role='tab'][aria-selected='true']");
  if (!bar || !item) return;
  const top = item.getBoundingClientRect().top - $("#main-nav").getBoundingClientRect().top;
  bar.style.transform = `translateY(${top}px)`;
  bar.style.height = `${item.getBoundingClientRect().height}px`;
  bar.classList.toggle("tw", item.classList.contains("nav-item-tw"));
  bar.classList.add("ready");
}
window.addEventListener("resize", moveNavIndicator);
document.addEventListener("DOMContentLoaded", () => requestAnimationFrame(moveNavIndicator));
if (document.fonts) document.fonts.ready.then(moveNavIndicator);

function goHome() {
  if (state.activeModal) closeModal(state.activeModal);
  if (state.selectedProject) $("#btn-back-projects").click();
  switchTab("projects");
  window.scrollTo({ top: 0, behavior: "smooth" });
}

function switchTab(tab) {
  state.activeTab = tab;
  $$("#main-nav [role='tab']").forEach((b) => {
    const active = b.dataset.tab === tab;
    b.setAttribute("aria-selected", String(active));
    b.tabIndex = active ? 0 : -1;
  });
  $$(".tab-panel").forEach((p) => p.classList.toggle("active", p.id === `tab-${tab}`));
  moveNavIndicator();
  if (tab === "system") refreshSystem();
  if (tab === "prompts") {
    if (!state.promptAgents.length) loadPromptAgents(false);
    loadPromptHistory();
  }
  if (tab === "studio" && !state.studioColorKeys.length && state.overview?.themes?.length) {
    loadThemeIntoStudio(state.overview.themes[0].name);
  }
}

function switchSubtab(sub) {
  $$("#project-subtabs [role='tab']").forEach((b) => {
    const active = b.dataset.subtab === sub;
    b.setAttribute("aria-selected", String(active));
    b.tabIndex = active ? 0 : -1;
  });
  $$("#project-detail-view .subpanel").forEach((p) =>
    p.classList.toggle("active", p.id === `subpanel-${sub}`)
  );
  if (sub === "markdown") loadExamMarkdown();
}

// While `work` runs, the button turns its icon into a spinner (or gains one) and cannot be pressed
// twice; it comes back as it was when the work ends, whether it worked or not.
async function withBusy(btn, work) {
  if (!btn || btn.classList.contains("is-busy")) return;
  btn.classList.add("is-busy");
  btn.setAttribute("aria-busy", "true");
  const wasDisabled = btn.disabled;
  btn.disabled = true;
  try {
    return await work();
  } finally {
    btn.classList.remove("is-busy");
    btn.removeAttribute("aria-busy");
    btn.disabled = wasDisabled;
  }
}

async function refreshAll() {
  try {
    const [ov, pr] = await Promise.all([api("/api/overview"), api("/api/projects")]);
    state.overview = ov;
    state.projects = pr.projects || [];
    renderAllViews();
    if (state.selectedProject) {
      await openProject(projKey(state.selectedProject), true);
    }
  } catch (err) {
    toast(err.message, "bad");
  }
}

async function refreshProjects() {
  const data = await api("/api/projects");
  state.projects = data.projects || [];
  renderKpis();
  renderProjectsView();
}

function renderOverviewChrome() {
  const ov = state.overview;
  if (!ov) return;
  $("#app-version").textContent = `v.${ov.version}`;
  const plat = ov.settings.find((s) => s.key === "platform")?.value || "";
  const themeName = ov.settings.find((s) => s.key === "testywhere.theme")?.value || "default";
  renderPlatformPicker(plat);
  $("#pill-theme").textContent = themeName;
  $("#badge-templates").textContent = String(ov.templates.length);
  $("#badge-themes").textContent = String(ov.themes.length);

  $("#projects-root-path").textContent = ov.projects_root.resolved;
  $("#input-projects-root").value = ov.projects_root.raw;
  $("#root-missing-badge").classList.toggle("hidden", ov.projects_root.exists);
  const isDefault =
    ov.projects_root.resolved.toLowerCase() === ov.projects_root.default_resolved.toLowerCase();
  $("#btn-reset-root").classList.toggle("hidden", isDefault);

  const themeSel = $("#select-lt-theme");
  const activeChoice = activeThemeChoice(ov.themes);
  themeSel.innerHTML = themeChoices(ov.themes)
    .map((c) => `<option value="${esc(c.value)}" ${c.value === activeChoice ? "selected" : ""}>${esc(c.label)}</option>`)
    .join("");
}

// Every theme as a choice; a theme with sub-themes gives one choice per sub-theme (the_world/the_end)
function themeChoices(themes) {
  return themes.flatMap((p) =>
    p.subthemes?.length
      ? p.subthemes.map((s) => ({ value: `${p.name}/${s.id}`, label: `${p.name} / ${s.title}`, title: `${p.title} · ${s.title}` }))
      : [{ value: p.name, label: p.name, title: p.title }]
  );
}
// The choice the testywhere.theme setting makes (a theme alone means its first sub-theme)
function activeThemeChoice(themes) {
  const active = themes.find((p) => p.active);
  if (!active) return "default";
  return active.subthemes?.length ? `${active.name}/${active.active_sub}` : active.name;
}

// A figure rolls to its new value instead of jumping (skipped when the user asks for less motion).
const REDUCED_MOTION = window.matchMedia("(prefers-reduced-motion: reduce)");
function countTo(el, value) {
  const to = Number(value);
  const from = Number.parseInt(el.textContent, 10);
  if (!Number.isFinite(from) || from === to || REDUCED_MOTION.matches) {
    el.textContent = String(value);
    return;
  }
  const start = performance.now();
  const step = (now) => {
    const progress = Math.min(1, (now - start) / 500);
    el.textContent = String(Math.round(from + (to - from) * (1 - (1 - progress) ** 3)));
    if (progress < 1) requestAnimationFrame(step);
  };
  requestAnimationFrame(step);
}

function renderKpis() {
  const projects = state.projects;
  const ov = state.overview;
  $("#badge-projects").textContent = String(projects.length);
  countTo($("#kpi-total"), projects.length);

  const rootResolved = ov?.projects_root?.resolved || "";
  const rootLeaf = rootResolved.split(/[\\/]/).filter(Boolean).pop() || "—";
  $("#kpi-root-name").textContent = t("Thư mục: {name}", { name: rootLeaf });

  // Complete: the source and the Word file (or a Testywhere page) are both there, in step.
  const complete = projects.filter((p) => projectFiles(p).every((f) => f.present && !f.flag)).length;
  $("#kpi-complete").textContent = `${complete} / ${projects.length}`;

  // Faulty: named one by one with what is wrong, each name opening its project.
  const faulty = projects.map((p) => ({ id: projKey(p), name: p.name, problems: projectProblems(p) })).filter((f) => f.problems.length);
  countTo($("#kpi-faulty"), faulty.length);
  $("#kpi-faulty").classList.toggle("bad", faulty.length > 0);
  $(".kpi-strip").classList.toggle("has-faulty", faulty.length > 0);
  const list = $("#kpi-problems");
  list.innerHTML = faulty.length
    ? faulty
        .map(
          (f) => `<li><button type="button" class="kpi-problem-name" data-open-project="${esc(f.id)}">${esc(f.name)}</button><span>${esc(f.problems.join(" · "))}</span></li>`,
        )
        .join("")
    : `<li class="kpi-problems-none">${tHtml("Không có dự án nào bị lỗi")}</li>`;
  list.querySelectorAll("[data-open-project]").forEach((btn) => {
    btn.addEventListener("click", () => openProject(btn.dataset.openProject));
  });
}

// --- Projects List (Grid + Table + Search + Filter) ---

function applyProjectViewToggle() {
  const isGrid = state.projectView !== "table";
  $("#view-grid").setAttribute("aria-pressed", String(isGrid));
  $("#view-table").setAttribute("aria-pressed", String(!isGrid));
}

// The two files every project needs: the source and the Word file (a Testywhere project's page
// instead, since it makes no Word file). `flag`: the Word file has edits not yet synced to the .md.
function projectFiles(p) {
  const wordFlag = p.sync_state === "docx_modified";
  return [
    { label: t("Đề gốc"), present: p.counts.raw > 0, title: t("{count} file nguồn trong raw/", { count: p.counts.raw }), flag: false },
    p.output === "testywhere"
      ? { label: "Testywhere", present: p.counts.testywhere > 0, title: t("{count} trang HTML", { count: p.counts.testywhere }), flag: false }
      : {
          label: t("Đề Word"),
          present: p.exams.some((ex) => ex.docx),
          title: wordFlag ? t("File Word có chỗ sửa chưa Sync về .md") : t("File .docx đã dựng"),
          flag: wordFlag,
        },
  ];
}

// What is wrong with a project, in a few words each: empty when nothing is.
function projectProblems(p) {
  const problems = [];
  if (p.counts.unknown_marks > 0) problems.push(t("{count} chỗ [???]", { count: p.counts.unknown_marks }));
  if (p.counts.missing_images > 0) problems.push(t("thiếu {count} hình", { count: p.counts.missing_images }));
  if (p.sync_state === "docx_modified") problems.push(t("Word sửa chưa Sync"));
  return problems;
}

// Files a project may have besides the two it needs: shown on the card only once they exist.
function projectExtraFiles(p) {
  return [
    { label: t("Đề Markdown"), present: p.exams.length > 0, title: t("{count} file .md", { count: p.exams.length }) },
    { label: t("Markdown Nhúng"), present: p.exams.some((ex) => ex.base64_md), title: t("Markdown có ảnh nhúng sẵn (base64)") },
    { label: "Testywhere", present: p.output !== "testywhere" && p.counts.testywhere > 0, title: t("{count} trang HTML", { count: p.counts.testywhere }) },
  ].filter((f) => f.present);
}

// The files of a project card: the two it needs, present or missing, then the others it has,
// all in one row with the same check icon. Previews are left out: every exam gets one.
function projectFilesHtml(p) {
  const items = [...projectFiles(p), ...projectExtraFiles(p)]
    .map(({ label, present, title, flag }) => {
      const cls = flag ? "flag" : present ? "done" : "missing";
      const icon = flag ? "alertTriangle" : present ? "checkCircle" : "x";
      // A file that is there needs only its check icon (named for screen readers);
      // a missing one says so in a tag.
      const state = present
        ? `<span class="visually-hidden">: ${tHtml("Có")}</span>`
        : `<span class="file-state">${tHtml("Chưa có")}</span>`;
      return `<li class="${cls}" title="${esc(present ? title : t("Chưa có"))}">${window.tmIcon(icon, 14)}<span>${esc(label)}</span>${state}</li>`;
    })
    .join("");
  return `<ul class="project-files" aria-label="${tHtml("Các file của dự án")}">${items}</ul>`;
}

function syncBadgeHtml(syncState) {
  if (syncState === "synced") {
    return `<span class="pill pill-ok">${window.tmIcon("checkCircle", 12)}<span>${tHtml("Đã đồng bộ")}</span></span>`;
  }
  if (syncState === "docx_modified") {
    return `<span class="pill pill-warn">${window.tmIcon("alertTriangle", 12)}<span>${tHtml("Word có sửa — Cần Sync")}</span></span>`;
  }
  if (syncState === "md_modified") {
    return `<span class="pill pill-accent">${window.tmIcon("clock", 12)}<span>${tHtml("MD mới hơn")}</span></span>`;
  }
  // A Testywhere exam has no .docx: its Testywhere page is what it delivers.
  if (syncState === "page_ready") {
    return `<span class="pill pill-ok">${window.tmIcon("checkCircle", 12)}<span>${tHtml("Trang Testywhere mới nhất")}</span></span>`;
  }
  if (syncState === "page_stale") {
    return `<span class="pill pill-accent">${window.tmIcon("clock", 12)}<span>${tHtml("MD mới hơn trang Testywhere")}</span></span>`;
  }
  if (syncState === "page_missing") {
    return `<span class="pill">${window.tmIcon("fileText", 12)}<span>${tHtml("Chưa làm trang Testywhere")}</span></span>`;
  }
  return `<span class="pill">${window.tmIcon("fileText", 12)}<span>${tHtml("Chưa dựng .docx")}</span></span>`;
}

// The syntax an exam is written in: a Testywhere exam is written in OLM syntax.
function examSyntax(platform) {
  return platform === "testywhere" ? "olm" : platform;
}

function projectPlatform(p) {
  return p.meta?.output === "testywhere" ? "testywhere" : p.meta?.platform || "";
}

function filteredProjects() {
  return state.projects.filter((p) => {
    if (state.projectSearch && !foldSearch(`${p.name} ${p.path || ''}`).includes(foldSearch(state.projectSearch))) return false;
    if (state.projectFilter === "needs_sync") return p.sync_state === "docx_modified";
    if (state.projectFilter === "has_unknown") return p.counts.unknown_marks > 0;
    if (state.projectFilter === "olm") return (p.platforms || []).includes("olm");
    if (state.projectFilter === "azota") return (p.platforms || []).includes("azota");
    if (state.projectFilter === "testywhere") return (p.platforms || []).includes("testywhere");
    return true;
  });
}

function renderProjectsView() {
  const list = filteredProjects();
  const grid = $("#project-grid");
  const tableWrap = $("#project-table-wrap");
  const empty = $("#projects-empty");

  if (!list.length) {
    grid.classList.add("hidden");
    tableWrap.classList.add("hidden");
    empty.classList.remove("hidden");
    return;
  }
  empty.classList.add("hidden");

  if (state.projectView === "table") {
    grid.classList.add("hidden");
    tableWrap.classList.remove("hidden");
    $("#project-table-body").innerHTML = list
      .map((p) => {
        const platTags = (p.platforms || [])
          .map((pl) => `<span class="pill pill-primary">${esc(pl.toUpperCase())}</span>`)
          .join(" ");
        return `<tr>
          <td><button type="button" class="table-open-btn" data-open-project="${esc(projKey(p))}" title="${esc(p.path || "")}">${esc(p.name)}</button>${p.external ? ` <span class="pill pill-external">${tHtml("Ngoài thư mục")}</span>` : ""}</td>
          <td>${platTags || "—"}</td>
          <td>${syncBadgeHtml(p.sync_state)}</td>
          <td class="tabular">${p.exams.length}</td>
          <td class="tabular">${p.counts.unknown_marks > 0 ? `<span class="pill pill-warn">${p.counts.unknown_marks}</span>` : "0"}</td>
          <td class="tabular muted">${tHtml("{media} hình · {html} HTML", { media: p.counts.media, html: p.counts.testywhere })}</td>
        </tr>`;
      })
      .join("");
    tableWrap.querySelectorAll("[data-open-project]").forEach((btn) => {
      btn.addEventListener("click", () => openProject(btn.dataset.openProject));
    });
    return;
  }

  tableWrap.classList.add("hidden");
  grid.classList.remove("hidden");
  grid.innerHTML = list
    .map((p) => {
      const platTags = (p.platforms || [])
        .map((pl) => `<span class="pill pill-primary">${esc(pl.toUpperCase())}</span>`)
        .join("");
      const warnTag =
        p.counts.unknown_marks > 0
          ? `<span class="pill pill-warn">${window.tmIcon("alertTriangle", 12)}<span>[???] ×${p.counts.unknown_marks}</span></span>`
          : "";
      const extTag = p.external ? `<span class="pill pill-external" title="${esc(p.path || "")}">${tHtml("Ngoài thư mục")}</span>` : "";
      return `<button type="button" class="project-card" data-open-project="${esc(projKey(p))}" title="${esc(p.path || "")}">
        <div class="project-card-top">
          <div class="project-card-title">${esc(p.name)}</div>
          ${syncBadgeHtml(p.sync_state)}
        </div>
        <div class="project-card-badges">${platTags}${extTag}${warnTag}</div>
        ${projectFilesHtml(p)}
      </button>`;
    })
    .join("");

  grid.querySelectorAll("[data-open-project]").forEach((card) => {
    card.addEventListener("click", () => openProject(card.dataset.openProject));
  });
  // The cards rise and their bubbles fill in once, when the list first appears: not on every refresh.
  if (!state.cardsShown) {
    state.cardsShown = true;
    grid.classList.add("first-paint");
    setTimeout(() => grid.classList.remove("first-paint"), 2000);
  }
}

// --- Project Detail Workspace ---

// --- Right-click menu on a project ---------------------------------------------------------------

// Load a project's details without leaving the list, so a menu command can run on it.
async function selectProjectQuietly(name) {
  const detail = await api(`/api/projects/${encodeURIComponent(name)}`);
  state.selectedProject = detail;
  if (!detail.exams.some((e) => e.stem === state.selectedExamStem)) {
    const primary = detail.exams.find((e) => e.primary) || detail.exams[0];
    state.selectedExamStem = primary ? primary.stem : null;
  }
  return detail;
}

// Built each time the menu opens, so its labels follow the dashboard language.
function projectMenu(isExternal = false) {
  const items = [
    { id: "open", icon: "arrowRight", label: t("Mở dự án") },
    { id: "folder", icon: "folder", label: t("Mở thư mục") },
    { id: "word", icon: "externalLink", label: t("Mở Word") },
    { id: "settings", icon: "sliders", label: t("Thiết lập dự án…") },
    { id: "rename", icon: "edit", label: t("Đổi tên…") },
    { group: t("Đề Word theo mẫu") },
    { id: "sync", icon: "sync", label: "Sync" },
    { id: "build", icon: "hammer", label: "Build .docx" },
    { id: "check", icon: "shieldCheck", label: "Check" },
    { id: "preview", icon: "image", label: t("Dựng bản xem trước") },
    { group: "TESTYWHERE", tw: true },
    { id: "testywhere_build", icon: "globe", label: t("Tạo Testywhere"), tw: true },
    { separator: true },
  ];
  if (isExternal) {
    items.push({ id: "unlink", icon: "x", label: t("Gỡ khỏi danh sách") });
  }
  items.push({ id: "delete", icon: "trash", label: t("Xóa dự án"), danger: true });
  return items;
}

async function unlinkExternalProject(id, displayName) {
  try {
    await api(`/api/projects/${encodeURIComponent(id)}/unlink`, { method: "POST", json: {} });
  } catch (err) {
    return toast(err.message, "bad");
  }
  toast(t("Đã gỡ \"{name}\" khỏi danh sách (thư mục gốc vẫn còn nguyên).", { name: displayName || id }), "ok");
  if (state.selectedProject && projKey(state.selectedProject) === id) {
    state.selectedProject = null;
    $("#project-detail-view").classList.add("hidden");
    $("#projects-list-view").classList.remove("hidden");
  }
  await refreshAll();
}

// Ask for a new name and rename the project's folder. The server answers a refusal with a code,
// said here in the dashboard language.
async function renameProject(id) {
  const currentName = projDisplayName(id);
  const answer = prompt(t("Tên mới cho dự án \"{name}\":", { name: currentName }), currentName);
  if (answer === null) return;
  const newName = answer.trim();
  if (!newName || newName === currentName) return;
  let res;
  try {
    res = await api(`/api/projects/${encodeURIComponent(id)}/rename`, { method: "POST", json: { name: newName } });
  } catch (err) {
    const reasons = {
      invalid_name: t("Tên không hợp lệ: không dùng các ký tự \\ / : * ? \" < > | và không kết thúc bằng dấu chấm."),
      name_taken: t("Đã có dự án tên \"{name}\".", { name: newName }),
      in_use: t("Không đổi tên được vì có file trong dự án đang mở (ví dụ file Word). Đóng file rồi thử lại."),
      "A command is running on this project": t("Dự án đang chạy một lệnh. Chờ lệnh xong rồi thử lại."),
    };
    return toast(reasons[err.message] || err.message, "bad");
  }
  toast(t("Đã đổi tên dự án thành \"{name}\".", { name: newName }), "ok");
  // The open project page follows the new name and id.
  if (state.selectedProject && projKey(state.selectedProject) === id) {
    state.selectedProject.id = res.id || newName;
    state.selectedProject.name = newName;
  }
  await refreshAll();
}

function confirmProjectDelete(name) {
  return confirm(
    t("Xóa dự án \"{name}\"?\n\nCả thư mục (đề .md, .docx, raw/, media/, trang Testywhere...) sẽ được chuyển vào Thùng rác của Windows. Có thể khôi phục từ Thùng rác.", { name })
  );
}

// --- Project settings -------------------------------------------------------------------------

async function openProjectSettings(name) {
  let data;
  try {
    data = await api(`/api/projects/${encodeURIComponent(name)}/settings`);
  } catch (err) {
    return toast(err.message, "bad");
  }
  state.settingsProject = data;
  $("#project-settings-name").textContent = data.name || name;
  const tpl = data.template && data.template.name ? `${data.template.name} ${data.template.version || ""}`.trim() : "—";
  const facts = [
    [t("Nền tảng"), (data.platform || "—").toUpperCase()],
    [t("Mẫu đề"), tpl],
    [t("Bộ đề chính"), data.primary || t("chưa Build lần nào")],
    [t("Đầu ra"), data.output === "testywhere" ? t("Trang Testywhere") : t("File Word .docx")],
  ];
  $("#project-settings-facts").innerHTML = facts
    .map(([k, v]) => `<div><dt>${esc(k)}</dt><dd>${esc(v)}</dd></div>`)
    .join("");
  const files = [...data.word_files];
  // A Word file the project names but that is no longer loaded stays visible, not choosable.
  const options = files.map(
    (f) => `<option value="${esc(f)}">${f === "default" ? tHtml("Mặc định (có sẵn trong plugin)") : esc(f)}</option>`
  );
  if (!files.includes(data.reference_docx)) {
    options.push(`<option value="${esc(data.reference_docx)}" disabled>${tHtml("{name} (chưa nạp)", { name: esc(data.reference_docx) })}</option>`);
  }
  const select = $("#select-project-word");
  select.innerHTML = options.join("");
  select.value = data.reference_docx;
  openModal("modal-project-settings", "#select-project-word");
}

async function saveProjectSettings() {
  const data = state.settingsProject;
  if (!data) return;
  const value = $("#select-project-word").value;
  if (value === data.reference_docx) return closeModal("modal-project-settings");
  try {
    await api(`/api/projects/${encodeURIComponent(data.id || data.name)}/settings`, {
      method: "PATCH",
      json: { reference_docx: value },
    });
  } catch (err) {
    return toast(err.message, "bad");
  }
  closeModal("modal-project-settings");
  toast(t("Đã lưu thiết lập dự án \"{name}\".", { name: data.name }), "ok");
  refreshAll();
}

async function runProjectMenuCommand(name, id) {
  if (id === "open") return openProject(name);
  if (id === "settings") return openProjectSettings(name);
  if (id === "rename") return renameProject(name);
  if (id === "unlink") return unlinkExternalProject(name, projDisplayName(name));
  // From the list, the project is selected only while its command starts: a selected project
  // means "detail page open" to the refresh, which would otherwise jump into it when the job ends.
  const fromList = $("#project-detail-view").classList.contains("hidden");
  const previous = state.selectedProject;
  try {
    await selectProjectQuietly(name);
  } catch (err) {
    return toast(err.message, "bad");
  }
  try {
    runProjectMenuAction(name, id);
  } finally {
    if (fromList) state.selectedProject = null;
    else if (previous && previous.name !== name) state.selectedProject = previous;
  }
}

function runProjectMenuAction(name, id) {
  const exam = currentExam();
  if (id === "folder") return openLocal("folder");
  if (id === "word") {
    if (!exam || !exam.docx) return toast(t("Chưa có file .docx cho bộ đề này."), "bad");
    return openLocal("docx", exam.docx);
  }
  if (id === "delete") {
    if (confirmProjectDelete(projDisplayName(name))) runJob({ action: "project_delete", project: name });
    return;
  }
  triggerProjectJob(id);
}

function closeProjectMenu(restoreFocus = true) {
  const menu = $("#project-menu");
  if (!menu || menu.classList.contains("hidden")) return;
  menu.classList.add("hidden");
  if (restoreFocus && state.menuOrigin && document.contains(state.menuOrigin)) state.menuOrigin.focus();
  state.menuOrigin = null;
}

function openProjectMenu(origin, x, y) {
  const name = origin.dataset.openProject;
  const found = state.projects.find((p) => projKey(p) === name);
  const menu = $("#project-menu");
  menu.innerHTML =
    `<div class="ctx-title">${esc(found ? found.name : name)}</div>` +
    projectMenu(Boolean(found && found.external)).map((it) => {
      if (it.separator) return `<div class="ctx-sep" role="separator"></div>`;
      if (it.group) return `<div class="ctx-group${it.tw ? " tw" : ""}" role="presentation">${esc(it.group)}</div>`;
      const cls = `ctx-item${it.danger ? " danger" : ""}${it.tw ? " tw" : ""}`;
      return `<button type="button" class="${cls}" role="menuitem" tabindex="-1" data-cmd="${it.id}">${window.tmIcon(it.icon, 15)}<span>${esc(it.label)}</span></button>`;
    }).join("");
  state.menuOrigin = origin;
  menu.classList.remove("hidden");
  // Keep the whole menu on screen, opening up or to the left near an edge.
  // offsetWidth/Height: the real size, not the size scaled down by the opening animation.
  const box = { width: menu.offsetWidth, height: menu.offsetHeight };
  const left = Math.min(x, window.innerWidth - box.width - 8);
  const top = y + box.height > window.innerHeight - 8 ? Math.max(8, y - box.height) : y;
  menu.style.left = `${Math.max(8, left)}px`;
  menu.style.top = `${top}px`;
  menu.style.transformOrigin = `${x - left}px ${y >= top ? 0 : box.height}px`;
  menu.querySelectorAll("[data-cmd]").forEach((btn) =>
    btn.addEventListener("click", () => {
      closeProjectMenu(false);
      runProjectMenuCommand(name, btn.dataset.cmd);
    })
  );
  menu.querySelector("[data-cmd]").focus();
}

function initProjectMenu() {
  const menu = $("#project-menu");
  // Right-click (or the Menu key / Shift+F10 on a focused card) on a card or a table row.
  document.addEventListener("contextmenu", (e) => {
    const origin = e.target.closest("#project-grid [data-open-project], #project-table-wrap [data-open-project]");
    if (!origin) return closeProjectMenu(false);
    e.preventDefault();
    if (e.clientX || e.clientY) return openProjectMenu(origin, e.clientX, e.clientY);
    const r = origin.getBoundingClientRect();
    openProjectMenu(origin, r.left + 16, r.top + Math.min(r.height, 40));
  });
  document.addEventListener("pointerdown", (e) => {
    if (!menu.contains(e.target)) closeProjectMenu(false);
  });
  window.addEventListener("resize", () => closeProjectMenu(false));
  document.addEventListener("scroll", () => closeProjectMenu(false), true);
  menu.addEventListener("keydown", (e) => {
    const items = [...menu.querySelectorAll("[data-cmd]")];
    const i = items.indexOf(document.activeElement);
    if (e.key === "ArrowDown") items[(i + 1) % items.length].focus();
    else if (e.key === "ArrowUp") items[(i - 1 + items.length) % items.length].focus();
    else if (e.key === "Home") items[0].focus();
    else if (e.key === "End") items[items.length - 1].focus();
    else if (e.key === "Escape" || e.key === "Tab") closeProjectMenu(true);
    else return;
    e.preventDefault();
  });
}

async function openProject(name, silent = false) {
  try {
    const detail = await api(`/api/projects/${encodeURIComponent(name)}`);
    state.selectedProject = detail;
    state.previewIndex = 0;
    if (!detail.exams.some((e) => e.stem === state.selectedExamStem)) {
      const primary = detail.exams.find((e) => e.primary) || detail.exams[0];
      state.selectedExamStem = primary ? primary.stem : null;
    }
    $("#projects-list-view").classList.add("hidden");
    $("#project-detail-view").classList.remove("hidden");
    renderProjectDetail();
  } catch (err) {
    if (!silent) toast(err.message, "bad");
  }
}

function currentExam() {
  if (!state.selectedProject) return null;
  return state.selectedProject.exams.find((e) => e.stem === state.selectedExamStem) || null;
}

function renderProjectDetail() {
  const p = state.selectedProject;
  if (!p) return;
  $("#detail-project-name").textContent = p.name;
  $("#detail-project-name").title = p.path || "";
  $("#detail-project-platform").textContent = (projectPlatform(p) || "—").toUpperCase();
  $("#btn-unlink-project").classList.toggle("hidden", !p.external);

  // Segmented exam set pills
  const pillsEl = $("#exam-set-pills");
  if (p.exams.length) {
    pillsEl.innerHTML = p.exams
      .map(
        (e) => `<button type="button" class="exam-pill-btn" data-exam-stem="${esc(e.stem)}" aria-pressed="${e.stem === state.selectedExamStem}">
          ${e.primary ? window.tmIcon("star", 13) : window.tmIcon("fileText", 13)}
          <span>${esc(e.md)}</span>
          <span class="pill">${esc(e.platform.toUpperCase())}</span>
        </button>`
      )
      .join("");
    pillsEl.querySelectorAll("[data-exam-stem]").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.selectedExamStem = btn.dataset.examStem;
        pillsEl.querySelectorAll("[data-exam-stem]").forEach((b) =>
          b.setAttribute("aria-pressed", String(b === btn))
        );
        renderSelectedExam();
      });
    });
  } else {
    pillsEl.innerHTML = `<span class="muted small">${tHtml("Chưa có file .md đề nào trong dự án.")}</span>`;
  }

  renderSelectedExam();

  // Raw files
  const rawList = $("#raw-file-list");
  rawList.innerHTML = p.raw_files.length
    ? p.raw_files
        .map(
          (f) => `<li>
            <button type="button" class="raw-file-open inline-group" data-raw-file="${esc(f.name)}" title="${tHtml("Mở {name}", { name: f.name })}">${window.tmIcon("fileText", 14)}<span>${esc(f.name)}</span></button>
            <span class="muted small tabular">${fmtSize(f.size)}</span>
          </li>`
        )
        .join("")
    : `<li class="muted small">${tHtml("Chưa có file nguồn trong raw/.")}</li>`;
  rawList.querySelectorAll("[data-raw-file]").forEach((btn) => {
    btn.addEventListener("click", () => openLocal("raw_file", btn.dataset.rawFile));
  });

  // Report (both rendered and raw)
  const reportText = p.report_markdown || "";
  $("#report-viewer").textContent = reportText || t("(Chưa có file report.md)");
  $("#report-rendered").innerHTML = reportText ? renderSimpleMarkdown(reportText) : `<p class="muted">${tHtml("Chưa có file report.md.")}</p>`;

  // Previews
  renderPreviewThumbs();
  renderPreviewStage();

  // Testywhere HTML files
  const ltList = $("#lt-file-list");
  ltList.innerHTML = p.testywhere_files.length
    ? p.testywhere_files
        .map((f) => {
          const viewUrl = `/api/projects/${encodeURIComponent(projKey(p))}/file?kind=testywhere&file=${encodeURIComponent(f.name)}`;
          return `<div class="lt-item">
            <div class="inline-group">
              ${window.tmIcon("globe", 16)}
              <strong>${esc(f.name)}</strong>
              <span class="muted small tabular">(${fmtSize(f.size)})</span>
            </div>
            <div class="inline-group">
              <a class="btn btn-primary btn-sm" href="${viewUrl}" target="_blank" rel="noopener">
                ${window.tmIcon("externalLink", 14)}<span>${tHtml("Mở làm thử")}</span>
              </a>
              <button type="button" class="btn btn-secondary btn-sm" data-export-lt="${esc(f.name)}">
                ${window.tmIcon("repeat", 14)}<span>${tHtml("Xuất lại .md")}</span>
              </button>
            </div>
          </div>`;
        })
        .join("")
    : `<div class="muted small">${tHtml("Chưa có trang Testywhere. Chọn giao diện rồi bấm \"Tạo Testywhere\".")}</div>`;

  ltList.querySelectorAll("[data-export-lt]").forEach((btn) => {
    btn.addEventListener("click", () =>
      runJob({ action: "testywhere_export", project: projKey(p), file: btn.dataset.exportLt })
    );
  });

  // Media gallery
  const mediaGrid = $("#media-grid");
  mediaGrid.innerHTML = p.media_files.length
    ? p.media_files
        .map((m) => {
          const url = `/api/projects/${encodeURIComponent(projKey(p))}/file?kind=media&file=${encodeURIComponent(m.name)}`;
          const srcBtn = m.source_file
            ? `<button type="button" class="btn btn-ghost btn-sm" data-view-src="${esc(m.source_file)}">${window.tmIcon("code", 13)}<span>${esc(m.source_file)}</span></button>`
            : "";
          return `<div class="media-card">
            <img src="${url}" loading="lazy" alt="${esc(m.name)}">
            <div class="media-card-body">
              <div class="media-card-name">${esc(m.name)}</div>
              <div class="inline-group">
                <span class="muted small tabular">${fmtSize(m.size)}</span>
                ${srcBtn}
              </div>
            </div>
          </div>`;
        })
        .join("")
    : `<div class="muted small">${tHtml("Thư mục media/ đang trống.")}</div>`;

  mediaGrid.querySelectorAll("[data-view-src]").forEach((btn) => {
    btn.addEventListener("click", () => openMediaSourceModal(projKey(p), btn.dataset.viewSrc));
  });

  updatePromptBuilder();
}

// The Overview tab: the project's name, a one-line description, and its files for the selected
// exam. The source and the Word file always show (missing ones greyed out); the Markdown, the
// embedded-image Markdown and the Testywhere page only once they exist. Each file opens in the
// program Windows uses for it.
function renderOverview() {
  const p = state.selectedProject;
  if (!p) return;
  const exam = currentExam();
  $("#overview-name").textContent = p.name;

  const parts = [t("Đề {platform}", { platform: (projectPlatform(p) || "—").toUpperCase() })];
  if (exam) parts.push(t("{count} câu", { count: exam.questions }));
  parts.push(t("{count} bộ đề", { count: p.exams.length }));
  parts.push(t("{count} file nguồn", { count: p.raw_files.length }));
  if (exam?.unknown_marks) parts.push(t("{count} chỗ [???]", { count: exam.unknown_marks }));
  if (exam?.unsynced_word_edits) parts.push(t("Word sửa chưa Sync"));
  $("#overview-summary").textContent = parts.join(" · ");

  const wordOutput = p.output !== "testywhere";
  // The source: one file opens itself; several are listed (and open) in the raw/ card beside.
  const oneRaw = p.raw_files.length === 1 ? p.raw_files[0].name : "";
  const rawName = oneRaw || (p.raw_files.length ? t("{count} file trong raw/", { count: p.raw_files.length }) : "");
  const files = [
    { label: t("Đề gốc"), name: rawName, target: oneRaw ? "raw_file" : "raw", file: oneRaw, present: p.raw_files.length > 0, always: true, icon: "upload" },
    { label: t("Đề Word"), name: exam?.docx, target: "docx", file: exam?.docx, present: Boolean(exam?.docx), always: wordOutput, icon: "fileText" },
    { label: t("Đề Markdown"), name: exam?.md, target: "md", file: exam?.md, present: Boolean(exam?.md), always: false, icon: "code" },
    { label: t("Markdown Nhúng"), name: exam?.base64_md, target: "md", file: exam?.base64_md, present: Boolean(exam?.base64_md), always: false, icon: "package" },
    { label: "Testywhere", name: exam?.testywhere, target: "testywhere", file: exam?.testywhere, present: Boolean(exam?.testywhere), always: !wordOutput, icon: "globe" },
    // The project's images, as a folder: it has no single file to open.
    { label: t("Hình ảnh"), name: t("{count} ảnh trong media/", { count: p.media_files.length }), target: "media", file: "", present: p.media_files.length > 0, always: false, icon: "image" },
  ].filter((f) => f.present || f.always);

  // Each present file: "Mở tệp" opens it, "Mở thư mục" opens its folder with it selected.
  // Several source files: only the raw/ folder opens.
  const list = $("#overview-files");
  list.innerHTML = files
    .map((f) => {
      const data = `data-target="${esc(f.target)}" data-file="${esc(f.file || "")}"`;
      const actions = !f.present
        ? ""
        : `<div class="overview-file-actions">
            ${f.file ? `<button type="button" class="btn btn-ghost btn-sm" data-open="file" ${data} title="${tHtml("Mở {name}", { name: f.name })}">${window.tmIcon("externalLink", 14)}<span>${tHtml("Mở tệp")}</span></button>` : ""}
            <button type="button" class="btn btn-ghost btn-sm" data-open="folder" ${data} title="${tHtml("Mở thư mục chứa {name}", { name: f.name })}">${window.tmIcon("folder", 14)}<span>${tHtml("Mở thư mục")}</span></button>
          </div>`;
      return `<li class="overview-file${f.present ? "" : " missing"}">
        ${window.tmIcon(f.icon, 16)}
        <span class="overview-file-label">${esc(f.label)}</span>
        <span class="overview-file-name">${f.present ? esc(f.name) : tHtml("Chưa có")}</span>
        ${actions}
      </li>`;
    })
    .join("");
  list.querySelectorAll("[data-open]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const { target, file } = btn.dataset;
      // A folder target (raw/) opens as it is; a file opens, or opens its folder with it selected.
      openLocal(target, file, btn.dataset.open === "folder" && Boolean(file));
    });
  });
}

function renderSelectedExam() {
  const exam = currentExam();
  const syncPill = $("#detail-project-sync");
  const unsyncedBanner = $("#unsynced-banner");
  const meta = $("#exam-set-meta");

  renderOverview();
  if (!exam) {
    syncPill.className = "pill";
    syncPill.textContent = t("Chưa có đề");
    unsyncedBanner.classList.add("hidden");
    meta.textContent = "";
    return;
  }

  syncPill.outerHTML = syncBadgeHtml(exam.sync_state).replace('class="pill', 'id="detail-project-sync" class="pill');
  unsyncedBanner.classList.toggle("hidden", !exam.unsynced_word_edits);
  const targetPlat = examSyntax(exam.platform) === "olm" ? "AZOTA" : "OLM";
  $("#label-job-convert").textContent = `Convert → ${targetPlat}`;
  meta.textContent = t("{questions} câu · {lines} dòng · {unknown} mục [???] · {size}", {
    questions: exam.questions,
    lines: exam.lines,
    unknown: exam.unknown_marks,
    size: fmtSize(exam.md_size),
  });
  $("#btn-md-only-unknown").textContent = t("Chỉ hiện [???] ({count})", { count: exam.unknown_marks });

  if ($("#subpanel-markdown").classList.contains("active")) {
    loadExamMarkdown();
  }
}

function renderPreviewThumbs() {
  const p = state.selectedProject;
  const thumbs = $("#preview-thumbs");
  if (!p || !p.preview_files.length) {
    thumbs.innerHTML = "";
    return;
  }
  thumbs.innerHTML = p.preview_files
    .map((f, idx) => {
      const url = `/api/projects/${encodeURIComponent(projKey(p))}/file?kind=preview&file=${encodeURIComponent(f.name)}`;
      return `<button type="button" class="preview-thumb" data-page-idx="${idx}" aria-pressed="${idx === state.previewIndex}">
        <img src="${url}" loading="lazy" alt="${tHtml("Trang {n}", { n: idx + 1 })}">
        <span>${tHtml("Trang {n}", { n: idx + 1 })}</span>
      </button>`;
    })
    .join("");
  thumbs.querySelectorAll("[data-page-idx]").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.previewIndex = Number(btn.dataset.pageIdx);
      renderPreviewThumbs();
      renderPreviewStage();
    });
  });
}

function stepPreviewPage(delta) {
  const total = state.selectedProject?.preview_files?.length || 0;
  if (!total) return;
  state.previewIndex = Math.max(0, Math.min(total - 1, state.previewIndex + delta));
  renderPreviewThumbs();
  renderPreviewStage();
}

function renderPreviewStage() {
  const p = state.selectedProject;
  const files = p?.preview_files || [];
  const stage = $("#preview-stage");
  $("#preview-page-counter").textContent = files.length ? `${state.previewIndex + 1} / ${files.length}` : "0 / 0";
  $("#btn-prev-page").disabled = state.previewIndex <= 0;
  $("#btn-next-page").disabled = state.previewIndex >= files.length - 1;
  if (!files.length) {
    stage.innerHTML = `<p class="muted">${tHtml("Chưa có ảnh xem trước. Bấm \"Dựng bản xem trước\" ở thanh công cụ phía trên.")}</p>`;
    return;
  }
  const f = files[state.previewIndex] || files[0];
  const url = `/api/projects/${encodeURIComponent(projKey(p))}/file?kind=preview&file=${encodeURIComponent(f.name)}`;
  const widthStyle = state.previewZoom === "fit" ? "max-width:100%;width:auto" : `width:${state.previewZoom}%`;
  stage.innerHTML = `<img src="${url}" style="${widthStyle}" alt="${tHtml("Xem trước trang {n}", { n: state.previewIndex + 1 })}">`;
}

async function loadExamMarkdown() {
  const p = state.selectedProject;
  const exam = currentExam();
  if (!p || !exam) {
    state.currentMdContent = "";
    $("#md-viewer").innerHTML = `<div class="muted small" style="padding:12px">${tHtml("Chưa có file .md.")}</div>`;
    return;
  }
  $("#md-viewer").innerHTML = `<div style="padding:14px"><div class="skeleton"></div></div>`;
  try {
    const res = await api(
      `/api/projects/${encodeURIComponent(projKey(p))}/text?kind=exam_md&file=${encodeURIComponent(exam.md)}`
    );
    $("#md-source-title").textContent = res.name;
    state.currentMdContent = res.content || "";
    renderFilteredMarkdown();
  } catch (err) {
    toast(err.message, "bad");
  }
}

function renderFilteredMarkdown() {
  const q = $("#md-search").value.trim().toLowerCase();
  const lines = state.currentMdContent.split("\n");
  const rows = [];
  for (let i = 0; i < lines.length; i++) {
    const line = lines[i];
    const hasUnknown = line.includes("[???]");
    if (state.mdOnlyUnknown && !hasUnknown) continue;
    if (q && !line.toLowerCase().includes(q)) continue;
    rows.push(
      `<div class="code-line ${hasUnknown ? "highlight" : ""}">
        <span class="code-ln">${i + 1}</span>
        <span class="code-txt">${esc(line) || " "}</span>
      </div>`
    );
  }
  $("#md-viewer").innerHTML = rows.length
    ? rows.join("")
    : `<div class="muted small" style="padding:14px">${tHtml("Không có dòng nào khớp bộ lọc hiện tại.")}</div>`;
}

function renderSimpleMarkdown(md) {
  const lines = md.replace(/\r\n/g, "\n").split("\n");
  const out = [];
  let inList = false;
  let inTable = false;

  const fmtInline = (s) =>
    esc(s)
      .replace(/`([^`]+)`/g, "<code>$1</code>")
      .replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>");

  const closeBlocks = () => {
    if (inList) {
      out.push("</ul>");
      inList = false;
    }
    if (inTable) {
      out.push("</tbody></table>");
      inTable = false;
    }
  };

  for (let i = 0; i < lines.length; i++) {
    const raw = lines[i];
    const trimmed = raw.trim();
    if (!trimmed) {
      closeBlocks();
      continue;
    }
    if (trimmed.startsWith("|") && trimmed.endsWith("|")) {
      if (inList) {
        out.push("</ul>");
        inList = false;
      }
      const cells = trimmed.slice(1, -1).split("|").map((c) => c.trim());
      if (cells.every((c) => /^[-:]+$/.test(c))) continue;
      if (!inTable) {
        inTable = true;
        out.push(`<table><thead><tr>${cells.map((c) => `<th>${fmtInline(c)}</th>`).join("")}</tr></thead><tbody>`);
      } else {
        out.push(`<tr>${cells.map((c) => `<td>${fmtInline(c)}</td>`).join("")}</tr>`);
      }
      continue;
    }
    if (inTable) {
      out.push("</tbody></table>");
      inTable = false;
    }
    if (trimmed.startsWith("### ")) {
      closeBlocks();
      out.push(`<h3>${fmtInline(trimmed.slice(4))}</h3>`);
    } else if (trimmed.startsWith("## ")) {
      closeBlocks();
      out.push(`<h2>${fmtInline(trimmed.slice(3))}</h2>`);
    } else if (trimmed.startsWith("# ")) {
      closeBlocks();
      out.push(`<h1>${fmtInline(trimmed.slice(2))}</h1>`);
    } else if (trimmed.startsWith("- ")) {
      if (!inList) {
        inList = true;
        out.push("<ul>");
      }
      out.push(`<li>${fmtInline(trimmed.slice(2))}</li>`);
    } else {
      closeBlocks();
      out.push(`<p>${fmtInline(trimmed)}</p>`);
    }
  }
  closeBlocks();
  return out.join("");
}

async function openMediaSourceModal(projName, filename) {
  try {
    const res = await api(
      `/api/projects/${encodeURIComponent(projName)}/text?kind=media_source&file=${encodeURIComponent(filename)}`
    );
    $("#modal-code-title").textContent = `media/${res.name}`;
    $("#modal-code-content").textContent = res.content;
    openModal("modal-code-viewer", "#btn-modal-copy-code");
  } catch (err) {
    toast(err.message, "bad");
  }
}

async function uploadRawFiles(fileList) {
  const p = state.selectedProject;
  if (!p || !fileList?.length) return;
  for (const file of Array.from(fileList)) {
    try {
      const resp = await fetch(
        `/api/projects/${encodeURIComponent(projKey(p))}/raw?filename=${encodeURIComponent(file.name)}`,
        {
          method: "POST",
          headers: { "X-TM-Request": "1", "Content-Type": "application/octet-stream" },
          body: file,
          credentials: "same-origin",
        }
      );
      const data = await resp.json().catch(() => ({}));
      if (!resp.ok) throw new Error(data.error || `HTTP ${resp.status}`);
      toast(t("Đã tải lên raw/{name}", { name: file.name }), "ok");
    } catch (err) {
      toast(`${file.name}: ${err.message}`, "bad");
    }
  }
  await openProject(projKey(p), true);
}

// Source files named by their path: the server copies them, so any size works
async function importRawPaths() {
  const p = state.selectedProject;
  const box = $("#raw-paths-input");
  const paths = box.value.split(/\r?\n/).map((line) => line.trim()).filter(Boolean);
  if (!p || !paths.length) {
    toast(t("Hãy dán ít nhất một đường dẫn file."), "bad");
    return;
  }
  try {
    const res = await api(`/api/projects/${encodeURIComponent(projKey(p))}/raw/import`, {
      method: "POST",
      json: { paths },
    });
    res.imported.forEach((f) => toast(t("Đã thêm raw/{name}", { name: f.filename }), "ok"));
    const reasons = {
      not_found: t("không tìm thấy file"),
      unsupported: t("chỉ nhận PDF, DOCX, PNG, JPG, WEBP"),
      already_in_raw: t("file đã nằm trong raw/"),
      read_failed: t("không đọc được file"),
    };
    res.errors.forEach((e) => toast(`${e.path}: ${reasons[e.error] || e.error}`, "bad"));
    // keep only the lines that failed, so they can be fixed and sent again
    box.value = res.errors.map((e) => e.path).join("\n");
  } catch (err) {
    toast(err.message, "bad");
  }
  await openProject(projKey(p), true);
}

function updatePromptBuilder() {
  const p = state.selectedProject;
  if (!p) return;
  const preset = $("#prompt-preset").value;
  const extra = $("#prompt-extra").value.trim();
  const exam = currentExam();
  const plat = (projectPlatform(p) || "olm").toUpperCase();
  let text = "";
  // The prompt goes to the AI agent in the dashboard language.
  if (preset === "create") {
    text =
      t("TestMation: dùng /tm-create để chuyển đổi các file nguồn trong \"{path}\" thành đề {platform}.", {
        path: `${p.path}\\raw`,
        platform: plat,
      }) + (extra ? " " + extra : "");
  } else if (preset === "fix_q") {
    text = t("TestMation: mở dự án \"{path}\" ({file}) và sửa theo yêu cầu sau, sau đó build + check lại: {request}", {
      path: p.path,
      file: exam ? exam.md : "",
      request: extra || t("Sửa câu ..."),
    });
  } else if (preset === "fix_unknown") {
    text = t("TestMation: kiểm tra tất cả chỗ đánh dấu [???] trong \"{path}\", đối chiếu lại đề gốc trong raw/ rồi sửa và build lại.", {
      path: `${p.path}\\${exam ? exam.md : ""}`,
    });
  } else if (preset === "draw_tikz") {
    text = t("TestMation: dùng /tm-tex-img vẽ hình cho dự án \"{path}\" (lưu vào media/ rồi cập nhật .md và build lại): {request}", {
      path: p.path,
      request: extra || t("Mô tả hình cần vẽ..."),
    });
  }
  $("#prompt-output").value = text;
}

// reveal: open the folder holding the file, with the file selected, instead of the file itself.
async function openLocal(target, file = "", reveal = false) {
  const p = state.selectedProject;
  if (!p) return;
  try {
    await api("/api/open-local", { method: "POST", json: { project: projKey(p), target, file, reveal } });
  } catch (err) {
    toast(err.message, "bad");
  }
}

function triggerProjectJob(action) {
  const p = state.selectedProject;
  const exam = currentExam();
  if (!p || !exam) return toast(t("Dự án chưa có file đề .md."), "bad");
  const payload = { action, project: projKey(p), file: exam.md };
  if (action === "preview") {
    if (!exam.docx) return toast(t("Cần chạy Build .docx trước khi dựng bản xem trước."), "bad");
    payload.file = exam.docx;
  }
  if (action === "convert") {
    payload.to = examSyntax(exam.platform) === "olm" ? "azota" : "olm";
  }
  if (action === "testywhere_build") {
    payload.theme = $("#select-lt-theme").value || "default";
  }
  runJob(payload);
}

// --- Settings (Accessible switches + segmented controls) ---

// The Testywhere group has its own tab next to Theme Studio; every other group sits in Settings.
// Both tabs share one list of unsaved changes and one save.
function renderSettings() {
  const ov = state.overview;
  if (!ov) return;
  const byKey = Object.fromEntries(ov.settings.map((s) => [s.key, s]));
  const groups = settingGroups();
  renderSettingsInto($("#settings-groups"), groups.filter((grp) => grp.id !== "testywhere"), byKey);
  renderSettingsInto($("#tw-settings-groups"), groups.filter((grp) => grp.id === "testywhere"), byKey);
  updateSettingsButtons();
}

function renderSettingsInto(container, groups, byKey) {
  if (!container) return;
  container.innerHTML = groups.map((grp) => {
    const rows = grp.keys
      .filter((k) => byKey[k])
      .map((k) => renderSettingControl(byKey[k]))
      .join("");
    return `<div class="card"><h3>${esc(grp.title)}</h3>${rows}</div>`;
  }).join("");

  // Accessible role="switch" toggles
  container.querySelectorAll("[data-switch-key]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const next = btn.getAttribute("aria-checked") !== "true";
      btn.setAttribute("aria-checked", String(next));
      const lbl = btn.parentElement.querySelector(".switch-label");
      if (lbl) lbl.textContent = next ? t("Đang bật (true)") : t("Đang tắt (false)");
      markSettingChange(btn.dataset.switchKey, next);
    });
  });

  // Segmented pill choices
  container.querySelectorAll("[data-seg-key]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const key = btn.dataset.segKey;
      const val = btn.dataset.segType === "int" ? Number(btn.dataset.segVal) : btn.dataset.segVal;
      btn.parentElement.querySelectorAll("[data-seg-key]").forEach((b) =>
        b.setAttribute("aria-pressed", String(b === btn))
      );
      markSettingChange(key, val);
    });
  });

  // Selects & text inputs
  container.querySelectorAll("[data-setting-key]").forEach((el) => {
    const key = el.dataset.settingKey;
    const onChange = () => markSettingChange(key, el.value);
    el.addEventListener("change", onChange);
    if (el.tagName === "INPUT") el.addEventListener("input", onChange);
  });

  // Extra platforms
  container.querySelectorAll("[data-extra-plat]").forEach((chk) => {
    chk.addEventListener("change", () => {
      const selected = Array.from(container.querySelectorAll("[data-extra-plat]:checked")).map(
        (c) => c.dataset.extraPlat
      );
      markSettingChange("extra_platforms", selected);
    });
  });

  bindSubexamEditor(container);
}

// Per-template keys are saved in config/template/<name>/settings.json of the active template.
function templateScopePill(item) {
  if (item.scope !== "template") return "";
  const name = state.overview?.settings_template || "";
  const label = name ? t("Mẫu: {name}", { name }) : t("Mẫu: chưa chọn (mặc định)");
  return ` <span class="pill" title="${tHtml("Lưu riêng cho từng mẫu")}">${esc(label)}</span>`;
}

// --- Setting previews ----------------------------------------------------------------------
// What a setting changes in the exam .md, written in the active template's syntax (OLM or
// Azota), so a teacher sees the effect of an option before saving it. Kept in step with
// agent-template/{olm,azota}/platform.md; the samples are shortened, not full templates.

function activeTemplatePlatform() {
  const tpl = (state.overview?.templates || []).find((item) => item.active);
  return tpl && tpl.platform === "azota" ? "azota" : "olm";
}

// i18n-ignore-start: the samples below are exam file content written in the platform's own
// (Vietnamese) syntax, so they stay as they are in both dashboard languages.
const PREVIEW_SYNTAX = {
  olm: {
    part: (n, title) => `# PHẦN ${n}: ${title}`,
    q: (n) => `## **Câu ${n}.**`,
    correct: "**[A]{.underline}.** Phương án A",
    solution: ["**[HDG] Giải thích:**"],
    answer: [],
  },
  azota: {
    part: (n, title) => `# PHẦN ${["I", "II", "III"][n - 1]}: ${title}`,
    q: (n) => `## **Câu ${n}:**`,
    correct: "**A.** Phương án A",
    solution: ["**Lời giải**", "Đáp án: A", "**Giải thích:**"],
    answer: [],
  },
};

const VERDICT_LINES = [
  "**✔** “Phương án A”: **ĐÚNG.** Lý do",
  "**✘** “Phương án B”: **SAI.** Lý do",
  "**✘** “Phương án C”: **SAI.** Lý do",
  "**✘** “Phương án D”: **SAI.** Lý do",
];

function mcqPreview(plat, { detail = "full", equivalent = false } = {}) {
  const s = PREVIEW_SYNTAX[plat];
  const lines = [`${s.q(1)} Nội dung câu hỏi`, s.correct, "**B.** Phương án B", "**C.** Phương án C", "**D.** Phương án D"];
  lines.push(...s.solution, "Các bước làm, dẫn chứng");
  if (detail === "full") lines.push(...VERDICT_LINES);
  if (equivalent) {
    lines.push(
      "**Hướng dẫn giải các câu tương đương**",
      "**Cách thông thường:** Dữ kiện, công thức, các bước giải",
      "**Cách ngắn gọn:** Cách giải ngắn hơn, nếu có"
    );
  }
  return lines;
}

function numberingPreview(plat, value) {
  const s = PREVIEW_SYNTAX[plat];
  const mode = value === "platform" ? (plat === "olm" ? "continuous" : "per_part") : value;
  const second = mode === "per_part" ? [1, 2] : [3, 4];
  return [
    s.part(1, "TRẮC NGHIỆM NHIỀU LỰA CHỌN"),
    `${s.q(1)} …`,
    `${s.q(2)} …`,
    s.part(2, "TRẮC NGHIỆM ĐÚNG – SAI"),
    `${s.q(second[0])} …`,
    `${s.q(second[1])} …`,
  ];
}

function groupsPreview(plat, value) {
  const s = PREVIEW_SYNTAX[plat];
  const on = value === "platform" ? plat === "olm" : value === "on";
  if (!on) {
    return [
      `${s.q(3)} Dữ kiện chung (chép lại). Câu con thứ nhất`,
      "…",
      `${s.q(4)} Dữ kiện chung (chép lại). Câu con thứ hai`,
      "…",
    ];
  }
  if (plat === "olm") {
    return ["**[DIV]**", "Sử dụng các thông tin sau cho Câu 3 và Câu 4:", "Dữ kiện chung", `${s.q(3)} Câu con thứ nhất`, "…", `${s.q(4)} Câu con thứ hai`, "…", "**[ONE]**"];
  }
  return ["# Câu hỏi chùm 1.", "Sử dụng các thông tin sau cho Câu 3 và Câu 4:", "Dữ kiện chung", `${s.q(3)} Câu con thứ nhất`, "…", `${s.q(4)} Câu con thứ hai`, "…"];
}

function translationPreview(plat, on) {
  const s = PREVIEW_SYNTAX[plat];
  const lines = [
    `${s.q(1).replace("Câu", "Question")} She ____ to school every day.`,
    s.correct.replace("Phương án A", "goes"),
    "**B.** go",
    "**C.** going",
    "**D.** gone",
    ...s.solution,
  ];
  if (on) lines.push("**Dịch:** Cô ấy **đi** học mỗi ngày.");
  lines.push("Chủ ngữ số ít, thì hiện tại đơn → động từ thêm -es.");
  return lines;
}

function essayPreview(plat, value) {
  if (value === "skip") {
    return [
      "Đề: không có câu này.",
      "report.md, mục Cần xem lại:",
      "- Câu tự luận 1 (bỏ khỏi đề): Tính quãng đường xe đi được…",
    ];
  }
  const s = PREVIEW_SYNTAX[plat];
  if (plat === "olm") {
    return [s.part(3, "TRẮC NGHIỆM TRẢ LỜI NGẮN"), `${s.q(1)} Tính quãng đường xe đi được (km)`, "**Trả lời:** [[12,5||12.5]]", "**[HDG] Giải thích:**", "**Tóm tắt:**", "…"];
  }
  return [s.part(3, "TRẮC NGHIỆM TRẢ LỜI NGẮN"), `${s.q(1)} Tính quãng đường xe đi được (km)`, "**Lời giải**", "Đáp án: 12,5 | 12.5", "**Tóm tắt:**", "…"];
}

function azotaStylePreview(value) {
  if (Number(value) === 2) {
    return ["## **Câu 1:** Nội dung câu hỏi", "\\***A.** Phương án A", "**B.** Phương án B", "**C.** Phương án C", "**D.** Phương án D", "**Lời giải**", "**Giải thích:**", "…"];
  }
  return ["## **Câu 1:** Nội dung câu hỏi", "**A.** Phương án A", "**B.** Phương án B", "**C.** Phương án C", "**D.** Phương án D", "**Lời giải**", "Đáp án: A", "**Giải thích:**", "…"];
}
// i18n-ignore-end

const SETTING_PREVIEWS = {
  azota_answer_style: { platform: () => "azota", lines: (v) => azotaStylePreview(v) },
  numbering: { lines: (v, p) => numberingPreview(p, v) },
  groups: { lines: (v, p) => groupsPreview(p, v) },
  solution_detail: { lines: (v, p) => mcqPreview(p, { detail: v }) },
  equivalent_question: { lines: (v, p) => mcqPreview(p, { equivalent: Boolean(v) }) },
  translation: { lines: (v, p) => translationPreview(p, Boolean(v)) },
  essay_numeric: { lines: (v, p) => essayPreview(p, v) },
};

function settingPreviewHtml(key, value) {
  const spec = SETTING_PREVIEWS[key];
  if (!spec) return "";
  const plat = spec.platform ? spec.platform() : activeTemplatePlatform();
  const label = plat === "azota" ? "Azota" : "OLM";
  const lines = spec.lines(value, plat);
  return `<div class="setting-preview" data-preview-key="${esc(key)}">
    <figure class="preview-md">
      <figcaption>${tHtml("File .md ({platform})", { platform: label })}</figcaption>
      <pre>${esc(lines.join("\n"))}</pre>
    </figure>
    <figure class="preview-docx">
      <figcaption>${tHtml("File Word .docx (mô phỏng)")}</figcaption>
      <div class="docx-page">${wordPreviewHtml(lines)}</div>
    </figure>
  </div>`;
}

// How Pandoc lays the same lines out with the plugin's default reference.docx: every line a
// paragraph in Times New Roman 13 pt, `#`/`##` lines in Heading 1/2 (same font, not bold, only
// more space above), `**…**` bold, `[…]{.underline}` underlined, `\*` a literal star.
// Other text, such as `[HDG]` or `[[12,5||12.5]]`, prints as written.
function wordPreviewInline(text) {
  return esc(text)
    .replace(/\\\*/g, "&#42;")
    .replace(/\[([^\]]+)\]\{\.underline\}/g, "<u>$1</u>")
    .replace(/\*\*(.+?)\*\*/g, "<b>$1</b>");
}

function wordPreviewHtml(lines) {
  return lines
    .map((line) => {
      const heading = /^(#{1,2}) (.*)$/.exec(line);
      if (heading) return `<p class="w-h${heading[1].length}">${wordPreviewInline(heading[2])}</p>`;
      return `<p>${wordPreviewInline(line)}</p>`;
    })
    .join("");
}

function refreshSettingPreview(key, value) {
  const box = document.querySelector(`.setting-preview[data-preview-key="${CSS.escape(key)}"]`);
  if (box) box.outerHTML = settingPreviewHtml(key, value);
}

// --- Setting help ----------------------------------------------------------------------------
// The settings page shows each setting's meaning one idea per line: a lead line, then one line
// per option. Same wording as the `settings.key.*` messages (one line each, for `config list`);
// a key missing here falls back to that message, split at "; ". Built on each render so it
// follows the dashboard language (the message follows the plugin's `language` setting).
function settingHelp() {
  return {
    language: [t("Ngôn ngữ của thông báo"), ["vi", t("Tiếng Việt")], ["en", t("Tiếng Anh")]],
    projects_root: [
      t("Thư mục cha của các dự án đề cương"),
      t("~/Documents là thư mục Documents thật của Windows, kể cả khi nằm trong OneDrive"),
    ],
    platform: [t("Mẫu đang dùng, ghi bằng tên một mẫu đã nạp (ví dụ olm, azota)"), t("Để trống tới khi người dùng chọn")],
    extra_platforms: [t("Nền tảng làm thêm, ghi bằng mã nền tảng"), ["olm", "OLM"], ["azota", "Azota"], ["testywhere", t("Trang Testywhere")]],
    merge_sources: [
      t("Cách gom các file nguồn trong raw/"),
      ["one", t("gộp mọi file trong raw/ thành một đề cương")],
      ["per_file", t("mỗi file nguồn một đề")],
    ],
    tex_engine: [t("Trình biên dịch TeX"), ["pdflatex", ""], ["lualatex", ""]],
    "testywhere.theme": [
      t("Tên giao diện của Testywhere"),
      t("Giao diện có giao diện con thì viết <giao diện>/<giao diện con>, ví dụ the_world/the_end"),
    ],
    "testywhere.language": [
      t("Ngôn ngữ của nút bấm và thông báo trên trang Testywhere (nội dung đề giữ nguyên)"),
      ["vi", t("Tiếng Việt")],
      ["en", t("Tiếng Anh")],
    ],
    "testywhere.subexam": [
      t("Số câu rút cho từng phần của đề con, ví dụ {\"1\": 12, \"2\": 4, \"3\": 6}"),
      t("Để trống thì dùng cả đề"),
    ],
    "outputs.md_base64": [t("Xuất thêm file .md nhúng ảnh base64")],
    "outputs.testywhere": [t("Tạo thêm trang Testywhere")],
    numbering: [
      t("Đánh số câu"),
      ["platform", t("theo mặc định của nền tảng")],
      ["continuous", t("liên tục toàn đề")],
      ["per_part", t("đặt lại theo từng phần")],
    ],
    groups: [
      t("Câu chùm"),
      ["platform", t("theo mặc định của nền tảng")],
      ["on", t("giữ nhóm câu chùm")],
      ["off", t("tách thành câu độc lập")],
    ],
    solution_detail: [t("Lời giải"), ["full", t("đầy đủ")], ["brief", t("ngắn gọn")]],
    equivalent_question: [t("Thêm \"câu hỏi tương đương\" vào lời giải"), ["true", t("có")], ["false", t("không")]],
    azota_answer_style: [
      t("Cách đánh dấu đáp án của Azota"),
      ["1", t("dòng Đáp án: A")],
      ["2", t("dấu * ở phương án đúng")],
    ],
    translation: [t("Dòng **Dịch:** trong lời giải câu Tiếng Anh"), ["true", t("có")], ["false", t("không")]],
    essay_numeric: [
      t("Câu tự luận có đáp số"),
      ["short_answer", t("chuyển thành câu trả lời ngắn")],
      ["skip", t("bỏ khỏi đề, ghi vào report.md")],
    ],
    "figures.solution_figures": [t("Hình tĩnh cho lời giải"), ["auto", ""], ["off", ""]],
    "figures.animation": [t("Làm hình động (chỉ khi được yêu cầu)")],
    "figures.animation_format": [t("Định dạng hình động"), ["gif", ""], ["mp4", ""]],
    "figures.web_images": [t("Tìm ảnh minh họa trên web")],
    "figures.ai_images": [t("Dùng AI sinh ảnh khi không còn cách khác")],
    "metadata.author": [
      t("Tác giả ghi vào thuộc tính file Word của đề mới (tổ chức hoặc cá nhân)"),
      t("Để trống thì lấy tên trường in trên đề gốc, nếu có"),
    ],
    "metadata.status": [t("Trạng thái của đề mới"), ["draft", t("bản nháp")], ["approved", t("đã duyệt")]],
    reference_docx: [
      t("File Word mẫu định dạng cho đề mới"),
      ["default", t("file Word mẫu có sẵn trong plugin")],
      [t("tên file .docx"), t("file đã nạp trong template-to-test/word/")],
    ],
  };
}

function settingMeaningHtml(item) {
  const lines = settingHelp()[item.key] || String(item.meaning || "").split("; ");
  // The name above already says it: do not repeat a first line that is only the name
  const name = settingName(item.key);
  return lines
    .filter((line, index) => !(index === 0 && typeof line === "string" && line === name))
    .map((line) =>
      Array.isArray(line)
        ? `<div class="meaning-option"><code>${esc(line[0])}</code>${line[1] ? `<span>${esc(line[1])}</span>` : ""}</div>`
        : `<div class="meaning-line">${esc(line)}</div>`
    )
    .join("");
}

function renderSettingControl(item) {
  const val = item.key in state.pendingSettings ? state.pendingSettings[item.key] : item.value;
  let controlHtml = "";

  if (item.kind === "bool") {
    controlHtml = `<div class="switch-row">
      <button type="button" class="switch-btn" role="switch" aria-checked="${Boolean(val)}" aria-label="${esc(item.key)}" data-switch-key="${esc(item.key)}"></button>
      <span class="small muted switch-label">${val ? tHtml("Đang bật (true)") : tHtml("Đang tắt (false)")}</span>
    </div>`;
  } else if (item.kind === "choice" && item.choices.length <= 3) {
    controlHtml = `<div class="seg-control" role="group" aria-label="${esc(item.key)}">${item.choices
      .map(
        (c) =>
          `<button type="button" class="seg-btn" data-seg-key="${esc(item.key)}" data-seg-val="${esc(c)}" aria-pressed="${val === c}">${esc(c)}</button>`
      )
      .join("")}</div>`;
  } else if (item.kind === "azota_style") {
    controlHtml = `<div class="seg-control" role="group" aria-label="azota_answer_style">
      <button type="button" class="seg-btn" data-seg-key="azota_answer_style" data-seg-type="int" data-seg-val="1" aria-pressed="${Number(val) === 1}">${tHtml("1 — Dòng Đáp án")}</button>
      <button type="button" class="seg-btn" data-seg-key="azota_answer_style" data-seg-type="int" data-seg-val="2" aria-pressed="${Number(val) === 2}">${tHtml("2 — Dấu * đáp án đúng")}</button>
    </div>`;
  } else if (item.kind === "choice") {
    controlHtml = `<select class="select" data-setting-key="${esc(item.key)}">${item.choices
      .map((c) => `<option value="${esc(c)}" ${val === c ? "selected" : ""}>${esc(c)}</option>`)
      .join("")}</select>`;
  } else if (item.kind === "platform") {
    const opts = [
      { name: "", label: t("(Để trống — hỏi khi tạo đề)") },
      ...state.overview.templates.map((tpl) => ({ name: tpl.name, label: `${tpl.name} (${tpl.platform})` })),
    ];
    controlHtml = `<select class="select" data-setting-key="platform">${opts
      .map((o) => `<option value="${esc(o.name)}" ${val === o.name ? "selected" : ""}>${esc(o.label)}</option>`)
      .join("")}</select>`;
  } else if (item.kind === "reference_docx") {
    controlHtml = `<select class="select" data-setting-key="reference_docx">${state.overview.word_templates
      .map((w) => `<option value="${esc(w)}" ${val === w ? "selected" : ""}>${esc(w)}</option>`)
      .join("")}</select>`;
  } else if (item.kind === "theme") {
    // An unsaved choice wins: a redraw (language switch) must show what Save will write
    const activeChoice = state.pendingSettings?.["testywhere.theme"] ?? activeThemeChoice(state.overview.themes);
    controlHtml = `<select class="select" data-setting-key="testywhere.theme">${themeChoices(state.overview.themes)
      .map((c) => `<option value="${esc(c.value)}" ${c.value === activeChoice ? "selected" : ""}>${esc(c.label)} — ${esc(c.title)}</option>`)
      .join("")}</select>`;
  } else if (item.kind === "extra_platforms") {
    const list = Array.isArray(val) ? val : [];
    controlHtml = `<div class="inline-group">
      <label class="checkbox-inline"><input type="checkbox" data-extra-plat="olm" ${list.includes("olm") ? "checked" : ""}> OLM</label>
      <label class="checkbox-inline"><input type="checkbox" data-extra-plat="azota" ${list.includes("azota") ? "checked" : ""}> Azota</label>
      <label class="checkbox-inline"><input type="checkbox" data-extra-plat="testywhere" ${list.includes("testywhere") ? "checked" : ""}> Testywhere</label>
    </div>`;
  } else if (item.kind === "subexam") {
    const obj = val && typeof val === "object" ? val : {};
    const rows = Object.entries(obj)
      .map(
        ([part, count]) => `<div class="subexam-row">
          <span class="label-sm">${tHtml("Phần")}</span>
          <input type="number" min="1" class="input input-sm subexam-part" value="${esc(part)}">
          <span class="label-sm">${tHtml("Số câu")}</span>
          <input type="number" min="1" class="input input-sm subexam-count" value="${esc(count)}">
          <button type="button" class="btn btn-danger-ghost btn-icon subexam-del" aria-label="${tHtml("Xóa phần")}">${window.tmIcon("x", 14)}</button>
        </div>`
      )
      .join("");
    controlHtml = `<div class="subexam-rows" id="subexam-rows">${rows}</div>
      <button type="button" class="btn btn-ghost btn-sm" id="btn-add-subexam-row" style="align-self:flex-start;margin-top:4px">${window.tmIcon("plus", 14)}<span>${tHtml("Thêm phần")}</span></button>`;
  } else {
    controlHtml = `<input type="text" class="input" data-setting-key="${esc(item.key)}" value="${esc(val)}">`;
  }

  const invalidHtml = !item.valid
    ? `<div class="setting-invalid">${window.tmIcon("alertTriangle", 13)} ${tHtml("Giá trị không hợp lệ. Chấp nhận: {accepted}", { accepted: esc(item.accepted) })}</div>`
    : "";

  return `<div class="setting-item">
    <div class="setting-head">
      <span class="setting-title">
        ${settingName(item.key) ? `<span class="setting-name">${esc(settingName(item.key))}</span>` : ""}
        <code class="setting-key">${esc(item.key)}</code>
      </span>${templateScopePill(item)}
    </div>
    <div class="setting-meaning">${settingMeaningHtml(item)}</div>
    ${controlHtml}
    ${settingPreviewHtml(item.key, val)}
    ${invalidHtml}
  </div>`;
}

function bindSubexamEditor(container) {
  const collect = () => {
    const map = {};
    container.querySelectorAll(".subexam-row").forEach((row) => {
      const part = String(row.querySelector(".subexam-part").value || "").trim();
      const count = Number(row.querySelector(".subexam-count").value || 0);
      if (part && count > 0) map[part] = count;
    });
    markSettingChange("testywhere.subexam", map);
  };
  container.querySelectorAll(".subexam-row input").forEach((inp) => inp.addEventListener("input", collect));
  container.querySelectorAll(".subexam-del").forEach((btn) => {
    btn.addEventListener("click", () => {
      btn.closest(".subexam-row").remove();
      collect();
    });
  });
  const addBtn = container.querySelector("#btn-add-subexam-row");
  if (addBtn) {
    addBtn.addEventListener("click", () => {
      const rows = container.querySelector("#subexam-rows");
      const nextPart = rows.querySelectorAll(".subexam-row").length + 1;
      const row = document.createElement("div");
      row.className = "subexam-row";
      row.innerHTML = `<span class="label-sm">${tHtml("Phần")}</span>
        <input type="number" min="1" class="input input-sm subexam-part" value="${nextPart}">
        <span class="label-sm">${tHtml("Số câu")}</span>
        <input type="number" min="1" class="input input-sm subexam-count" value="10">
        <button type="button" class="btn btn-danger-ghost btn-icon subexam-del" aria-label="${tHtml("Xóa phần")}">${window.tmIcon("x", 14)}</button>`;
      rows.appendChild(row);
      row.querySelectorAll("input").forEach((inp) => inp.addEventListener("input", collect));
      row.querySelector(".subexam-del").addEventListener("click", () => {
        row.remove();
        collect();
      });
      collect();
    });
  }
}

function markSettingChange(key, value) {
  const orig = state.overview.settings.find((s) => s.key === key)?.value;
  if (JSON.stringify(orig) === JSON.stringify(value)) {
    delete state.pendingSettings[key];
  } else {
    state.pendingSettings[key] = value;
  }
  refreshSettingPreview(key, value);
  updateSettingsButtons();
}

function updateSettingsButtons() {
  const count = Object.keys(state.pendingSettings).length;
  ["", "tw-"].forEach((prefix) => {
    $(`#${prefix}settings-dirty-bar`).classList.toggle("hidden", count === 0);
    $(`#${prefix}settings-dirty-label`).textContent = t("{count} mục thay đổi chưa lưu", { count });
  });
}

async function savePendingSettings() {
  if (!Object.keys(state.pendingSettings).length) return;
  await updateSettingsImmediate(state.pendingSettings);
  state.pendingSettings = {};
  renderAllViews();
}

// The sidebar's template pill is a picker: the loaded templates, the active one selected.
function renderPlatformPicker(active) {
  const picker = $("#pill-platform");
  const templates = state.overview.templates || [];
  const options = templates.map((tpl) => {
    const label = tpl.name === tpl.platform ? tpl.name.toUpperCase() : `${tpl.name.toUpperCase()} (${tpl.platform})`;
    return `<option value="${esc(tpl.name)}">${esc(label)}</option>`;
  });
  if (!active || !templates.some((tpl) => tpl.name === active)) {
    options.unshift(`<option value="${esc(active)}" disabled>${active ? esc(active.toUpperCase()) : tHtml("Chưa chọn")}</option>`);
  }
  picker.innerHTML = options.join("");
  picker.value = active;
  picker.disabled = templates.length === 0;
}

async function switchActiveTemplate(name) {
  const current = state.overview.settings.find((s) => s.key === "platform")?.value || "";
  if (!name || name === current) return;
  const pending = Object.keys(state.pendingSettings).length;
  // Unsaved changes on the settings page belong to the template shown there; switching would
  // save them into the other template, so they are dropped, with the user's agreement.
  if (pending && !confirm(t("Có {count} thay đổi thiết lập chưa lưu. Đổi mẫu sẽ bỏ các thay đổi này. Tiếp tục?", { count: pending }))) {
    renderPlatformPicker(current);
    return;
  }
  state.pendingSettings = {};
  updateSettingsButtons();
  try {
    const res = await api("/api/settings", { method: "PATCH", json: { updates: { platform: name } } });
    state.overview = res.overview;
    renderAllViews();
    toast(t("Đang dùng mẫu {name}.", { name: name.toUpperCase() }), "ok");
  } catch (err) {
    renderPlatformPicker(current);
    toast(err.message, "bad");
  }
}
document.addEventListener("DOMContentLoaded", () =>
  $("#pill-platform").addEventListener("change", (e) => switchActiveTemplate(e.target.value))
);

async function updateSettingsImmediate(updates) {
  try {
    const res = await api("/api/settings", { method: "PATCH", json: { updates } });
    state.overview = res.overview;
    renderOverviewChrome();
    renderKpis();
    toast(t("Đã lưu thiết lập."), "ok");
  } catch (err) {
    toast(err.message, "bad");
  }
}

// --- Templates & Word ---

function renderTemplates() {
  const ov = state.overview;
  if (!ov) return;

  const list = $("#templates-list");
  list.innerHTML = ov.templates.length
    ? ov.templates
        .map((tpl) => {
          const examTags = (tpl.exams || []).map((e) => `<span class="pill">${esc(e.id)}</span>`).join(" ");
          return `<div class="list-card">
            <div>
              <div class="inline-group">
                <strong>${esc(tpl.name)}</strong>
                <span class="pill pill-primary">${esc(tpl.platform.toUpperCase())}</span>
                <span class="muted small tabular">v${esc(tpl.version)}</span>
                ${tpl.active ? `<span class="pill pill-ok">${window.tmIcon("checkCircle", 12)}<span>${tHtml("Đang dùng")}</span></span>` : ""}
              </div>
              <div style="margin-top:6px">${examTags}</div>
            </div>
            <div class="inline-group">
              ${!tpl.active ? `<button type="button" class="btn btn-primary btn-sm" data-use-tpl="${esc(tpl.name)}">${tHtml("Chọn dùng")}</button>` : ""}
              <button type="button" class="btn btn-secondary btn-sm" data-check-tpl="${esc(tpl.name)}">${tHtml("Kiểm tra")}</button>
              <button type="button" class="btn btn-danger-ghost btn-sm" data-rm-tpl="${esc(tpl.name)}">${tHtml("Gỡ")}</button>
            </div>
          </div>`;
        })
        .join("")
    : `<div class="muted small">${tHtml("Chưa có mẫu nào được nạp. Hãy tải OLM hoặc Azota chính thức.")}</div>`;

  list.querySelectorAll("[data-use-tpl]").forEach((btn) =>
    btn.addEventListener("click", async () => {
      await updateSettingsImmediate({ platform: btn.dataset.useTpl });
      renderTemplates();
    })
  );
  list.querySelectorAll("[data-check-tpl]").forEach((btn) =>
    btn.addEventListener("click", () => runJob({ action: "template_check", name: btn.dataset.checkTpl }))
  );
  list.querySelectorAll("[data-rm-tpl]").forEach((btn) =>
    btn.addEventListener("click", () => {
      if (confirm(t("Gỡ mẫu \"{name}\"?", { name: btn.dataset.rmTpl }))) {
        runJob({ action: "template_remove", name: btn.dataset.rmTpl });
      }
    })
  );

  const wordList = $("#word-templates-list");
  wordList.innerHTML = ov.word_templates
    .map((w) => {
      const active = w === ov.active_word;
      return `<div class="list-card">
        <div class="inline-group">
          ${window.tmIcon("fileText", 15)}
          <strong>${esc(w)}</strong>
          ${active ? `<span class="pill pill-ok">${window.tmIcon("checkCircle", 12)}<span>${tHtml("Đang dùng")}</span></span>` : ""}
        </div>
        <div class="inline-group">
          ${!active ? `<button type="button" class="btn btn-primary btn-sm" data-use-word="${esc(w)}">${tHtml("Chọn dùng")}</button>` : ""}
          ${w !== "default" ? `<button type="button" class="btn btn-danger-ghost btn-sm" data-rm-word="${esc(w)}">${tHtml("Gỡ")}</button>` : ""}
        </div>
      </div>`;
    })
    .join("");

  wordList.querySelectorAll("[data-use-word]").forEach((btn) =>
    btn.addEventListener("click", async () => {
      await updateSettingsImmediate({ reference_docx: btn.dataset.useWord });
      renderTemplates();
    })
  );
  wordList.querySelectorAll("[data-rm-word]").forEach((btn) =>
    btn.addEventListener("click", () => {
      if (confirm(t("Gỡ file Word mẫu \"{name}\"?", { name: btn.dataset.rmWord }))) {
        runJob({ action: "template_remove", name: btn.dataset.rmWord, word: true });
      }
    })
  );
}

// --- Themes & Theme Studio (with live WCAG 2.1 contrast ratio) ---

function hexToRgb(hex) {
  const m = String(hex || "").trim().match(/^#([0-9a-fA-F]{6})$/);
  if (!m) return null;
  const n = parseInt(m[1], 16);
  return [(n >> 16) & 255, (n >> 8) & 255, n & 255];
}

function relLuminance([r, g, b]) {
  const f = (c) => {
    const s = c / 255;
    return s <= 0.03928 ? s / 12.92 : Math.pow((s + 0.055) / 1.055, 2.4);
  };
  return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b);
}

function contrastRatio(hexA, hexB) {
  const a = hexToRgb(hexA);
  const b = hexToRgb(hexB);
  if (!a || !b) return null;
  const la = relLuminance(a);
  const lb = relLuminance(b);
  return (Math.max(la, lb) + 0.05) / (Math.min(la, lb) + 0.05);
}

// --- Theme .zip upload ----------------------------------------------------------------------

async function uploadThemeZip(file, replace = false) {
  if (!file) return;
  if (!file.name.toLowerCase().endsWith(".zip")) return toast(t("Chỉ nhận file .zip của giao diện."), "bad");
  const url = `/api/themes/upload?filename=${encodeURIComponent(file.name)}${replace ? "&replace=1" : ""}`;
  let resp;
  try {
    resp = await fetch(url, {
      method: "POST",
      headers: { "X-TM-Request": "1", "Content-Type": "application/zip" },
      credentials: "same-origin",
      body: file,
    });
  } catch (err) {
    return toast(err.message, "bad");
  }
  const data = await resp.json().catch(() => ({}));
  if (resp.status === 409 && data.exists) {
    if (confirm(t("Đã có giao diện \"{name}\". Thay bằng bản trong file {file}?", { name: data.name, file: file.name }))) {
      return uploadThemeZip(file, true);
    }
    return;
  }
  if (!resp.ok) return toast(data.error || `HTTP ${resp.status}`, "bad");
  const note = data.warnings && data.warnings.length ? ` ${t("({count} cảnh báo)", { count: data.warnings.length })}` : "";
  const done = { name: data.name, note };
  toast(data.replaced ? t("Đã thay giao diện \"{name}\"{note}.", done) : t("Đã cài giao diện \"{name}\"{note}.", done), "ok");
  refreshAll();
}

function initThemeUpload() {
  const input = $("#input-upload-theme");
  const card = $("#themes-card");
  if (!input || !card) return;
  $("#btn-upload-theme").addEventListener("click", () => input.click());
  input.addEventListener("change", () => {
    const file = input.files[0];
    input.value = "";
    uploadThemeZip(file);
  });
  const hasFiles = (e) => [...(e.dataTransfer?.types || [])].includes("Files");
  card.addEventListener("dragover", (e) => {
    if (!hasFiles(e)) return;
    e.preventDefault();
    card.classList.add("drop-target");
  });
  card.addEventListener("dragleave", (e) => {
    if (!card.contains(e.relatedTarget)) card.classList.remove("drop-target");
  });
  card.addEventListener("drop", (e) => {
    if (!hasFiles(e)) return;
    e.preventDefault();
    card.classList.remove("drop-target");
    uploadThemeZip(e.dataTransfer.files[0]);
  });
}
document.addEventListener("DOMContentLoaded", initThemeUpload);

function renderThemes() {
  const ov = state.overview;
  if (!ov) return;

  const grid = $("#themes-grid");
  // Each card is illustrated by the theme's own page background, in the dashboard's scheme
  // when the theme has one for it.
  const darkUi = document.documentElement.dataset.theme === "dark";
  const coverUrl = (p, sub) =>
    `/api/themes/${encodeURIComponent(p.name)}/background?scheme=${darkUi && p.dark ? "dark" : "light"}${sub ? `&sub=${encodeURIComponent(sub)}` : ""}`;
  // The card's spec: the theme, with the sub-theme its round previews show
  const cardSpec = (name) => {
    const picked = grid.querySelector(`[data-theme-sub="${CSS.escape(name)}"] [aria-checked="true"]`);
    return picked ? `${name}/${picked.value}` : name;
  };
  grid.innerHTML = ov.themes
    .map(
      (p) => `<div class="list-card theme-card" data-theme-card="${esc(p.name)}">
        <div class="theme-cover" aria-hidden="true">
          <img src="${coverUrl(p, p.active_sub)}" alt="" loading="lazy" decoding="async">
        </div>
        <div class="theme-card-body">
          <div class="inline-group">
            <strong>${esc(p.title)}</strong>
            <code>${esc(p.name)}</code>
            ${p.active ? `<span class="pill pill-ok">${window.tmIcon("checkCircle", 12)}<span>${tHtml("Đang dùng")}</span></span>` : ""}
          </div>
          <div class="muted small" style="margin-top:4px">
            ${p.builtin ? tHtml("Có sẵn") : tHtml("Giao diện tự tạo")} · ${tHtml("Nền tối: {answer}", { answer: p.dark ? tHtml("Có") : tHtml("Không") })}${p.subthemes?.length ? ` · ${tHtml("{count} giao diện con", { count: p.subthemes.length })}` : ""}
          </div>
          ${
            p.subthemes?.length
              ? `<div class="theme-sub">
                  <span>${tHtml("Giao diện con:")} <b data-theme-sub-name>${esc(p.subthemes.find((s) => s.id === p.active_sub)?.title || p.subthemes[0].title)}</b></span>
                  <div class="theme-dots" role="radiogroup" data-theme-sub="${esc(p.name)}" aria-label="${tHtml("Giao diện con của {title}", { title: esc(p.title) })}">
                    ${p.subthemes
                      .map(
                        (s) => `<button type="button" class="theme-dot" role="radio" value="${esc(s.id)}" data-sub-title="${esc(s.title)}"
                          aria-checked="${s.id === p.active_sub}" tabindex="${s.id === p.active_sub ? 0 : -1}" title="${esc(s.title)}" aria-label="${esc(s.title)}">
                          <img src="${coverUrl(p, s.id)}&picture=icon" alt="" loading="lazy" decoding="async"></button>`
                      )
                      .join("")}
                  </div></div>`
              : ""
          }
        </div>
        <div class="inline-group">
          ${!p.active ? `<button type="button" class="btn btn-primary btn-sm" data-use-theme="${esc(p.name)}">${tHtml("Chọn")}</button>` : ""}
          <button type="button" class="btn btn-secondary btn-sm" data-edit-theme="${esc(p.name)}">${tHtml("Tùy chỉnh")}</button>
          <button type="button" class="btn btn-ghost btn-sm" data-check-theme="${esc(p.name)}">${tHtml("Kiểm")}</button>
          ${!p.builtin ? `<button type="button" class="btn btn-danger-ghost btn-sm" data-rm-theme="${esc(p.name)}">${tHtml("Gỡ")}</button>` : ""}
        </div>
      </div>`
    )
    .join("");
  // A theme with no background and no picture keeps a plain band instead of a broken image.
  grid.querySelectorAll(".theme-cover img").forEach((img) =>
    img.addEventListener("error", () => img.remove(), { once: true })
  );

  // Another sub-theme: the card shows its background; on the theme in use, the setting follows
  const pickSub = async (dot) => {
    const group = dot.closest("[data-theme-sub]");
    const p = ov.themes.find((x) => x.name === group.dataset.themeSub);
    group.querySelectorAll(".theme-dot").forEach((d) => {
      d.setAttribute("aria-checked", String(d === dot));
      d.tabIndex = d === dot ? 0 : -1;
    });
    dot.focus();
    const card = group.closest(".theme-card");
    card.querySelector("[data-theme-sub-name]").textContent = dot.dataset.subTitle;
    const img = card.querySelector(".theme-cover img");
    if (img) img.src = coverUrl(p, dot.value);
    if (p.active) {
      await updateSettingsImmediate({ "testywhere.theme": `${p.name}/${dot.value}` });
      renderThemes();
      grid.querySelector(`[data-theme-sub="${CSS.escape(p.name)}"] [aria-checked="true"]`)?.focus();
    }
  };
  grid.querySelectorAll(".theme-dot").forEach((dot) => dot.addEventListener("click", () => pickSub(dot)));
  grid.querySelectorAll("[data-theme-sub]").forEach((group) =>
    group.addEventListener("keydown", (e) => {
      const step = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[e.key];
      if (!step) return;
      const dots = [...group.querySelectorAll(".theme-dot")];
      const at = dots.indexOf(document.activeElement);
      e.preventDefault();
      pickSub(dots[(at + step + dots.length) % dots.length]);
    })
  );
  grid.querySelectorAll("[data-use-theme]").forEach((btn) =>
    btn.addEventListener("click", async () => {
      await updateSettingsImmediate({ "testywhere.theme": cardSpec(btn.dataset.useTheme) });
      renderThemes();
    })
  );
  grid.querySelectorAll("[data-edit-theme]").forEach((btn) =>
    btn.addEventListener("click", () => loadThemeIntoStudio(cardSpec(btn.dataset.editTheme)))
  );
  grid.querySelectorAll("[data-check-theme]").forEach((btn) =>
    btn.addEventListener("click", () => runJob({ action: "theme_check", target: btn.dataset.checkTheme }))
  );
  grid.querySelectorAll("[data-rm-theme]").forEach((btn) =>
    btn.addEventListener("click", () => {
      if (confirm(t("Gỡ giao diện \"{name}\"?", { name: btn.dataset.rmTheme }))) {
        runJob({ action: "theme_remove", name: btn.dataset.rmTheme });
      }
    })
  );

  // Redrawn on every language or light/dark switch: keep the base the user loaded, or Install would
  // quietly use the first theme instead.
  const studioBase = $("#studio-base");
  const keptBase = studioBase.value;
  studioBase.innerHTML = themeChoices(ov.themes)
    .map((c) => `<option value="${esc(c.value)}">${esc(c.label)} (${esc(c.title)})</option>`)
    .join("");
  if (keptBase && [...studioBase.options].some((o) => o.value === keptBase)) studioBase.value = keptBase;
}

async function loadThemeIntoStudio(themeSpec) {
  try {
    // "the_world/the_end": the options of that sub-theme; a theme with sub-themes alone gives its first
    let [themeName, subId] = String(themeSpec).split("/");
    const data = await api(`/api/themes/${encodeURIComponent(themeName)}${subId ? `?sub=${encodeURIComponent(subId)}` : ""}`);
    if (data.subtheme) subId = data.subtheme;
    const baseValue = subId ? `${themeName}/${subId}` : themeName;
    const draftName = subId ? `${themeName}_${subId}` : themeName;
    state.studioColorKeys = data.color_keys || [];
    const colors = data.manifest?.colors || {};
    state.studioColors = {
      light: { ...(colors.light || {}) },
      dark: { ...(colors.dark || colors.light || {}) },
    };
    state.studioStrings = { ...(data.strings || {}) };

    $("#studio-base").value = baseValue;
    $("#studio-name").value = data.builtin || subId ? `${draftName}_custom`.slice(0, 32) : themeName;
    $("#studio-title").value = `${data.manifest?.name || themeName}${data.builtin ? ` ${t("(Tùy chỉnh)")}` : ""}`;
    $("#studio-author").value = data.manifest?.author || "";
    $("#studio-desc").value = data.manifest?.description || "";
    $("#studio-enable-dark").checked = Boolean(colors.dark && Object.keys(colors.dark).length);
    $("#mock-title").textContent = $("#studio-title").value;

    renderStudioColors();
    applyStudioMockColors();
  } catch (err) {
    toast(err.message, "bad");
  }
}

function renderStudioColors() {
  const palette = state.studioColors[state.studioScheme] || {};
  const container = $("#studio-color-groups");
  container.innerHTML = colorGroups().map((grp) => {
    const cells = grp.keys
      .filter((k) => state.studioColorKeys.includes(k))
      .map((key) => {
        const val = palette[key] || "#ffffff";
        const hexSafe = /^#[0-9a-fA-F]{6}$/.test(val) ? val : "#0f766e";
        return `<div class="color-cell">
          <input type="color" data-ckey="${esc(key)}" value="${hexSafe}" aria-label="${tHtml("Màu {key}", { key: esc(key) })}">
          <div class="color-cell-meta">
            <span>${esc(key)}</span>
            <input type="text" data-ctext="${esc(key)}" value="${esc(val)}" aria-label="${tHtml("Mã hex {key}", { key: esc(key) })}">
          </div>
        </div>`;
      })
      .join("");
    return `<div class="color-group-title">${esc(grp.title)}</div><div class="color-grid">${cells}</div>`;
  }).join("");

  container.querySelectorAll("input[type='color']").forEach((inp) => {
    inp.addEventListener("input", () => {
      const k = inp.dataset.ckey;
      state.studioColors[state.studioScheme][k] = inp.value;
      const txt = container.querySelector(`[data-ctext="${k}"]`);
      if (txt) txt.value = inp.value;
      applyStudioMockColors();
    });
  });

  container.querySelectorAll("input[type='text']").forEach((inp) => {
    inp.addEventListener("input", () => {
      const k = inp.dataset.ctext;
      state.studioColors[state.studioScheme][k] = inp.value.trim();
      applyStudioMockColors();
    });
  });
}

function applyStudioMockColors() {
  const mock = $("#studio-mock");
  const palette = state.studioColors[state.studioScheme] || {};
  for (const [k, v] of Object.entries(palette)) {
    mock.style.setProperty(`--lt-${k}`, v);
  }
  const bodyRatio = contrastRatio(palette.surface, palette.text);
  const btnRatio = contrastRatio(palette.primary, palette["on-primary"]);
  const pillFor = (label, ratio) => {
    if (ratio == null) return "";
    // 4.5:1 is the WCAG AA bar for normal text; the badge says it in plain words, the tooltip names it.
    const ok = ratio >= 4.5;
    const tip = t("Độ tương phản {ratio}:1. Từ 4.5:1 trở lên là chữ đủ rõ trên nền (chuẩn WCAG AA).", { ratio: ratio.toFixed(1) });
    return `<span class="pill ${ok ? "pill-ok" : "pill-warn"} tabular" title="${esc(tip)}">${window.tmIcon(ok ? "checkCircle" : "alertTriangle", 12)}<span>${esc(label)}: ${ratio.toFixed(1)}:1 · ${ok ? tHtml("Dễ đọc") : tHtml("Khó đọc")}</span></span>`;
  };
  $("#studio-contrast-bar").innerHTML =
    pillFor(t("Chữ / Nền"), bodyRatio) + pillFor(t("Nút chính"), btnRatio);
}

async function installStudioTheme() {
  const payload = {
    name: $("#studio-name").value.trim(),
    base_theme: $("#studio-base").value || "default",
    title: $("#studio-title").value.trim(),
    author: $("#studio-author").value.trim(),
    description: $("#studio-desc").value.trim(),
    enable_dark: $("#studio-enable-dark").checked,
    colors_light: state.studioColors.light,
    colors_dark: state.studioColors.dark,
    strings: state.studioStrings,
    set_active: $("#studio-set-active").checked,
  };
  if (!payload.name) return toast(t("Hãy nhập mã giao diện (chữ thường, số, _, -)."), "bad");
  try {
    const res = await api("/api/themes/studio-install", { method: "POST", json: payload });
    toast(t("Đã đóng gói và cài đặt \"{name}\" thành công.", { name: res.name }), "ok");
    await refreshAll();
  } catch (err) {
    toast(err.message, "bad");
  }
}

// --- System Health ---

async function refreshSystem() {
  $("#system-summary").innerHTML = `<p class="loading-line"><span class="job-spinner" aria-hidden="true"></span>${tHtml("Đang kiểm tra các công cụ trên máy…")}</p>`;
  try {
    state.systemData = await api("/api/system");
    renderSystem(state.systemData);
  } catch (err) {
    toast(err.message, "bad");
  }
}

function renderSystem(data) {
  $("#system-summary").innerHTML = `
    <div class="inline-group" style="justify-content:space-between;width:100%">
      <div class="inline-group">
        <strong>${tHtml("Trạng thái cài đặt:")}</strong>
        <span class="pill ${data.mode === "ready" ? "pill-ok" : "pill-warn"}">${window.tmIcon(data.mode === "ready" ? "checkCircle" : "alertTriangle", 12)}<span>${esc(data.mode)}</span></span>
        <span class="muted small">${tHtml("Môi trường:")} <code>${esc(data.environment || "—")}</code></span>
      </div>
      <div class="muted small">Plugin: <code>${esc(data.plugin_dir)}</code></div>
    </div>
  `;
  const tools = Object.values(data.tools || {});
  $("#system-tools-grid").innerHTML = tools
    .map(
      (tool) => `<div class="tool-card">
        <div class="tool-card-head">
          <strong>${esc(tool.key)}</strong>
          <span class="pill ${tool.found ? "pill-ok" : "pill-warn"}">${window.tmIcon(tool.found ? "checkCircle" : "alertTriangle", 12)}<span>${tool.found ? tHtml("Sẵn sàng") : tHtml("Chưa có")}</span></span>
        </div>
        <div class="muted small tabular">${tHtml("Phiên bản: {version}", { version: esc(tool.version || "—") })}</div>
        <code style="font-size:11.5px">${esc(tool.path || "—")}</code>
      </div>`
    )
    .join("");
}

// --- Jobs & SSE ---

function toggleJobDrawer(forceOpen = null) {
  const drawer = $("#job-drawer");
  const shouldCollapse = forceOpen === null ? !drawer.classList.contains("collapsed") : !forceOpen;
  drawer.classList.toggle("collapsed", shouldCollapse);
  $("#job-drawer-toggle").setAttribute("aria-expanded", String(!shouldCollapse));
  $("#drawer-chevron").innerHTML = window.tmIcon(shouldCollapse ? "chevronUp" : "chevronDown", 16);
}

// --- Job finished: Windows notification and tab title ---------------------------------------------

const BASE_TITLE = document.title;

// Plain names of the jobs the dashboard runs, for the notification and the tab title
function jobLabel(payload) {
  const names = {
    sync: "Sync",
    build: "Build .docx",
    check: "Check",
    convert: "Convert",
    export_md: t("Markdown Nhúng"),
    preview: t("Dựng bản xem trước"),
    testywhere_build: t("Tạo Testywhere"),
    testywhere_export: t("Xuất Testywhere"),
    project_delete: t("Xoá dự án"),
    template_check: t("Kiểm tra mẫu"),
    template_add_official: t("Nạp mẫu chính thức"),
    template_add_source: t("Nạp mẫu"),
    template_copy_word: t("Sao chép mẫu Word"),
    template_remove: t("Gỡ mẫu"),
    theme_check: t("Kiểm tra giao diện"),
    theme_remove: t("Gỡ giao diện"),
  };
  const name = names[payload.action] || payload.action;
  return payload.project ? `${name} · ${payload.project}` : name;
}

// Asked on the click that starts a job (browsers allow the question only after a click), once.
function askNotificationPermission() {
  if ("Notification" in window && Notification.permission === "default") {
    Notification.requestPermission().catch(() => {});
  }
}

// The user is looking at the dashboard: the toast is enough, nothing to call them back for
function dashboardInView() {
  return document.visibilityState === "visible" && document.hasFocus();
}

function setJobTitle(text) {
  document.title = text ? `${text} – ${BASE_TITLE}` : BASE_TITLE;
}

// The title keeps "✓ Xong …" until the user comes back to the tab
function restoreTitleWhenSeen() {
  const restore = () => {
    if (!dashboardInView() || state.activeJobSource) return;
    setJobTitle("");
    document.removeEventListener("visibilitychange", restore);
    window.removeEventListener("focus", restore);
  };
  document.addEventListener("visibilitychange", restore);
  window.addEventListener("focus", restore);
  restore();
}

function notifyJobDone(payload, ok, code, seconds, lastLines, hint) {
  const label = jobLabel(payload);
  setJobTitle(ok ? t("✓ Xong {job}", { job: label }) : t("✗ Lỗi {job}", { job: label }));
  restoreTitleWhenSeen();
  if (dashboardInView() || !("Notification" in window) || Notification.permission !== "granted") return;
  const head = ok
    ? t("Xong sau {seconds}s.", { seconds: seconds.toFixed(1) })
    : t("Lỗi (mã {code}) sau {seconds}s.", { code, seconds: seconds.toFixed(1) });
  const body = [head, hint || "", ...lastLines].filter(Boolean).join("\n").slice(0, 300);
  try {
    const note = new Notification(ok ? `✓ ${label}` : `✗ ${label}`, {
      body,
      icon: "/favicon.svg",
      tag: "tm-job", // a newer job replaces the older notification
    });
    note.onclick = () => {
      window.focus();
      toggleJobDrawer(true);
      note.close();
    };
  } catch {
    // Some browsers allow notifications only from a service worker: the tab title still says it
  }
}

// The last lines of the job log that say something (not the command line itself)
function lastLogLines(count) {
  return $("#job-log").textContent.split("\n").map((line) => line.trim())
    .filter((line) => line && !line.startsWith("$ ")).slice(-count);
}

async function runJob(payload) {
  askNotificationPermission();
  try {
    const res = await api("/api/jobs", { method: "POST", json: payload });
    const startedAt = performance.now();
    setJobTitle(t("⟳ Đang chạy {job}", { job: jobLabel(payload) }));
    toggleJobDrawer(true);
    $("#job-title").textContent = `tm.py ${res.cmd.join(" ")}`;
    $("#job-status-pill").className = "pill pill-accent";
    tText($("#job-status-pill"), "Đang chạy...");
    $("#job-hint").textContent = "";
    $("#job-spinner").classList.remove("hidden");
    $("#job-log").textContent = `$ testmation ${res.cmd.join(" ")}\n`;

    if (state.activeJobSource) state.activeJobSource.close();
    const es = new EventSource(`/api/jobs/${encodeURIComponent(res.job_id)}/events`);
    state.activeJobSource = es;

    es.addEventListener("log", (ev) => {
      const d = JSON.parse(ev.data);
      const logEl = $("#job-log");
      logEl.textContent += `${d.line}\n`;
      logEl.scrollTop = logEl.scrollHeight;
    });

    es.addEventListener("done", async (ev) => {
      es.close();
      state.activeJobSource = null;
      const d = JSON.parse(ev.data);
      $("#job-spinner").classList.add("hidden");
      $("#job-status-pill").className = d.exit_code === 0 ? "pill pill-ok" : "pill pill-bad";
      if (d.exit_code === 0) tText($("#job-status-pill"), "Hoàn tất (0)");
      else tText($("#job-status-pill"), "Mã thoát {code}", { code: d.exit_code });
      $("#job-hint").textContent = d.hint || "";
      notifyJobDone(payload, d.exit_code === 0, d.exit_code, (performance.now() - startedAt) / 1000, lastLogLines(2), d.hint);
      toast(
        d.exit_code === 0 ? t("Lệnh hoàn tất thành công.") : d.hint || t("Lỗi mã {code}", { code: d.exit_code }),
        d.exit_code === 0 ? "ok" : "bad"
      );
      // A deleted project is gone: back to the list instead of reopening it.
      if (payload.action === "project_delete" && d.exit_code === 0) $("#btn-back-projects").click();
      await refreshAll();
    });

    es.onerror = () => {
      es.close();
      state.activeJobSource = null;
      $("#job-spinner").classList.add("hidden");
      setJobTitle("");
    };
  } catch (err) {
    setJobTitle("");
    toast(err.message, "bad");
  }
}

function setSseConnected(connected) {
  const el = $("#sse-status");
  if (!el) return;
  el.classList.toggle("connected", connected);
  if (connected) tText($("#sse-label"), "Trực tuyến");
  else tText($("#sse-label"), "Mất kết nối");
}

function connectGlobalSSE() {
  if (state.eventSource) state.eventSource.close();
  const es = new EventSource("/api/events");
  state.eventSource = es;
  es.addEventListener("ready", () => setSseConnected(true));
  es.addEventListener("change", () => {
    if (!Object.keys(state.pendingSettings).length) {
      refreshAll();
    } else {
      refreshProjects();
    }
  });
  es.onerror = () => setSseConnected(false);
}

async function copyText(text) {
  try {
    await navigator.clipboard.writeText(text);
    toast(t("Đã sao chép vào clipboard."), "ok");
  } catch {
    toast(t("Không thể sao chép tự động; hãy chọn và nhấn Ctrl+C."), "bad");
  }
}

// --- AI Prompt Execution Workbench ---

// Starters are written in the dashboard language: the agent answers in the language it is asked in.
// /tm-create, /tm-tex-img, /tm-plot and /tm-animate are toggles: any of them can be picked
// together and the prompt says how they work as one job. tm-create calls the three figure skills
// itself, so with it they become what the exam's figures are made with; without it, each one is a
// figure task of its own, done in order.
const FIGURE_SKILLS = ["tm-create", "tm-tex-img", "tm-plot", "tm-animate"];

function composeFigurePrompt(picked, proj) {
  const has = (skill) => picked.includes(skill);
  if (has("tm-create")) {
    const base = proj
      ? t("/tm-create chuyển các file nguồn trong raw/ của dự án \"{project}\" thành đề hoàn chỉnh", { project: proj })
      : t("/tm-create chuyển các file nguồn trong raw/ thành đề hoàn chỉnh");
    const extras = [
      has("tm-tex-img") && t("vẽ lại hình hình học, sơ đồ và đồ thị hàm số bằng TikZ/PGFPlots (/tm-tex-img)"),
      has("tm-plot") && t("vẽ biểu đồ từ bảng số liệu bằng Matplotlib (/tm-plot)"),
      has("tm-animate") && t("làm ảnh động GIF minh hoạ lời giải ở những câu cần thấy chuyển động (/tm-animate)"),
    ].filter(Boolean);
    return extras.length ? `${base}; ${extras.join("; ")}.` : `${base}.`;
  }
  // The first command opens the prompt; the user writes what to draw after the colon
  const tasks = [
    has("tm-tex-img") && t("/tm-tex-img vẽ hình bằng TikZ/PGFPlots"),
    has("tm-plot") && t("/tm-plot vẽ biểu đồ Matplotlib từ số liệu"),
    has("tm-animate") && t("/tm-animate làm ảnh động GIF minh hoạ"),
  ].filter(Boolean);
  const where = proj ? t(" (lưu vào thư mục dự án \"{project}\")", { project: proj }) : "";
  return `${tasks.join(t(", sau đó "))}${where}: `;
}

function pickedFigureSkills() {
  return $$("#prompt-skill-chips .chip")
    .filter((chip) => FIGURE_SKILLS.includes(chip.dataset.skill) && chip.getAttribute("aria-pressed") === "true")
    .map((chip) => chip.dataset.skill);
}

const SKILL_TEMPLATES = {
  "tm-doc-scan": (proj) =>
    proj
      ? t("/tm-doc-scan quét file nguồn trong raw/ của dự án \"{project}\", trích xuất chữ và cắt hình.", { project: proj })
      : t("/tm-doc-scan quét file PDF/ảnh nguồn, trích xuất văn bản và cắt hình."),
  "tm-testywhere": (proj) =>
    proj
      ? t("/tm-testywhere tạo trang thi offline Testywhere cho dự án \"{project}\".", { project: proj })
      : t("/tm-testywhere tạo trang thi offline Testywhere cho đề hiện tại."),
  "tm-setting": () => t("/tm-setting cho tôi xem các thiết lập hiện tại của TestMation."),
};

function renderPromptProjectOptions() {
  const sel = $("#prompt-project-select");
  if (!sel) return;
  const current = sel.value;
  sel.innerHTML =
    `<option value="">${tHtml("Toàn cục (projects_root)")}</option>` +
    state.projects.map((p) => `<option value="${esc(projKey(p))}">${esc(p.name)}${p.external ? " (" + esc(p.path) + ")" : ""}</option>`).join("");
  if (current && state.projects.some((p) => projKey(p) === current)) {
    sel.value = current;
  }
}

async function loadPromptAgents(force = false) {
  state.promptAgentsLoading = true;
  renderPromptAgentStatus();
  try {
    const data = await api(`/api/prompts/agents${force ? "?refresh=1" : ""}`);
    state.promptAgents = data.agents || [];
    // Prefer an agent that is installed and not known to be signed out.
    const usable = (a) => a.available && a.auth?.logged_in !== false;
    const available = state.promptAgents.find((a) => a.id === state.promptAgent && usable(a))
      || state.promptAgents.find(usable)
      || state.promptAgents.find((a) => a.id === state.promptAgent && a.available)
      || state.promptAgents.find((a) => a.available);
    if (available) state.promptAgent = available.id;
    state.promptAgentsLoading = false;
    renderPromptAgentControls();
    warnSignedOutAgents(force);
  } catch (err) {
    toast(err.message, "bad");
  } finally {
    state.promptAgentsLoading = false;
    renderPromptAgentStatus();
  }
}

// Commands the user runs in a terminal to sign a CLI in.
const AGENT_LOGIN_COMMANDS = { claude: "claude auth login", agy: "agy login" };
// Display names, used before /api/prompts/agents answers and for old history entries.
const AGENT_NAMES = { agy: "Antigravity CLI", claude: "Claude Code CLI" };

function agentLabel(id) {
  return state.promptAgents.find((a) => a.id === id)?.name || AGENT_NAMES[id] || id;
}

// One pill per CLI: not installed / signed out / signed in / installed (status unknown).
function agentStatusPill(a) {
  // "2.1.345 (Claude Code)" -> "2.1.345": the name already says which CLI it is.
  const bare = (a.version || "").replace(/\s*\([^)]*\)\s*$/, "");
  const version = bare ? ` ${bare}` : "";
  const name = a.name || a.id;
  if (!a.available) {
    return `<span class="pill pill-warn">${window.tmIcon("alertTriangle", 12)}<span>${tHtml("{name} chưa cài", { name: esc(name) })}</span></span>`;
  }
  if (a.auth?.logged_in === false) {
    const tip = t("Chạy \"{command}\" trong terminal để đăng nhập", { command: AGENT_LOGIN_COMMANDS[a.id] });
    return `<span class="pill pill-bad" title="${esc(tip)}">${window.tmIcon("xCircle", 12)}<span>${tHtml("{name} · chưa đăng nhập", { name: esc(name + version) })}</span></span>`;
  }
  if (a.auth?.logged_in === true) {
    const tip = a.auth.method ? t("Đăng nhập qua {method}", { method: a.auth.method }) : t("Đã đăng nhập");
    return `<span class="pill pill-ok" title="${esc(tip)}">${window.tmIcon("checkCircle", 12)}<span>${tHtml("{name} · đã đăng nhập", { name: esc(name + version) })}</span></span>`;
  }
  return `<span class="pill" title="${tHtml("Không xác định được trạng thái đăng nhập")}">${window.tmIcon("checkCircle", 12)}<span>${esc(name)}${esc(version || " OK")}</span></span>`;
}

// Tell the user once per page load (and on every manual rescan) which installed CLI is signed out,
// since the prompt tab is not the first one they see.
let signedOutWarned = false;
function warnSignedOutAgents(force) {
  if (signedOutWarned && !force) return;
  signedOutWarned = true;
  const signedOut = state.promptAgents.filter((a) => a.available && a.auth?.logged_in === false);
  if (!signedOut.length) {
    const signedIn = state.promptAgents.some((a) => a.available && a.auth?.logged_in === true);
    if (force && signedIn) toast(t("Các CLI AI đã cài đều đã đăng nhập."), "ok");
    return;
  }
  const commands = signedOut.map((a) => AGENT_LOGIN_COMMANDS[a.id]).join(" / ");
  toast(t("Chưa đăng nhập: {names}. Chạy {commands} trong terminal.", { names: signedOut.map((a) => a.name || a.id).join(", "), commands }), "bad");
}

// The CLI status pills and the sign-in hint: the parts of the agent controls with UI text, redrawn
// alone on a language switch so the chosen mode and model are kept.
function renderPromptAgentStatus() {
  const pills = $("#prompt-agents-pills");
  if (pills) {
    pills.innerHTML = state.promptAgentsLoading
      ? `<span class="pill loading-pill"><span class="job-spinner" aria-hidden="true"></span><span>${tHtml("Đang dò Antigravity CLI và Claude Code CLI…")}</span></span>`
      : state.promptAgents.map(agentStatusPill).join("");
  }
  const active = state.promptAgents.find((a) => a.id === state.promptAgent);
  const hint = $("#prompt-auth-hint");
  if (hint) {
    const signedOut = active && active.available && active.auth?.logged_in === false;
    hint.classList.toggle("hidden", !signedOut);
    if (signedOut) {
      hint.innerHTML = `${window.tmIcon("alertTriangle", 14)}<span>${tHtml("{name} chưa đăng nhập. Mở terminal, chạy {command}, đăng nhập xong bấm \"Quét lại CLI\".", {
        name: esc(active.name),
        command: `<code>${esc(AGENT_LOGIN_COMMANDS[active.id])}</code>`,
      })}</span>`;
    }
  }
}

function renderPromptAgentControls() {
  renderPromptAgentStatus();

  $$("#prompt-agent-seg .seg-btn").forEach((btn) => {
    const ag = state.promptAgents.find((a) => a.id === btn.dataset.agent);
    btn.setAttribute("aria-pressed", String(btn.dataset.agent === state.promptAgent));
    btn.disabled = ag ? !ag.available : false;
  });

  const active = state.promptAgents.find((a) => a.id === state.promptAgent);
  const modeSel = $("#prompt-mode-select");
  const modelSel = $("#prompt-model-select");
  if (active && modeSel && modelSel) {
    // A redraw for the same agent (language switch, CLI rescan) keeps the user's choices
    const sameAgent = state.promptControlsAgent === active.id;
    const keptMode = sameAgent ? modeSel.value : "";
    const keptModel = sameAgent ? modelSel.value : "";
    state.promptControlsAgent = active.id;
    modeSel.innerHTML = (active.modes || [])
      .map((m) => `<option value="${esc(m)}" ${m === active.default_mode ? "selected" : ""}>${esc(m)}</option>`)
      .join("");
    if ((active.modes || []).includes(keptMode)) modeSel.value = keptMode;
    state.promptModelChoices = promptModelChoices(active);
    modelSel.innerHTML = state.promptModelChoices
      .map((c) => `<option value="${esc(c.key)}">${esc(c.label)}</option>`)
      .join("");
    if (state.promptModelChoices.some((c) => c.key === keptModel)) modelSel.value = keptModel;
    renderPromptEffortOptions();
  }
}

// Reasoning levels, in the order they are offered
// A function, not a constant: the names follow the language chosen after the page loaded
function effortLevels() {
  return [
    ["low", t("Thấp (nhanh)")],
    ["medium", t("Trung bình")],
    ["high", t("Cao (kỹ)")],
    ["xhigh", t("Rất cao (XHigh)")],
  ];
}

// The Model list of an agent. agy bakes the reasoning level into the model ("Gemini Neon (High)",
// "Gemini Neon (Low)" are two models): those become one choice, and the level moves to the
// reasoning list. A model without levels (the CLI's default, Orchestrator) uses --effort instead.
function promptModelChoices(agent) {
  const choices = [];
  const families = new Map();
  for (const m of agent.models || []) {
    if (!m.family) {
      const label = m.id ? m.label : t("Mặc định của {name}", { name: agent.name || agentLabel(agent.id) });
      choices.push({ key: m.id, label, id: m.id, levels: null });
      continue;
    }
    let choice = families.get(m.family);
    if (!choice) {
      choice = { key: `family:${m.family}`, label: m.family, levels: {} };
      families.set(m.family, choice);
      choices.push(choice);
    }
    choice.levels[m.level] = m.id;
  }
  return choices;
}

function currentPromptModelChoice() {
  const key = $("#prompt-model-select")?.value ?? "";
  return (state.promptModelChoices || []).find((c) => c.key === key) || null;
}

// The reasoning list follows the model: its own levels for an agy family, else the --effort levels
function renderPromptEffortOptions() {
  const sel = $("#prompt-effort-select");
  if (!sel) return;
  const choice = currentPromptModelChoice();
  const kept = sel.value;
  const levels = choice?.levels
    ? effortLevels().filter(([level]) => choice.levels[level])
    : [["", t("Mặc định")], ...effortLevels().slice(0, 3)];
  sel.innerHTML = levels.map(([level, name]) => `<option value="${esc(level)}">${esc(name)}</option>`).join("");
  if (levels.some(([level]) => level === kept)) sel.value = kept;
  else if (choice?.levels) sel.value = choice.levels.medium ? "medium" : levels[0][0];
}

// The model id and --effort a run is sent with
function promptModelAndEffort() {
  const choice = currentPromptModelChoice();
  const level = $("#prompt-effort-select").value || "";
  if (choice?.levels) return { model: choice.levels[level] || "", effort: "" };
  return { model: choice?.id || "", effort: level };
}

function insertSkillStarter(skill) {
  const projRaw = $("#prompt-project-select")?.value || "";
  const projObj = state.projects.find((p) => projKey(p) === projRaw);
  const proj = projObj ? (projObj.external ? projObj.path : projObj.name) : projRaw;
  const inp = $("#prompt-input");
  if (!inp) return;
  const chips = $$("#prompt-skill-chips .chip");
  if (FIGURE_SKILLS.includes(skill)) {
    // a figure skill turns on or off; the prompt is rebuilt from every one that is on
    const chip = chips.find((c) => c.dataset.skill === skill);
    chip.setAttribute("aria-pressed", String(chip.getAttribute("aria-pressed") !== "true"));
    const picked = pickedFigureSkills();
    inp.value = picked.length ? composeFigurePrompt(picked, proj) : "";
  } else {
    // the other skills stand alone: picking one clears the figure skills
    chips.forEach((c) => c.setAttribute("aria-pressed", "false"));
    const builder = SKILL_TEMPLATES[skill];
    if (!builder) return;
    inp.value = builder(proj);
  }
  inp.focus();
  inp.setSelectionRange(inp.value.length, inp.value.length);
}

// The project names the folder in the figure prompt: follow a change of project
function refreshFigurePrompt() {
  const picked = pickedFigureSkills();
  if (picked.length) {
    const raw = $("#prompt-project-select")?.value || "";
    const obj = state.projects.find((p) => projKey(p) === raw);
    $("#prompt-input").value = composeFigurePrompt(picked, obj ? (obj.external ? obj.path : obj.name) : raw);
  }
}

function setActiveConversation(convId) {
  state.activeConversationId = convId || "";
  const bar = $("#prompt-thread-bar");
  if (!bar) return;
  bar.classList.toggle("hidden", !state.activeConversationId);
  $("#prompt-thread-id").textContent = state.activeConversationId
    ? state.activeConversationId.slice(0, 12) + "..."
    : "—";
}

function runProjectPromptInWorkbench() {
  const p = state.selectedProject;
  const text = $("#prompt-output").value.trim();
  if (!text) return;
  setActiveConversation("");
  renderPromptProjectOptions();
  if (p) $("#prompt-project-select").value = projKey(p);
  $("#prompt-input").value = text;
  switchTab("prompts");
  executePrompt();
}

function updatePromptOutputView() {
  $("#prompt-response-raw").textContent = state.promptResponseRaw || "";
  $("#prompt-response-rendered").innerHTML = state.promptResponseRaw
    ? renderSimpleMarkdown(state.promptResponseRaw)
    : `<p class="loading-line">${state.activePromptRunId ? '<span class="job-spinner" aria-hidden="true"></span>' : ""}${tHtml("Đang chờ phản hồi từ AI...")}</p>`;
}

function renderPromptAttachments() {
  const box = $("#prompt-attachments");
  if (!box) return;
  const list = state.promptAttachments || [];
  box.classList.toggle("hidden", !list.length);
  if (!list.length) {
    box.innerHTML = "";
    return;
  }
  box.innerHTML = list
    .map(
      (att) => `
      <span class="prompt-attach-chip" data-attach-id="${esc(att.id)}">
        ${window.tmIcon("paperclip", 13)}
        <span class="prompt-attach-name" title="${esc(att.name)}">${esc(att.name)}</span>
        <span class="prompt-attach-size">${esc(formatBytes(att.size))}</span>
        <button type="button" class="prompt-attach-remove" data-remove-attach="${esc(att.id)}" aria-label="${esc(t("Gỡ tệp đính kèm"))}" title="${esc(t("Gỡ tệp đính kèm"))}">
          ${window.tmIcon("x", 12)}
        </button>
      </span>
    `
    )
    .join("");
  $$("[data-remove-attach]", box).forEach((btn) => {
    btn.addEventListener("click", () => removePromptAttachment(btn.dataset.removeAttach));
  });
}

async function uploadPromptAttachments(files) {
  const btn = $("#btn-attach-prompt-files");
  if (btn) btn.classList.add("is-busy");
  let added = 0;
  try {
    for (const file of files) {
      const name = file.name || `clipboard-${Date.now()}.png`;
      const resp = await fetch(`/api/prompts/attachments?filename=${encodeURIComponent(name)}`, {
        method: "POST",
        headers: { "X-TM-Request": "1", "Content-Type": "application/octet-stream" },
        credentials: "same-origin",
        body: file,
      });
      const data = await resp.json().catch(() => ({}));
      if (!resp.ok) {
        toast(t("Không đính kèm được \"{name}\": {error}", { name, error: data.error || `HTTP ${resp.status}` }), "bad");
        continue;
      }
      state.promptAttachments.push(data);
      added += 1;
    }
    renderPromptAttachments();
    if (added > 0) toast(t("Đã đính kèm {n} tệp.", { n: added }), "ok");
  } finally {
    if (btn) btn.classList.remove("is-busy");
  }
}

async function removePromptAttachment(id) {
  state.promptAttachments = (state.promptAttachments || []).filter((a) => a.id !== id);
  renderPromptAttachments();
  try {
    await api(`/api/prompts/attachments/${encodeURIComponent(id)}/delete`, { method: "POST", json: {} });
  } catch {
    // Already removed from UI; missing temp file is harmless.
  }
}

async function executePrompt() {
  if (state.activePromptRunId) return toast(t("Đang có một câu lệnh chạy; hãy chờ hoặc bấm Dừng ngay."), "bad");
  const prompt = $("#prompt-input").value.trim();
  if (!prompt) return toast(t("Hãy nhập câu lệnh trước khi chạy."), "bad");
  const agent = state.promptAgents.find((a) => a.id === state.promptAgent);
  if (agent?.auth?.logged_in === false) {
    return toast(
      t("{name} chưa đăng nhập. Chạy {command} trong terminal rồi bấm \"Quét lại CLI\".", { name: agent.name, command: AGENT_LOGIN_COMMANDS[agent.id] }),
      "bad"
    );
  }

  const payload = {
    agent: state.promptAgent,
    prompt,
    project: $("#prompt-project-select").value || null,
    mode: $("#prompt-mode-select").value || "",
    ...promptModelAndEffort(),
    conversation_id: state.activeConversationId || "",
    attachments: (state.promptAttachments || []).map((a) => ({ id: a.id, name: a.name, path: a.path })),
  };

  const runBtn = $("#btn-run-prompt");
  runBtn.classList.add("is-busy");
  try {
    const res = await api("/api/prompts/run", { method: "POST", json: payload });
    state.promptAttachments = [];
    renderPromptAttachments();
    state.activePromptRunId = res.run_id;
    state.promptResponseRaw = "";
    state.promptStartedAt = performance.now();

    $("#btn-run-prompt").disabled = true;
    $("#btn-cancel-prompt").classList.remove("hidden");
    $("#prompt-spinner").classList.remove("hidden");
    $("#prompt-status-pill").className = "pill pill-accent";
    tText($("#prompt-status-pill"), "Đang chạy ({agent})...", { agent: agentLabel(res.agent) });
    $("#prompt-usage").textContent = "";
    $("#prompt-steps").innerHTML = "";
    $("#prompt-steps").classList.add("hidden");
    updatePromptOutputView();

    if (state.promptElapsedTimer) clearInterval(state.promptElapsedTimer);
    state.promptElapsedTimer = setInterval(() => {
      const sec = ((performance.now() - state.promptStartedAt) / 1000).toFixed(1);
      $("#prompt-elapsed").textContent = `${sec}s`;
    }, 200);

    if (state.activePromptSource) state.activePromptSource.close();
    const es = new EventSource(`/api/prompts/${encodeURIComponent(res.run_id)}/events`);
    state.activePromptSource = es;

    es.addEventListener("prompt", async (ev) => {
      const data = JSON.parse(ev.data);
      if (data.type === "session" && data.conversation_id) {
        setActiveConversation(data.conversation_id);
      } else if (data.type === "step") {
        const stepsEl = $("#prompt-steps");
        stepsEl.classList.remove("hidden");
        const row = document.createElement("div");
        row.textContent = `[${data.state || "STEP"}] ${data.label || data.step_type}`;
        stepsEl.appendChild(row);
        stepsEl.scrollTop = stepsEl.scrollHeight;
      } else if (data.type === "delta") {
        state.promptResponseRaw += data.text || "";
        updatePromptOutputView();
      } else if (data.type === "raw") {
        const stepsEl = $("#prompt-steps");
        stepsEl.classList.remove("hidden");
        const row = document.createElement("div");
        row.textContent = data.line || "";
        stepsEl.appendChild(row);
      } else if (data.type === "done") {
        es.close();
        state.activePromptSource = null;
        finishPromptRun(data);
        await loadPromptHistory();
        await refreshAll();
      }
    });

    es.onerror = () => {
      es.close();
      state.activePromptSource = null;
      if (state.activePromptRunId) {
        finishPromptRun({ status: "failed", exit_code: 1 });
      }
    };
  } catch (err) {
    runBtn.classList.remove("is-busy");
    toast(err.message, "bad");
  }
}

function finishPromptRun(data) {
  state.activePromptRunId = null;
  if (state.promptElapsedTimer) {
    clearInterval(state.promptElapsedTimer);
    state.promptElapsedTimer = null;
  }
  $("#btn-run-prompt").disabled = false;
  $("#btn-run-prompt").classList.remove("is-busy");
  $("#btn-cancel-prompt").classList.add("hidden");
  $("#prompt-spinner").classList.add("hidden");

  if (data.conversation_id) setActiveConversation(data.conversation_id);
  if (!state.promptResponseRaw && data.response) {
    state.promptResponseRaw = data.response;
    updatePromptOutputView();
  }

  const ok = data.status === "done";
  const cancelled = data.status === "cancelled";
  $("#prompt-status-pill").className = ok ? "pill pill-ok" : cancelled ? "pill pill-warn" : "pill pill-bad";
  const pill = $("#prompt-status-pill");
  if (ok) tText(pill, "Hoàn tất");
  else if (cancelled) tText(pill, "Đã dừng");
  else tText(pill, "Lỗi (mã {code})", { code: data.exit_code ?? 1 });

  if (data.duration_seconds != null) {
    $("#prompt-elapsed").textContent = `${Number(data.duration_seconds).toFixed(1)}s`;
  }
  const tokens = data.usage?.total_tokens;
  if (tokens) {
    $("#prompt-usage").textContent = `${Number(tokens).toLocaleString()} tokens`;
  }
  toast(ok ? t("AI đã thực hiện xong câu lệnh.") : cancelled ? t("Đã dừng câu lệnh.") : t("Câu lệnh kết thúc với lỗi."), ok ? "ok" : "bad");

  // agy in accept-edits (or plan) refuses every command when run from here: say how to fix it
  const seen = [state.promptResponseRaw, data.response, data.error, $("#prompt-steps").textContent].join("\n");
  if (/headless mode cannot prompt for/i.test(seen)) {
    toast(t("Antigravity CLI bị chặn chạy lệnh ở chế độ quyền này. Chọn Chế độ quyền \"auto\" rồi chạy lại."), "bad");
  }
}

async function cancelPrompt() {
  if (!state.activePromptRunId) return;
  try {
    await api(`/api/prompts/${encodeURIComponent(state.activePromptRunId)}/cancel`, { method: "POST", json: {} });
  } catch (err) {
    toast(err.message, "bad");
  }
}

async function loadPromptHistory() {
  try {
    const data = await api("/api/prompts/history");
    state.promptHistory = data.runs || [];
    $("#badge-prompts").textContent = String(state.promptHistory.length);
    renderPromptHistory();
  } catch {
    // Non-fatal on startup
  }
}

async function clearPromptHistory() {
  if (!state.promptHistory.length) return toast(t("Lịch sử câu lệnh đang trống."));
  if (!confirm(t("Xoá {count} câu lệnh trong lịch sử? Không thể hoàn tác.", { count: state.promptHistory.length }))) return;
  try {
    const res = await api("/api/prompts/history/clear", { method: "POST" });
    await loadPromptHistory();
    toast(t("Đã xoá {count} câu lệnh khỏi lịch sử.", { count: res.cleared }), "ok");
  } catch (err) {
    toast(err.message, "bad");
  }
}

async function deletePromptHistoryItem(runId) {
  const run = state.promptHistory.find((x) => x.run_id === runId);
  if (!run) return;
  const preview = run.prompt.length > 80 ? `${run.prompt.slice(0, 80)}…` : run.prompt;
  if (!confirm(t("Xoá câu lệnh này khỏi lịch sử? Không thể hoàn tác.\n\n{prompt}", { prompt: preview }))) return;
  try {
    await api(`/api/prompts/${encodeURIComponent(runId)}/delete`, { method: "POST" });
    await loadPromptHistory();
    toast(t("Đã xoá câu lệnh khỏi lịch sử."), "ok");
  } catch (err) {
    toast(err.message, "bad");
  }
}

function renderPromptHistory() {
  const list = $("#prompt-history-list");
  if (!list) return;
  if (!state.promptHistory.length) {
    list.innerHTML = `<p class="muted small">${tHtml("Chưa chạy câu lệnh nào.")}</p>`;
    return;
  }
  list.innerHTML = state.promptHistory
    .map((r) => {
      const ok = r.status === "done";
      const cancelled = r.status === "cancelled";
      const pillCls = ok ? "pill-ok" : cancelled ? "pill-warn" : r.status === "running" ? "pill-accent" : "pill-bad";
      const dur = r.duration_seconds != null ? `${Number(r.duration_seconds).toFixed(1)}s` : "";
      return `<div class="history-item">
        <div class="history-meta">
          <span class="inline-group">
            <span class="pill pill-primary">${esc(agentLabel(r.agent))}</span>
            ${r.project ? `<span class="pill">${esc(r.project)}</span>` : ""}
            <span class="pill ${pillCls}">${esc(r.status)}</span>
          </span>
          <span class="muted small tabular">${esc(dur)}</span>
        </div>
        <div class="history-prompt">${esc(r.prompt)}</div>
        <div class="inline-group">
          <button type="button" class="btn btn-ghost btn-sm" data-view-run="${esc(r.run_id)}">${tHtml("Xem kết quả")}</button>
          ${r.conversation_id ? `<button type="button" class="btn btn-secondary btn-sm" data-resume-run="${esc(r.run_id)}">${tHtml("Tiếp tục hội thoại")}</button>` : ""}
          ${r.status === "running" ? "" : `<button type="button" class="btn btn-danger-ghost btn-sm history-delete" data-delete-run="${esc(r.run_id)}" title="${esc(t("Xoá câu lệnh này khỏi lịch sử"))}" aria-label="${esc(t("Xoá câu lệnh này khỏi lịch sử"))}">${window.tmIcon("trash", 14)}</button>`}
        </div>
      </div>`;
    })
    .join("");

  list.querySelectorAll("[data-view-run]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const run = state.promptHistory.find((x) => x.run_id === btn.dataset.viewRun);
      if (!run) return;
      state.promptResponseRaw = run.response_text || t("(Không có nội dung phản hồi)");
      $("#prompt-status-pill").className = run.status === "done" ? "pill pill-ok" : "pill pill-warn";
      plainText($("#prompt-status-pill"), `${agentLabel(run.agent)} · ${run.status}`);
      $("#prompt-elapsed").textContent = run.duration_seconds != null ? `${Number(run.duration_seconds).toFixed(1)}s` : "";
      updatePromptOutputView();
    });
  });

  list.querySelectorAll("[data-delete-run]").forEach((btn) => {
    btn.addEventListener("click", () => deletePromptHistoryItem(btn.dataset.deleteRun));
  });

  list.querySelectorAll("[data-resume-run]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const run = state.promptHistory.find((x) => x.run_id === btn.dataset.resumeRun);
      if (!run) return;
      state.promptAgent = run.agent;
      renderPromptAgentControls();
      if (run.project && state.projects.some((p) => p.name === run.project)) {
        $("#prompt-project-select").value = run.project;
      }
      setActiveConversation(run.conversation_id);
      $("#prompt-input").focus();
      toast(t("Đã nạp hội thoại để hỏi tiếp."), "ok");
    });
  });
}

document.addEventListener("DOMContentLoaded", bootstrap);
document.addEventListener("DOMContentLoaded", initProjectMenu);
