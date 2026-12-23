"use strict";

(function () {
  const SKILLS = [
    {
      name: "tm-create",
      group: "exam",
      groupVi: "Soạn đề",
      groupEn: "Exams",
      descVi: "Chuyển PDF, ảnh, Word thành đề OLM/Azota hoàn chỉnh; sửa đề và đồng bộ Word.",
      descEn: "Convert PDF, photo, or Word into an OLM/Azota exam; edit and sync Word.",
      promptVi: "Tạo đề OLM từ file D:/Đề thi/đề toán.pdf",
      promptEn: "Make an OLM exam from D:/Exams/math.pdf",
    },
    {
      name: "tm-doc-scan",
      group: "exam",
      groupVi: "Soạn đề",
      groupEn: "Exams",
      descVi: "Trích chữ, đọc trang scan, xuất ảnh trang và cắt hình từ PDF/Word.",
      descEn: "Extract text, OCR scans, render pages, and crop figures from PDF/Word.",
      promptVi: "Lấy chữ trong file PDF này và cắt các hình ở trang 2",
      promptEn: "Extract the text of this PDF and crop the figures on page 2",
    },
    {
      name: "tm-template",
      group: "exam",
      groupVi: "Soạn đề",
      groupEn: "Exams",
      descVi: "Nạp, chọn, gỡ mẫu đề OLM/Azota (SHA-256) và đổi file Word mẫu.",
      descEn: "Load, select, remove OLM/Azota templates (SHA-256) and Word styles.",
      promptVi: "Nạp mẫu OLM và dùng mẫu đó",
      promptEn: "Load the OLM template and use it",
    },
    {
      name: "tm-tex-img",
      group: "visual",
      groupVi: "Hình ảnh",
      groupEn: "Visuals",
      descVi: "Vẽ hình học, bảng biến thiên và đồ thị bằng TikZ/PGFPlots ra .tex và .png.",
      descEn: "Draw geometry, variation tables, and graphs with TikZ/PGFPlots (.tex + .png).",
      promptVi: "Vẽ đồ thị hàm số y = x^2 - 2x bằng TikZ",
      promptEn: "Draw the graph of y = x^2 - 2x with TikZ",
    },
    {
      name: "tm-plot",
      group: "visual",
      groupVi: "Hình ảnh",
      groupEn: "Visuals",
      descVi: "Vẽ biểu đồ cột, tròn, thống kê từ bảng số liệu bằng Matplotlib (.py + .png).",
      descEn: "Plot bar, pie, and data charts with Matplotlib (.py + .png).",
      promptVi: "Vẽ biểu đồ cột từ bảng điểm này",
      promptEn: "Plot a bar chart from this score table",
    },
    {
      name: "tm-animate",
      group: "visual",
      groupVi: "Hình ảnh",
      groupEn: "Visuals",
      descVi: "Tạo ảnh động .gif hoặc video .mp4 minh họa từ TeX, Matplotlib hay ảnh rời.",
      descEn: "Generate .gif or .mp4 animations from TeX, Matplotlib, or image frames.",
      promptVi: "Làm ảnh gif điểm M chạy trên đường tròn",
      promptEn: "Make a GIF animation of point M moving along a circle",
    },
    {
      name: "tm-testywhere",
      group: "testywhere",
      groupVi: "Testywhere",
      groupEn: "Testywhere",
      descVi: "Xuất một file .html Testywhere chạy offline, chế độ Thi hoặc Luyện tập.",
      descEn: "Export one offline Testywhere .html page with Test and Practice modes.",
      promptVi: "Tạo trang làm bài offline từ đề này",
      promptEn: "Make an offline test page from this exam",
    },
    {
      name: "tm-testywhere-theme",
      group: "testywhere",
      groupVi: "Testywhere",
      groupEn: "Testywhere",
      descVi: "Tạo, chỉnh màu sáng/tối, kiểm tương phản và cài theme cho Testywhere.",
      descEn: "Create, recolor light/dark palettes, check contrast, and install themes.",
      promptVi: "Làm một theme màu xanh dương có nền tối cho Testywhere",
      promptEn: "Make a dark blue theme for Testywhere",
    },
    {
      name: "tm-dashboard",
      group: "system",
      groupVi: "Hệ thống",
      groupEn: "System",
      descVi: "Mở, tạo shortcut Desktop hoặc tắt giao diện web TestMation Dashboard.",
      descEn: "Open, create a Desktop shortcut, or stop the local web Dashboard.",
      promptVi: "Mở dashboard TestMation",
      promptEn: "Open the TestMation dashboard",
    },
    {
      name: "tm-setting",
      group: "system",
      groupVi: "Hệ thống",
      groupEn: "System",
      descVi: "Xem và đổi thiết lập ngôn ngữ, lời giải, đánh số câu và đầu ra.",
      descEn: "View and update language, solution detail, numbering, and outputs.",
      promptVi: "Cho tôi xem thiết lập TestMation",
      promptEn: "Show my TestMation settings",
    },
    {
      name: "tm-setup",
      group: "system",
      groupVi: "Hệ thống",
      groupEn: "System",
      descVi: "Kiểm tra máy và cài uv, Python, Pandoc, Matplotlib, TinyTeX, ffmpeg.",
      descEn: "Check your machine and install uv, Python, Pandoc, Matplotlib, TinyTeX, ffmpeg.",
      promptVi: "Cài đặt TestMation trên máy này",
      promptEn: "Set up TestMation on this computer",
    },
  ];

  const GALLERY = {
    projects: { vi: "./img/vi/Dashboard-Projects.png", en: "./img/en/Dashboard-Projects.png", capKey: "gal_cap_projects" },
    project: { vi: "./img/vi/Dashboard-Project.png", en: "./img/en/Dashboard-Project.png", capKey: "gal_cap_project" },
    prompts: { vi: "./img/vi/Dashboard-Prompts.png", en: "./img/en/Dashboard-Prompts.png", capKey: "gal_cap_prompts" },
    studio: { vi: "./img/vi/Dashboard-Theme-Studio.png", en: "./img/en/Dashboard-Theme-Studio.png", capKey: "gal_cap_studio" },
  };

  const GUIDE_PROMPTS = [
    {
      vi: "Tải mẫu OLM về",
      en: "Download the OLM template",
      noteVi: "Tải mẫu chính thức OLM/Azota (1 lần/máy).",
      noteEn: "Downloads the official OLM/Azota template once.",
    },
    {
      vi: "Tạo đề OLM từ file D:/Đề thi/đề toán.pdf",
      en: "Make an OLM exam from D:/Exams/math.pdf",
      noteVi: "Xuất trọn đề Word, lời giải và report.md.",
      noteEn: "Builds the Word exam, solutions, and report.md.",
    },
    {
      vi: "Vẽ đồ thị hàm số y = x^2 - 2x bằng TikZ",
      en: "Draw the graph of y = x^2 - 2x with TikZ",
      noteVi: "Tạo file .tex gốc và ảnh .png sắc nét.",
      noteEn: "Outputs both .tex source and crisp .png.",
    },
    {
      vi: "Tạo trang làm bài offline từ đề này",
      en: "Make an offline test page from this exam",
      noteVi: "Tạo 1 file .html Testywhere chạy không cần mạng.",
      noteEn: "Builds one offline Testywhere .html page.",
    },
    {
      vi: "Mở dashboard TestMation",
      en: "Open the TestMation dashboard",
      noteVi: "Mở giao diện quản lý bằng chuột trên trình duyệt.",
      noteEn: "Launches the local web dashboard.",
    },
  ];

  const state = {
    skillSearch: "",
    skillFilter: "all",
    galleryKey: "projects",
    guideTab: "cloud",
  };

  function lang() {
    return window.tmSiteI18n.getLang();
  }

  function escHtml(str) {
    return String(str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function showToast(message) {
    const container = document.getElementById("toast-container");
    if (!container) return;
    const toast = document.createElement("div");
    toast.className = "toast";
    toast.innerHTML = `${window.tmIcon("checkCircle", 16)}<span>${escHtml(message)}</span>`;
    container.appendChild(toast);
    setTimeout(() => {
      toast.style.opacity = "0";
      toast.style.transition = "opacity 0.2s ease";
      setTimeout(() => toast.remove(), 220);
    }, 2200);
  }

  async function copyText(text) {
    try {
      await navigator.clipboard.writeText(text);
    } catch (e) {
      const ta = document.createElement("textarea");
      ta.value = text;
      ta.style.position = "fixed";
      ta.style.opacity = "0";
      document.body.appendChild(ta);
      ta.select();
      document.execCommand("copy");
      ta.remove();
    }
    showToast(lang() === "en" ? "Copied to clipboard" : "Đã sao chép vào bộ nhớ tạm");
  }

  function syncThemeIcon() {
    const slot = document.getElementById("theme-icon-slot");
    if (!slot) return;
    const isDark = document.documentElement.dataset.theme === "dark";
    slot.innerHTML = window.tmIcon(isDark ? "sun" : "moon", 16);
  }

  function toggleTheme() {
    const next = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
    document.documentElement.dataset.theme = next;
    try { localStorage.setItem("tm_dash_theme", next); } catch (e) { /* ignore */ }
    syncThemeIcon();
  }

  function setGuideTab(tabKey, { pushHash = false } = {}) {
    const root = document.getElementById("guide-root");
    if (!root) return;
    const valid = ["cloud", "plugin", "faq"];
    const next = valid.includes(tabKey) ? tabKey : "cloud";
    state.guideTab = next;
    document.querySelectorAll("#guide-tabs .pill-tab").forEach((btn) => {
      btn.setAttribute("aria-selected", String(btn.dataset.guideTab === next));
    });
    root.querySelectorAll(".guide-panel").forEach((panel) => {
      panel.classList.toggle("active", panel.id === `guide-panel-${next}`);
    });
    if (pushHash) {
      const targetHash = next === "cloud" ? "" : `#${next}`;
      const base = window.location.pathname + window.location.search;
      history.replaceState(null, "", base + targetHash);
    }
  }

  function applyGuideHash() {
    if (!document.getElementById("guide-root")) return;
    const raw = (window.location.hash || "").replace(/^#/, "").trim().toLowerCase();
    if (raw === "cloud" || raw === "faq" || raw === "plugin") {
      setGuideTab(raw, { pushHash: false });
    }
  }

  function renderSkills() {
    const grid = document.getElementById("skills-grid");
    const empty = document.getElementById("skills-empty");
    if (!grid || !empty) return;

    const q = state.skillSearch.trim().toLowerCase();
    const isEn = lang() === "en";
    const copyLabel = isEn ? "Copy" : "Sao chép";

    const items = SKILLS.filter((skill) => {
      if (state.skillFilter !== "all" && skill.group !== state.skillFilter) return false;
      if (!q) return true;
      const hay = [
        skill.name,
        isEn ? skill.groupEn : skill.groupVi,
        isEn ? skill.descEn : skill.descVi,
        isEn ? skill.promptEn : skill.promptVi,
      ].join(" ").toLowerCase();
      return hay.includes(q);
    });

    if (items.length === 0) {
      grid.classList.add("hidden");
      empty.classList.remove("hidden");
      return;
    }

    empty.classList.add("hidden");
    grid.classList.remove("hidden");

    const pillClass = (group) => {
      if (group === "testywhere") return "pill pill-accent";
      if (group === "exam") return "pill pill-primary";
      if (group === "visual") return "pill pill-ok";
      return "pill";
    };

    grid.innerHTML = items.map((s) => {
      const groupLabel = isEn ? s.groupEn : s.groupVi;
      const desc = isEn ? s.descEn : s.descVi;
      const prompt = isEn ? s.promptEn : s.promptVi;
      return `
        <article class="skill-card">
          <div class="skill-card-head">
            <span class="skill-name">/${escHtml(s.name)}</span>
            <span class="${pillClass(s.group)}">${escHtml(groupLabel)}</span>
          </div>
          <p>${escHtml(desc)}</p>
          <div class="skill-card-foot">
            <span class="prompt-quote" title="${escHtml(prompt)}">&ldquo;${escHtml(prompt)}&rdquo;</span>
            <button type="button" class="btn btn-secondary btn-sm" data-copy-text="${escHtml(prompt)}">
              ${window.tmIcon("copy", 13)}
              <span>${escHtml(copyLabel)}</span>
            </button>
          </div>
        </article>
      `;
    }).join("");
  }

  function renderGallery() {
    const spec = GALLERY[state.galleryKey] || GALLERY.projects;
    const img = document.getElementById("dash-gallery-img");
    const cap = document.getElementById("dash-gallery-cap");
    const trigger = document.getElementById("dash-gallery-trigger");
    if (!img || !cap || !trigger) return;

    img.src = lang() === "en" ? spec.en : spec.vi;
    trigger.dataset.imgVi = spec.vi;
    trigger.dataset.imgEn = spec.en;
    trigger.dataset.captionKey = spec.capKey;
    cap.dataset.i18n = spec.capKey;
    cap.textContent = window.tmSiteI18n.t(spec.capKey);
  }

  function renderGuidePrompts() {
    const container = document.getElementById("guide-prompt-samples");
    if (!container) return;
    const isEn = lang() === "en";
    const copyLabel = isEn ? "Copy" : "Sao chép";
    container.innerHTML = GUIDE_PROMPTS.map((item) => {
      const cmd = isEn ? item.en : item.vi;
      const note = isEn ? item.noteEn : item.noteVi;
      return `
        <div class="prompt-row">
          <div style="min-width:0; flex:1;">
            <span class="prompt-row-cmd">&ldquo;${escHtml(cmd)}&rdquo;</span>
            <span class="muted small">${escHtml(note)}</span>
          </div>
          <button type="button" class="btn btn-secondary btn-sm" data-copy-text="${escHtml(cmd)}">
            ${window.tmIcon("copy", 13)}
            <span>${escHtml(copyLabel)}</span>
          </button>
        </div>
      `;
    }).join("");
  }

  function openLightbox(triggerEl) {
    const backdrop = document.getElementById("lightbox-backdrop");
    const img = document.getElementById("lightbox-img");
    const caption = document.getElementById("lightbox-caption");
    if (!backdrop || !img || !caption) return;
    const src = lang() === "en" ? triggerEl.dataset.imgEn : triggerEl.dataset.imgVi;
    const capText = triggerEl.dataset.captionKey ? window.tmSiteI18n.t(triggerEl.dataset.captionKey) : "";
    img.src = src;
    img.alt = capText;
    caption.textContent = capText;
    backdrop.classList.remove("hidden");
  }

  function closeLightbox() {
    const backdrop = document.getElementById("lightbox-backdrop");
    if (backdrop) backdrop.classList.add("hidden");
  }

  function wireEvents() {
    const themeBtn = document.getElementById("btn-theme-toggle");
    if (themeBtn) themeBtn.addEventListener("click", toggleTheme);

    const langBtn = document.getElementById("btn-lang-toggle");
    if (langBtn) {
      langBtn.addEventListener("click", () => {
        window.tmSiteI18n.toggle();
        renderSkills();
        renderGallery();
        renderGuidePrompts();
      });
    }

    const mobileBtn = document.getElementById("btn-mobile-menu");
    const drawer = document.getElementById("mobile-drawer");
    if (mobileBtn && drawer) {
      mobileBtn.addEventListener("click", () => {
        const open = drawer.classList.toggle("open");
        mobileBtn.setAttribute("aria-expanded", String(open));
      });
      drawer.querySelectorAll("a").forEach((link) => {
        link.addEventListener("click", () => {
          drawer.classList.remove("open");
          mobileBtn.setAttribute("aria-expanded", "false");
        });
      });
    }

    document.addEventListener("click", (ev) => {
      const selectGuide = ev.target.closest("[data-select-guide]");
      if (selectGuide) {
        setGuideTab(selectGuide.dataset.selectGuide);
        return;
      }

      const copyTarget = ev.target.closest("[data-copy-target]");
      if (copyTarget) {
        const el = document.getElementById(copyTarget.dataset.copyTarget);
        if (el) copyText(el.textContent.trim());
        return;
      }

      const copyInline = ev.target.closest("[data-copy-text]");
      if (copyInline) {
        copyText(copyInline.dataset.copyText);
        return;
      }

      const lightboxTrigger = ev.target.closest("[data-lightbox]");
      if (lightboxTrigger) {
        openLightbox(lightboxTrigger);
      }
    });

    const skillSearch = document.getElementById("skill-search");
    if (skillSearch) {
      skillSearch.addEventListener("input", () => {
        state.skillSearch = skillSearch.value;
        renderSkills();
      });
    }

    document.querySelectorAll("#skill-filters .chip").forEach((chip) => {
      chip.addEventListener("click", () => {
        state.skillFilter = chip.dataset.filter;
        document.querySelectorAll("#skill-filters .chip").forEach((c) => {
          c.setAttribute("aria-pressed", String(c === chip));
        });
        renderSkills();
      });
    });

    document.querySelectorAll("#dash-gallery-tabs .pill-tab").forEach((tab) => {
      tab.addEventListener("click", () => {
        state.galleryKey = tab.dataset.gallery;
        document.querySelectorAll("#dash-gallery-tabs .pill-tab").forEach((t) => {
          t.setAttribute("aria-selected", String(t === tab));
        });
        renderGallery();
      });
    });

    document.querySelectorAll("#guide-tabs .pill-tab").forEach((tab) => {
      tab.addEventListener("click", () => setGuideTab(tab.dataset.guideTab, { pushHash: true }));
    });
    window.addEventListener("hashchange", applyGuideHash);

    const claudeBtn = document.getElementById("agent-tab-claude");
    const agyBtn = document.getElementById("agent-tab-agy");
    const claudePane = document.getElementById("install-claude");
    const agyPane = document.getElementById("install-agy");
    if (claudeBtn && agyBtn && claudePane && agyPane) {
      claudeBtn.addEventListener("click", () => {
        claudeBtn.setAttribute("aria-pressed", "true");
        agyBtn.setAttribute("aria-pressed", "false");
        claudePane.classList.remove("hidden");
        agyPane.classList.add("hidden");
      });
      agyBtn.addEventListener("click", () => {
        claudeBtn.setAttribute("aria-pressed", "false");
        agyBtn.setAttribute("aria-pressed", "true");
        claudePane.classList.add("hidden");
        agyPane.classList.remove("hidden");
      });
    }

    const closeLbBtn = document.getElementById("btn-close-lightbox");
    const lbBackdrop = document.getElementById("lightbox-backdrop");
    if (closeLbBtn) closeLbBtn.addEventListener("click", closeLightbox);
    if (lbBackdrop) {
      lbBackdrop.addEventListener("click", (ev) => {
        if (ev.target === lbBackdrop) closeLightbox();
      });
    }
    document.addEventListener("keydown", (ev) => {
      if (ev.key === "Escape") closeLightbox();
    });
  }

  function init() {
    window.tmHydrateIcons(document);
    window.tmSiteI18n.init();
    syncThemeIcon();
    wireEvents();
    renderSkills();
    renderGallery();
    renderGuidePrompts();
    applyGuideHash();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
