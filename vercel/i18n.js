"use strict";

// Concise bilingual dictionary (Vietnamese default in HTML + English here).
(function () {
  const STORAGE_KEY = "tm_site_lang";

  const EN = {
    page_title_intro: "TestMation — Overview",
    page_title_features: "Features — TestMation",
    page_title_guide: "Guide — TestMation",
    page_title_support: "Support — TestMation",
    skip_main: "Skip to main content",
    main_nav_aria: "Main navigation",
    nav_intro: "Overview",
    nav_features: "Features",
    nav_guide: "Guide",
    nav_support: "Support",
    nav_releases: "Releases",
    theme_toggle_aria: "Switch light or dark mode",
    theme_toggle_title: "Light / Dark",

    hero_badge: "AI Exam Assistant · Free",
    hero_title: "Old exams to online-ready tests, in 3 steps.",
    hero_lead: "Turn photos, PDFs, and Word files into standard <strong>Azota</strong> and <strong>OLM</strong> <code>.docx</code> exams (native OMML) plus offline <strong>Testywhere</strong> pages.",
    hero_cta_start: "Get started",
    hero_cta_features: "See features",
    hero_shot_note: "Manage exams, sync Word edits, and build Testywhere with a mouse",
    zoom_hint: "Zoom",

    intro_eyebrow: "Overview",
    intro_heading: "Less manual work. Same exam quality.",
    intro_lead: "TestMation reformats existing exams for direct platform import — no retyping, no syntax guesswork, no invented questions.",
    pillar_1_title: "Azota & OLM ready",
    pillar_1_desc: "100% compatible with multiple-choice, True/False, short answer, and grouped HSA/V-ACT items.",
    pillar_2_title: "Native Word math (OMML)",
    pillar_2_desc: "Sharp Equation Editor formulas that stay editable directly inside Microsoft Word.",
    pillar_3_title: "Crisp figures & offline tests",
    pillar_3_desc: "Crop figures or redraw with TikZ/Matplotlib; export a single offline Testywhere <code>.html</code>.",

    stat_1: "Regular, HSA & V-ACT exams",
    stat_2: "Exams, figures, Testywhere, Dashboard",
    stat_3: "Claude Code & Antigravity (Windows)",
    stat_4: "Open source · GNU AGPLv3",

    way_b_title: "Way B: Plugin (AI Coding Agent)",
    way_b_sub: "Claude Code · Antigravity on Windows",
    badge_recommended: "Recommended",
    way_b_1: "<strong>One prompt:</strong> scan, format, build Word, check errors, write <code>report.md</code>.",
    way_b_2: "<strong>Academic visuals:</strong> TikZ, PGFPlots, Matplotlib, plus <code>.gif/.mp4</code> animations.",
    way_b_3: "<strong>Multi-output:</strong> two-way Word Sync, OLM ↔ Azota, Testywhere, and LaTeX.",
    way_b_4: "<strong>Local Dashboard:</strong> point-and-click UI with persistent data in <code>~/.testmation/</code>.",
    way_b_cta: "Install Plugin",

    way_a_title: "Way A: Web AI (Cloud Template)",
    way_a_sub: "ChatGPT · Claude · Gemini · DeepSeek",
    badge_frozen: "Frozen",
    way_a_1: "<strong>Zero install:</strong> download a prompt file and attach it to your chat.",
    way_a_2: "<strong>3 commands:</strong> run <code>P1</code> → <code>P2</code> → <code>P3</code> to export <code>.docx</code>.",
    way_a_3: "<strong>Exam presets:</strong> Regular VI/EN, HSA (150 Qs), V-ACT (120 Qs).",
    way_a_4: "These prompts are kept as they are and are no longer updated alongside the plugin.",
    way_a_cta: "Use Web AI",

    arch_title: "How the Plugin runs",
    arch_pill: "Runs locally",
    fig_diagram_cap: "The agent picks the right skill, executes offline in an isolated Python venv, and saves each exam cleanly.",
    flow_1_t: "1. Environment check",
    flow_1_d: "Session hook launches <code>tm-setup</code> when dependencies are missing.",
    flow_2_t: "2. Skill routing",
    flow_2_d: "Plain-language requests automatically pick from 11 specialized skills.",
    flow_3_t: "3. Offline execution",
    flow_3_d: "<code>tm.py</code> runs inside an isolated <code>uv</code>/Python environment.",
    flow_4_t: "4. Safe user data",
    flow_4_d: "Settings live in <code>~/.testmation/</code>; exams stay in <code>~/Documents/TestMation</code>.",

    next_from_intro_t: "Explore all 11 skills & Dashboard",
    next_from_intro_d: "Preview real screenshots and copy sample prompts by task.",

    feat_eyebrow: "Smart Exam Toolkit",
    feat_heading: "One source. Every output.",
    feat_lead: "From one <code>.md</code> exam source, build OMML Word files, offline Testywhere pages, scientific figures, and LaTeX <code>ex_test</code>.",
    ribbon_word_title: "OLM & Azota Word exams",
    ribbon_word_desc: "Build OMML <code>.docx</code> files, run automated checks, sync Word edits two-way, and convert OLM ↔ Azota.",
    ribbon_tw_title: "Offline Testywhere (.html)",
    ribbon_tw_desc: "Bundle questions, figures, and math into one standalone <code>.html</code> — runs offline on phones and PCs.",

    dash_showcase_title: "TestMation Dashboard",
    dash_showcase_desc: "Point-and-click local UI — your exams never leave your machine.",
    gal_projects: "Projects",
    gal_project: "Exam view",
    gal_prompts: "AI Prompts",
    gal_studio: "Theme Studio",
    gal_cap_projects: "Track all exam projects, Word sync status, and review flags at a glance.",
    gal_cap_project: "Run Sync, Build .docx, Check, conversion, page preview, and Testywhere in one screen.",
    gal_cap_prompts: "Run TestMation prompts through Antigravity CLI or Claude Code CLI with live output.",
    gal_cap_studio: "Edit light/dark palettes, verify contrast, preview mobile/desktop, and pack .zip themes.",

    skills_title: "11 automated skills (tm-*)",
    skills_hint: "Filter by group or copy a sample prompt.",
    skill_search_ph: "Search skill, TikZ, Word, Testywhere...",
    skill_search_aria: "Search skills",
    filter_all: "All (11)",
    filter_exam: "Exams",
    filter_visual: "Visuals",
    filter_system: "System",
    skills_empty_desc: "No matching skills.",

    outputs_title: "4 output formats",
    out_docx: "Ready for Azota/OLM import, with custom fonts and margins via a Word template.",
    out_report: "Flags missing keys, blurry figures, or skipped steps for quick review.",
    out_tw: "One offline HTML file for students to test or practice anywhere.",
    out_tex: "Structured for <code>ex_test 3.1</code>, ready to compile with pdfLaTeX.",

    next_from_feat_t: "Ready to start?",
    next_from_feat_d: "Start right away on Web AI or install the Plugin in 2 commands.",

    guide_eyebrow: "Get Started in 3 Steps",
    guide_heading: "Pick your workflow. Build exams in minutes.",
    guide_lead: "Start right away with <strong>Way A (Web AI)</strong> with zero install, or use <strong>Way B (Plugin)</strong> for full local automation.",
    guide_sub_cloud: "Way A: Web AI",
    guide_sub_plugin: "Way B: Plugin",
    guide_sub_faq: "FAQ",

    req_1_t: "Agent",
    req_needed: "Required",
    req_opt: "Optional",
    req_auto: "Automatic",
    req_1_d: "Claude Code or Antigravity on Windows 10/11.",
    req_2_d: "Used for initial setup and fetching official templates.",
    req_3_d: "Renders Word pages so the agent catches overflowing formulas.",
    req_4_d: "<code>tm-setup</code> installs into <code>~/.testmation/</code> after you approve.",

    p_s1_title: "Install the Plugin",
    p_s1_desc: "Choose your agent and copy the commands:",
    code_claude_install: "Install (inside Claude Code)",
    code_claude_update: "Update (PowerShell)",
    code_agy_install: "Install (PowerShell)",
    code_agy_update: "Update (PowerShell)",
    btn_copy: "Copy",
    fig_p1_cap: "The agent always asks before downloading missing tools.",

    p_s2_title: "Setup & Load a template",
    p_s2_setup_t: "Open a new session",
    p_s2_setup_d: "<code>tm-setup</code> runs automatically to install <code>uv</code>, Python, Pandoc (plus optional Matplotlib, TinyTeX).",
    p_s2_tpl_t: "Load OLM / Azota template",
    p_s2_tpl_d: "Say <code>\"Load the OLM template\"</code> or <code>\"Load the Azota template\"</code> — verified via SHA-256.",

    p_s3_title: "Ask in plain language",
    p_s3_desc: "No CLI flags to memorize — copy a prompt below:",
    fig_p2_cap: "One prompt produces the Word exam, figures, and review report.",

    p_s4_title: "Review & Upload",
    p_s4_p1: "Exams are saved in <code>~/Documents/TestMation</code> with <code>.docx</code>, <code>.md</code>, <code>media/</code>, and <code>report.md</code>.",
    p_s4_c1: "Check <code>report.md</code> for any flagged items.",
    p_s4_c2: "Edited in Word? Say \"sync it\" or click <strong>Sync</strong> in Dashboard.",
    p_s4_c3: "Import the <code>.docx</code> into Azota or OLM and assign.",
    c_link_azota: "Azota guide",
    c_link_olm: "OLM guide",
    fig_p3_cap: "The platform automatically detects all questions and answer keys from .docx.",

    cloud_freeze_title: "Runs in your browser — nothing to install",
    cloud_freeze_body: "These prompts are kept as they are and are no longer updated alongside the plugin. For figures, Testywhere, or Dashboard, use Way B (Plugin).",
    c_s1_title: "Download a prompt template",
    c_s1_desc: "Download and attach the file to chat — do not paste raw text.",
    c_tbl_type: "Exam type",
    c_row_vi: "Regular (VI)",
    c_row_en: "Regular (EN)",
    c_row_hsa: "HSA (150 Qs)",
    c_row_vact: "V-ACT (120 Qs)",
    c_btn_releases: "Download on GitHub Releases",
    fig_c1_cap: "Pick the prompt file for Azota or OLM.",

    c_s2_title: "Run P1 → P2 → P3",
    c_s2_init: "Load:",
    c_s2_init_d: "Attach the prompt file in a new chat and say \"Load this template for me\".",
    c_s2_p1: "Attach your source exam (photo, PDF, Word) to scan and count questions.",
    c_s2_p2: "Format questions, choices, and answer keys to match platform rules.",
    c_s2_p3: "Write worked solutions and export <code>.docx</code>.",
    c_s2_tip: "<strong>Tip:</strong> Paused midway? Send <code>P1.2</code>, <code>P2.2</code>, or <code>P3.2</code>. Use an AI with Python Code Sandbox for clean OMML equations.",
    fig_c2_cap: "Send P1, P2, and P3 in order to get the Word file.",

    c_s3_title: "Upload to Azota or OLM",
    c_s3_desc: "Download <code>.docx</code> and import it directly into your online exam platform.",
    fig_c3_cap: "3 clean steps from source exam to online class.",

    faq_1_q: "Does TestMation invent new questions?",
    faq_1_a: "No. It only converts existing exams into platform-ready formats with answers and solutions.",
    faq_2_q: "Do plugin updates erase templates or settings?",
    faq_2_a: "No. All settings, templates, and themes live in <code>~/.testmation/</code>, shared by Claude Code and Antigravity.",
    faq_3_q: "How do I keep edits made directly in Word?",
    faq_3_a: "Say \"sync it\" or click <strong>Sync</strong> in Dashboard to update <code>.md</code> from your edited <code>.docx</code>.",
    faq_4_q: "Where do I change Word fonts and margins?",
    faq_4_a: "Say \"change the font of my exams to Times New Roman\" — <code>tm-template</code> updates <code>reference.docx</code>.",
    faq_5_q: "Does Testywhere need internet or an app?",
    faq_5_a: "No. Everything lives in one <code>.html</code> file that opens offline in any mobile or desktop browser.",

    next_from_guide_t: "Need the skill directory?",
    next_from_guide_d: "Browse all 11 skills and Dashboard previews on Features.",

    support_eyebrow: "Support TestMation",
    support_heading: "Keep TestMation free.",
    support_lead: "Every contribution helps maintain Azota/OLM templates, build new features, and keep the project open for teachers.",
    support_star_btn: "Star on GitHub",
    donate_qr_cap: "Scan the QR code to support TestMation — thank you!",
    donate_download: "Download QR",
    support_why_title: "What your support enables",
    support_voluntary: "100% optional",
    support_why_lead: "TestMation is free and open source under GNU AGPLv3. Buying a coffee helps keep development active:",
    support_w1: "<strong>Template upkeep:</strong> stay aligned with Azota, OLM, HSA, and V-ACT updates.",
    support_w2: "<strong>Broader support:</strong> add more AI coding agents plus macOS/Linux support.",
    support_w3: "<strong>Better tools:</strong> expand Testywhere themes and polish the local Dashboard.",
    support_free_title: "Free ways to help",
    support_f1_t: "Star the repo",
    support_f1_d: "Give TestMation a Star on GitHub so more teachers can find it.",
    support_f2_t: "Share it",
    support_f2_d: "Recommend it to colleagues building online exams.",
    support_f3_t: "Feedback & bugs",
    support_f3_d: "Open a GitHub Issue or send an email if you spot a problem.",
    support_contact_title: "Connect & Contact",
    next_from_support_t: "Thank you for your support!",
    next_from_support_d: "Head to the Guide page to create your first exam.",

    footer_tagline: "Convert existing exams to Azota/OLM Word files and offline Testywhere pages.",
    footer_nav_h: "Pages",
    footer_res_h: "Resources",
    footer_plugin_doc: "Plugin Docs",
    footer_lic_h: "License",
    footer_contact_h: "Contact",
    footer_note: "Open Source · Windows 10/11",
    btn_close: "Close",
  };

  const VI_EXTRA = {
    donate_qr_cap: "Quét mã QR để ủng hộ TestMation — cảm ơn bạn!",
    gal_cap_projects: "Theo dõi mọi dự án đề, trạng thái Sync Word và các mục cần kiểm lại.",
    gal_cap_project: "Chạy Sync, Build .docx, Check, đổi nền tảng, xem trước trang và Testywhere ngay trên một màn hình.",
    gal_cap_prompts: "Chạy câu lệnh TestMation trực tiếp qua Antigravity CLI hoặc Claude Code CLI và xem kết quả trực tiếp.",
    gal_cap_studio: "Chỉnh màu nền sáng/tối, kiểm độ tương phản, mô phỏng điện thoại/máy tính và đóng gói file .zip.",
  };

  const VI_CACHE = new Map(Object.entries(VI_EXTRA));
  let currentLang = "vi";

  try {
    const saved = localStorage.getItem(STORAGE_KEY);
    if (saved === "vi" || saved === "en") currentLang = saved;
  } catch (e) { /* storage blocked */ }

  function captureVietnameseDefaults() {
    document.querySelectorAll("[data-i18n]").forEach((el) => {
      const key = el.dataset.i18n;
      if (!VI_CACHE.has(key)) VI_CACHE.set(key, el.innerHTML);
    });
    document.querySelectorAll("[data-i18n-placeholder]").forEach((el) => {
      const key = el.dataset.i18nPlaceholder;
      if (!VI_CACHE.has(key)) VI_CACHE.set(key, el.getAttribute("placeholder") || "");
    });
    document.querySelectorAll("[data-i18n-aria]").forEach((el) => {
      const key = el.dataset.i18nAria;
      if (!VI_CACHE.has(key)) VI_CACHE.set(key, el.getAttribute("aria-label") || "");
    });
    document.querySelectorAll("[data-i18n-title]").forEach((el) => {
      const key = el.dataset.i18nTitle;
      if (!VI_CACHE.has(key)) VI_CACHE.set(key, el.getAttribute("title") || "");
    });
    const titleKey = document.documentElement.dataset.pageTitleKey || "page_title_intro";
    VI_CACHE.set(titleKey, document.title);
  }

  function lookup(key, lang = currentLang) {
    if (lang === "en" && Object.prototype.hasOwnProperty.call(EN, key)) {
      return EN[key];
    }
    return VI_CACHE.get(key) || EN[key] || key;
  }

  function applyLanguage(lang) {
    currentLang = lang === "en" ? "en" : "vi";
    try { localStorage.setItem(STORAGE_KEY, currentLang); } catch (e) { /* ignore */ }
    document.documentElement.lang = currentLang;
    const titleKey = document.documentElement.dataset.pageTitleKey || "page_title_intro";
    document.title = lookup(titleKey);

    document.querySelectorAll("[data-i18n]").forEach((el) => {
      el.innerHTML = lookup(el.dataset.i18n);
    });
    document.querySelectorAll("[data-i18n-placeholder]").forEach((el) => {
      el.setAttribute("placeholder", lookup(el.dataset.i18nPlaceholder));
    });
    document.querySelectorAll("[data-i18n-aria]").forEach((el) => {
      el.setAttribute("aria-label", lookup(el.dataset.i18nAria));
    });
    document.querySelectorAll("[data-i18n-title]").forEach((el) => {
      el.setAttribute("title", lookup(el.dataset.i18nTitle));
    });

    document.querySelectorAll("[data-localized-src]").forEach((img) => {
      const next = currentLang === "en" ? img.dataset.imgEn : img.dataset.imgVi;
      if (next && img.getAttribute("src") !== next) img.setAttribute("src", next);
    });

    const langLabel = document.getElementById("lang-label");
    const langBtn = document.getElementById("btn-lang-toggle");
    if (langLabel) langLabel.textContent = currentLang === "vi" ? "EN" : "VI";
    if (langBtn) {
      const hint = currentLang === "vi" ? "Switch to English" : "Chuyển sang Tiếng Việt";
      langBtn.setAttribute("title", hint);
      langBtn.setAttribute("aria-label", hint);
    }
  }

  window.tmSiteI18n = {
    init() {
      captureVietnameseDefaults();
      applyLanguage(currentLang);
    },
    getLang() { return currentLang; },
    toggle() { applyLanguage(currentLang === "vi" ? "en" : "vi"); return currentLang; },
    t: lookup,
  };
})();
