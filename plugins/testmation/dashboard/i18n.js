"use strict";

// Dashboard language (Vietnamese / English).
//
// Vietnamese is the source language: index.html and app.js are written in Vietnamese, and EN below
// maps each Vietnamese text to its English version. app.js passes its texts through t(); the
// static page is translated here, from the texts and attributes it was served with. The choice is
// the dashboard's own (localStorage), separate from the plugin's `language` setting, which only
// decides the language of the CLI messages.
(function () {
  const STORAGE_KEY = "tm-dashboard-lang";
  const LANGS = ["vi", "en"];
  const ATTRIBUTES = ["title", "placeholder", "aria-label"];

  // One entry per line, "Vietnamese": "English". {name} marks a value the caller fills in.
  // dev-tests/tests/test_dashboard_i18n.py reads this object line by line and checks that every
  // text of index.html and every t() text of app.js has an entry here, and that none is unused.
  const EN = {
    // --- Sidebar ---
    "Chuyển tới nội dung chính": "Skip to main content",
    "Điều hướng chính": "Main navigation",
    "Ẩn hoặc hiện thanh điều hướng": "Show or hide the navigation bar",
    "Ẩn / hiện thanh điều hướng": "Show / hide navigation",
    "Mở bảng lệnh nhanh (Ctrl+K)": "Open the command palette (Ctrl+K)",
    "Tìm nhanh...": "Quick search...",
    "Các khu vực quản lý": "Dashboard sections",
    "Đề theo mẫu": "Template exams",
    "Dự án đề cương": "Exam projects",
    "Chạy câu lệnh AI": "Run AI prompt",
    "Mẫu & Word": "Templates & Word",
    "Hệ thống": "System",
    "Thiết lập": "Settings",
    "Nền tảng": "Platform",
    "Mẫu đang dùng": "Active template",
    "Bấm để đổi mẫu đang dùng": "Click to change the active template",
    "Đồng bộ trực tiếp": "Live sync",
    "Đang nối": "Connecting",
    "Trực tuyến": "Online",
    "Mất kết nối": "Disconnected",
    "Đổi giao diện Sáng hoặc Tối": "Switch between light and dark mode",
    "Đổi Sáng / Tối": "Light / Dark",
    "Làm mới dữ liệu": "Refresh data",
    "Làm mới": "Refresh",
    "Tắt máy chủ bảng điều khiển": "Shut down the Dashboard server",
    "Tắt bảng điều khiển": "Shut down Dashboard",
    "Tắt": "Quit",
    "Tắt máy chủ bảng điều khiển TestMation ngay bây giờ?": "Shut down the TestMation Dashboard server now?",
    "Đã tắt bảng điều khiển TestMation. Bạn có thể đóng tab này.": "TestMation Dashboard is shut down. You can close this tab.",

    // --- Command palette ---
    "Bảng lệnh nhanh": "Command palette",
    "Đóng bảng lệnh nhanh": "Close the command palette",
    "Tìm dự án hoặc lệnh": "Search projects or commands",
    "Nhập tên dự án, tab hoặc lệnh...": "Type a project, tab or command...",
    "Mở tab Dự án đề cương": "Go to Exam projects",
    "Về trang chủ": "Go to the home page",
    "Bảng điều khiển vừa được cập nhật.": "The dashboard was updated.",
    "Máy chủ đang chạy bản cũ nên vài chức năng mới sẽ báo lỗi. Bấm Khởi động lại để tải bản mới.": "The server still runs the old version, so some new features will fail. Click Restart to load the new version.",
    "Khởi động lại": "Restart",
    "Đang khởi động lại...": "Restarting...",
    "Đã tắt máy chủ cũ. Hãy mở lại TestMationDashboard.exe.": "The old server was stopped. Please reopen TestMationDashboard.exe.",
    "Không khởi động lại được máy chủ: {error}": "Could not restart the server: {error}",
    "/tm-tex-img vẽ hình bằng TikZ/PGFPlots": "/tm-tex-img draw a figure with TikZ/PGFPlots",
    "/tm-plot vẽ biểu đồ Matplotlib từ số liệu": "/tm-plot draw a Matplotlib chart from data",
    "/tm-animate làm ảnh động GIF minh hoạ": "/tm-animate make a GIF animation",
    " (lưu vào thư mục dự án \"{project}\")": " (save in the project folder \"{project}\")",
    ", sau đó ": ", then ",
    "/tm-create chuyển các file nguồn trong raw/ của dự án \"{project}\" thành đề hoàn chỉnh": "/tm-create turn the source files in raw/ of the project \"{project}\" into a finished exam",
    "/tm-create chuyển các file nguồn trong raw/ thành đề hoàn chỉnh": "/tm-create turn the source files in raw/ into a finished exam",
    "vẽ lại hình hình học, sơ đồ và đồ thị hàm số bằng TikZ/PGFPlots (/tm-tex-img)": "redraw geometry figures, diagrams and function graphs with TikZ/PGFPlots (/tm-tex-img)",
    "vẽ biểu đồ từ bảng số liệu bằng Matplotlib (/tm-plot)": "draw charts from data tables with Matplotlib (/tm-plot)",
    "làm ảnh động GIF minh hoạ lời giải ở những câu cần thấy chuyển động (/tm-animate)": "make GIF animations for the solutions of questions where motion helps (/tm-animate)",
    "Hỗ trợ PDF, DOCX, PNG, JPG, WEBP, không giới hạn dung lượng": "PDF, DOCX, PNG, JPG, WEBP, any size",
    "Hoặc dán đường dẫn file trên máy (mỗi dòng một file)": "Or paste file paths on this computer (one per line)",
    "Thêm vào raw/": "Add to raw/",
    "Hãy dán ít nhất một đường dẫn file.": "Paste at least one file path.",
    "Đã thêm raw/{name}": "Added raw/{name}",
    "không tìm thấy file": "file not found",
    "chỉ nhận PDF, DOCX, PNG, JPG, WEBP": "only PDF, DOCX, PNG, JPG, WEBP",
    "file đã nằm trong raw/": "the file is already in raw/",
    "không đọc được file": "the file could not be read",
    "Thiết lập Testywhere": "Testywhere settings",
    "Trang thi không cần mạng: có tạo trang hay không, giao diện, ngôn ngữ và đề con ngẫu nhiên.": "The offline test page: whether to make it, its theme, its language and random sub-exams.",
    "Mở tab Thiết lập Testywhere": "Open the Testywhere settings tab",
    "Ngôn ngữ": "Language",
    "Thư mục dự án": "Projects folder",
    "Gom file nguồn": "Source merging",
    "Nền tảng làm thêm": "Extra platforms",
    "File Word mẫu": "Word reference file",
    "Kiểu đánh dấu đáp án Azota": "Azota answer marking",
    "Câu hỏi tương đương": "Equivalent questions",
    "Dòng dịch trong lời giải": "Translation line in solutions",
    "Hình cho lời giải": "Solution figures",
    "Hình động": "Animations",
    "Ảnh minh hoạ từ web": "Web illustrations",
    "Ảnh do AI tạo": "AI-made images",
    "File .md nhúng ảnh": ".md with embedded images",
    "Tạo trang Testywhere": "Make a Testywhere page",
    "Giao diện của trang": "Page theme",
    "Ngôn ngữ của trang": "Page language",
    "Đề con ngẫu nhiên": "Random sub-exam",
    "Trạng thái đề": "Exam status",
    "Đầu ra & File Word": "Outputs & Word file",
    "Antigravity CLI bị chặn chạy lệnh ở chế độ quyền này. Chọn Chế độ quyền \"auto\" rồi chạy lại.": "Antigravity CLI may not run commands in this permission mode. Choose the \"auto\" permission mode and run it again.",
    "Mở trang Chạy câu lệnh AI": "Go to Run AI prompt",
    "Mở tab Thiết lập (tm_settings.json)": "Go to Settings (tm_settings.json)",
    "Mở trang Mẫu & File Word": "Go to Templates & Word",
    "Mở Giao diện Testywhere": "Go to Testywhere Theme Studio",
    "Mở tab Kiểm tra hệ thống": "Go to System check",
    "Đổi giao diện Sáng / Tối": "Switch Light / Dark mode",
    "Đổi ngôn ngữ bảng điều khiển (Tiếng Việt / English)": "Switch Dashboard language (Tiếng Việt / English)",
    "Giao diện": "Appearance",
    "Kiểm tra tất cả mẫu nền tảng": "Check all platform templates",
    "Lệnh": "Command",
    "Làm mới toàn bộ dữ liệu": "Refresh all data",
    "Mở dự án: {name}": "Open project: {name}",
    "Dự án": "Project",
    "Không tìm thấy lệnh phù hợp.": "No matching command.",

    // --- Projects list ---
    "Điều khiển tập trung các lệnh Sync, Build, Check, Convert, xem trước và Testywhere.": "Run Sync, Build, Check, Convert, Preview and Testywhere from one place.",
    "Tạo dự án mới": "New project",
    "Tổng quan trạng thái": "Status overview",
    "Tổng dự án": "Projects",
    "Thư mục: {name}": "Folder: {name}",
    "Chưa chọn": "Not chosen",
    "Thư mục dự án:": "Projects folder:",
    "Chưa tồn tại": "Does not exist yet",
    "Về ~/Documents/TestMation": "Back to ~/Documents/TestMation",
    "Đổi thư mục": "Change folder",
    "Đường dẫn projects_root mới": "New projects_root path",
    "Áp dụng": "Apply",
    "Hủy": "Cancel",
    "Tìm dự án đề cương": "Search exam projects",
    "Tìm tên dự án, môn học, kỳ thi...": "Search by project name, subject, exam...",
    "Lọc dự án": "Filter projects",
    "Tất cả": "All",
    "Word chưa Sync": "Word not synced",
    "Có [???]": "Has [???]",
    "Chế độ hiển thị": "View mode",
    "Xem dạng lưới": "Grid view",
    "Lưới": "Grid",
    "Xem dạng bảng": "Table view",
    "Bảng": "Table",
    "Trạng thái đồng bộ": "Sync status",
    "Bộ đề": "Exams",
    "{media} hình · {html} HTML": "{media} media · {html} HTML",
    "Không tìm thấy dự án nào": "No projects found",
    "Tạo dự án đề cương mới hoặc đổi bộ lọc / thư mục projects_root.": "Create a new exam project, or change the filter / the projects_root folder.",
    "Các file của dự án": "Project files",
    "Đề gốc": "Original exam",
    "Dự án hoàn chỉnh": "Complete projects",
    "Có đủ đề gốc và đề Word": "Both the original and the Word exam are there",
    "Dự án bị lỗi": "Projects with problems",
    "Không có dự án nào bị lỗi": "No project has a problem",
    "{count} chỗ [???]": "{count} [???] mark(s)",
    "thiếu {count} hình": "{count} image(s) missing",
    "Word sửa chưa Sync": "Word edits not synced",
    "Đề Word": "Word exam",
    "Đề Markdown": "Markdown exam",
    "Markdown Nhúng": "Embedded Markdown",
    "Tổng quan": "Overview",
    "Giao diện Testywhere": "Testywhere themes",
    "Hình ảnh / HTML": "Media / HTML",
    "Hình ảnh & Testywhere": "Media & Testywhere",
    "Sao chép câu lệnh": "Copy prompt",
    "Sao chép": "Copy",
    "Mô hình": "Model",
    "Công cụ AI": "AI Tools",
    "Đổi tên": "Rename",
    "Đổi tên…": "Rename…",
    "Đổi tên thư mục dự án": "Rename the project folder",
    "Tên mới cho dự án \"{name}\":": "New name for project \"{name}\":",
    "Tên không hợp lệ: không dùng các ký tự \\ / : * ? \" < > | và không kết thúc bằng dấu chấm.": "Invalid name: do not use the characters \\ / : * ? \" < > | and do not end with a dot.",
    "Đã có dự án tên \"{name}\".": "A project named \"{name}\" already exists.",
    "Không đổi tên được vì có file trong dự án đang mở (ví dụ file Word). Đóng file rồi thử lại.": "Cannot rename: a file of the project is open (a Word file, for example). Close it and try again.",
    "Dự án đang chạy một lệnh. Chờ lệnh xong rồi thử lại.": "A command is running on this project. Wait for it to finish and try again.",
    "Đã đổi tên dự án thành \"{name}\".": "Project renamed to \"{name}\".",
    "Các file": "Files",
    "Các file của đề đang chọn": "Files of the selected exam",
    "Mở {name}": "Open {name}",
    "Mở tệp": "Open file",
    "Mở thư mục chứa {name}": "Open the folder of {name}",
    "{count} file trong raw/": "{count} files in raw/",
    "Hình ảnh": "Images",
    "{count} ảnh trong media/": "{count} image(s) in media/",
    "Đề {platform}": "{platform} exam",
    "{count} câu": "{count} question(s)",
    "{count} bộ đề": "{count} exam set(s)",
    "{count} file nguồn": "{count} source file(s)",
    "Markdown có ảnh nhúng sẵn (base64)": "Markdown with its images embedded (base64)",
    "{count} file .md": "{count} .md file(s)",
    "{count} file nguồn trong raw/": "{count} source file(s) in raw/",
    "File Word có chỗ sửa chưa Sync về .md": "The Word file has edits not yet synced to the .md",
    "File .docx đã dựng": ".docx file built",
    "{count} trang HTML": "{count} HTML page(s)",
    "Đã đồng bộ": "Synced",
    "Word có sửa — Cần Sync": "Word edited — needs Sync",
    "MD mới hơn": "MD is newer",
    "Trang Testywhere mới nhất": "Testywhere page up to date",
    "MD mới hơn trang Testywhere": "MD newer than the Testywhere page",
    "Chưa làm trang Testywhere": "No Testywhere page yet",
    "Chưa dựng .docx": ".docx not built yet",

    // --- New project, project menu & project settings ---
    "Tạo dự án đề cương mới": "New exam project",
    "Tên thư mục dự án (cho phép tiếng Việt & khoảng trắng)": "Project folder name (Vietnamese letters & spaces allowed)",
    "vd: Toan_12_GiuaKy1": "e.g. Math_12_Midterm1",
    "Mẫu nền tảng": "Platform template",
    "(Dùng mẫu đang chọn ở Thiết lập)": "(Use the template chosen in Settings)",
    "Tạo dự án": "Create project",
    "Hãy nhập tên dự án.": "Enter a project name.",
    "Đã tạo dự án.": "Project created.",
    "Thao tác với dự án": "Project actions",
    "Mở dự án": "Open project",
    "Thiết lập dự án…": "Project settings…",
    "Thiết lập dự án": "Project settings",
    "Đóng hộp thoại": "Close dialog",
    "Mẫu đề": "Exam template",
    "Bộ đề chính": "Main exam",
    "chưa Build lần nào": "never built",
    "Đầu ra": "Output",
    "File Word .docx": "Word .docx file",
    "File Word mẫu dùng khi Build .docx": "Word template used by Build .docx",
    "Mặc định (có sẵn trong plugin)": "Default (built into the plugin)",
    "{name} (chưa nạp)": "{name} (not loaded)",
    "Nền tảng, mẫu và bộ đề chính do Convert và Build ghi lại, nên chỉ hiện để xem. Thêm file Word mẫu ở trang Mẫu & Word.": "Convert and Build record the platform, template and main exam, so they are shown read-only. Add Word templates on the Templates & Word page.",
    "Lưu thiết lập": "Save settings",
    "Đã lưu thiết lập dự án \"{name}\".": "Saved the settings of project \"{name}\".",
    "Xóa dự án \"{name}\"?\n\nCả thư mục (đề .md, .docx, raw/, media/, trang Testywhere...) sẽ được chuyển vào Thùng rác của Windows. Có thể khôi phục từ Thùng rác.": "Delete project \"{name}\"?\n\nThe whole folder (.md exams, .docx, raw/, media/, Testywhere pages...) goes to the Windows Recycle Bin. You can restore it from there.",

    // --- Project detail ---
    "Danh sách dự án": "All projects",
    "Mở thư mục": "Open folder",
    "Mở Word": "Open in Word",
    "Chuyển cả thư mục dự án vào Thùng rác": "Move the whole project folder to the Recycle Bin",
    "Xóa dự án": "Delete project",
    "Chưa có file .docx cho bộ đề này.": "This exam has no .docx file yet.",
    "Phát hiện chỉnh sửa trong Word chưa đồng bộ.": "Word edits that are not synced yet were found.",
    "Các lệnh Build / Convert / Testywhere sẽ dừng (mã 7) cho tới khi bạn chạy Sync.": "Build / Convert / Testywhere will stop (code 7) until you run Sync.",
    "Chạy Sync ngay": "Run Sync now",
    "Chọn bộ đề": "Choose an exam",
    "Chưa có file .md đề nào trong dự án.": "This project has no .md exam yet.",
    "Chưa có đề": "No exam yet",
    "{questions} câu · {lines} dòng · {unknown} mục [???] · {size}": "{questions} questions · {lines} lines · {unknown} [???] marks · {size}",
    "Đề Word theo mẫu": "Template Word exam",
    "Dựng bản xem trước": "Build preview",
    "Trang Testywhere": "Testywhere page",
    "làm bài trên trình duyệt": "take the exam in a browser",
    "Chọn giao diện Testywhere": "Choose a Testywhere theme",
    "Tạo Testywhere": "Create Testywhere",
    "Dự án chưa có file đề .md.": "The project has no .md exam file yet.",
    "Cần chạy Build .docx trước khi dựng bản xem trước.": "Run Build .docx before building the preview.",
    "Chi tiết dự án": "Project details",
    "Báo cáo (report.md)": "Report (report.md)",
    "Xem trước": "Preview pages",
    "Nguồn .md": ".md source",
    "Tài liệu nguồn (raw/)": "Source documents (raw/)",
    "Kéo thả PDF, Word, ảnh vào đây hoặc": "Drop PDF, Word or image files here, or",
    "Chọn file từ máy": "Choose files",
    "Chưa có file nguồn trong raw/.": "No source files in raw/ yet.",
    "Đã tải lên raw/{name}": "Uploaded raw/{name}",
    "Tạo câu lệnh cho AI": "AI agent bridge (Copy Prompt)",
    "Tạo nhanh câu lệnh chuẩn kèm đường dẫn dự án để dán vào Antigravity hoặc Claude Code.": "Build a ready-made prompt with the project path, to paste into Antigravity or Claude Code.",
    "Chọn mẫu câu lệnh AI": "Choose an AI prompt preset",
    "Chuyển đổi đề từ file nguồn trong raw/": "Convert the exam from the source files in raw/",
    "Sửa một câu cụ thể trong đề": "Fix a specific question",
    "Rà soát và xử lý tất cả chỗ [???]": "Review and resolve every [???]",
    "Vẽ lại hình minh họa bằng TikZ (tm-tex-img)": "Redraw a figure with TikZ (tm-tex-img)",
    "Ghi chú thêm cho AI": "Extra notes for the AI",
    "Ví dụ: Câu 12 — kiểm tra lại đáp án và lời giải": "Example: Question 12 — recheck the answer and the solution",
    "Câu lệnh đã tạo": "Generated prompt",
    "Chạy ngay tại đây": "Run on the Dashboard",
    "TestMation: dùng /tm-create để chuyển đổi các file nguồn trong \"{path}\" thành đề {platform}.": "TestMation: use /tm-create to convert the source files in \"{path}\" into a {platform} exam.",
    "TestMation: mở dự án \"{path}\" ({file}) và sửa theo yêu cầu sau, sau đó build + check lại: {request}": "TestMation: open project \"{path}\" ({file}), make the following change, then build + check again: {request}",
    "Sửa câu ...": "Fix question ...",
    "TestMation: kiểm tra tất cả chỗ đánh dấu [???] trong \"{path}\", đối chiếu lại đề gốc trong raw/ rồi sửa và build lại.": "TestMation: check every [???] mark in \"{path}\", compare it with the source exam in raw/, then fix it and build again.",
    "TestMation: dùng /tm-tex-img vẽ hình cho dự án \"{path}\" (lưu vào media/ rồi cập nhật .md và build lại): {request}": "TestMation: use /tm-tex-img to draw a figure for project \"{path}\" (save it in media/, then update the .md and build again): {request}",
    "Mô tả hình cần vẽ...": "Describe the figure to draw...",
    "Báo cáo lần chạy gần nhất (report.md)": "Report of the latest run (report.md)",
    "Chế độ xem báo cáo": "Report view mode",
    "Định dạng": "Formatted",
    "Mã thô": "Raw",
    "(Chưa có file report.md)": "(No report.md yet)",
    "Chưa có file report.md.": "No report.md yet.",
    "Ảnh xem trước từng trang": "Page previews",
    "Trang trước": "Previous page",
    "Trang sau": "Next page",
    "Thu phóng trang": "Page zoom",
    "Vừa khung": "Fit",
    "Chưa có ảnh xem trước. Bấm \"Dựng bản xem trước\" ở thanh công cụ phía trên.": "No preview images yet. Click \"Build preview\" in the toolbar above.",
    "Trang {n}": "Page {n}",
    "Xem trước trang {n}": "Preview of page {n}",
    "Trang Testywhere đã dựng (testywhere/)": "Built Testywhere pages (testywhere/)",
    "Mở làm thử": "Open and try",
    "Xuất lại .md": "Export back to .md",
    "Chưa có trang Testywhere. Chọn giao diện rồi bấm \"Tạo Testywhere\".": "No Testywhere page yet. Pick a theme, then click \"Create Testywhere\".",
    "Thư viện hình ảnh & mã nguồn (media/)": "Images & source code (media/)",
    "Thư mục media/ đang trống.": "The media/ folder is empty.",
    "Mã nguồn": "Source code",
    "Tìm trong file Markdown": "Search the Markdown file",
    "Tìm trong file .md...": "Search the .md file...",
    "Chỉ hiện [???]": "Only [???]",
    "Chỉ hiện [???] ({count})": "Only [???] ({count})",
    "Chưa có file .md.": "No .md file yet.",
    "Không có dòng nào khớp bộ lọc hiện tại.": "No lines match the current filter.",

    // --- AI prompt runner ---
    "Chạy trực tiếp câu lệnh TestMation bằng Antigravity CLI hoặc Claude Code CLI đã cài trên máy, không cần khóa API riêng.": "Run TestMation prompts directly with the Antigravity CLI or Claude Code CLI installed on this computer, no separate API key needed.",
    "Chọn trợ lý AI": "Choose an AI agent",
    "Quét lại CLI": "Rescan CLIs",
    "Ngữ cảnh dự án": "Project context",
    "Toàn cục (projects_root)": "Global (projects_root)",
    "Chế độ quyền": "Permission mode",
    "Mức suy luận": "Reasoning effort",
    "Mặc định": "Default",
    "Thấp (nhanh)": "Low (fast)",
    "Trung bình": "Medium",
    "Cao (kỹ)": "High (thorough)",
    "Rất cao (XHigh)": "Very high (XHigh)",
    "Mặc định của {name}": "{name} default",
    "Soạn yêu cầu": "Write a request",
    "Chèn nhanh skill TestMation": "Insert a TestMation skill",
    "Đang nối tiếp hội thoại:": "Continuing conversation:",
    "Hội thoại mới": "New conversation",
    "Câu lệnh gửi cho AI": "Prompt sent to the AI",
    "Nhập yêu cầu cho TestMation (vd: /tm-create chuyển đề trong raw/, hoặc sửa câu 12, vẽ hình TikZ...). Kéo thả, dán ảnh hoặc bấm Đính kèm tệp. Nhấn Ctrl+Enter để chạy.": "Type a request for TestMation (e.g. /tm-create convert the exam in raw/, fix question 12, draw a TikZ figure...). Drag & drop, paste images or click Attach files. Press Ctrl+Enter to run it.",
    "Tệp đính kèm": "Attached files",
    "Đính kèm tệp": "Attach files",
    "Đính kèm PDF, Word, ảnh hoặc tệp dữ liệu": "Attach PDF, Word, images or data files",
    "Gỡ tệp đính kèm": "Remove attachment",
    "Đã đính kèm {n} tệp.": "Attached {n} file(s).",
    "Không đính kèm được \"{name}\": {error}": "Could not attach \"{name}\": {error}",
    "Phím tắt:": "Shortcut:",
    "để chạy ngay": "to run now",
    "Dừng ngay": "Stop now",
    "Chạy câu lệnh": "Run prompt",
    "Phản hồi trực tiếp": "Live response",
    "Sẵn sàng": "Ready",
    "Chế độ xem phản hồi": "Response view mode",
    "Nhập câu lệnh phía trên rồi bấm": "Type a prompt above and click",
    "để theo dõi AI thực thi theo thời gian thực.": "to watch the AI work in real time.",
    "Câu lệnh gần đây": "Recent prompt history",
    "Xoá toàn bộ lịch sử câu lệnh": "Delete the whole prompt history",
    "Xoá lịch sử": "Clear history",
    "Tải lại lịch sử": "Reload history",
    "Chưa chạy câu lệnh nào.": "No prompt runs yet.",
    "/tm-doc-scan quét file nguồn trong raw/ của dự án \"{project}\", trích xuất chữ và cắt hình.": "/tm-doc-scan scan the source files in raw/ of project \"{project}\", extract the text and crop the figures.",
    "/tm-doc-scan quét file PDF/ảnh nguồn, trích xuất văn bản và cắt hình.": "/tm-doc-scan scan the source PDF/image files, extract the text and crop the figures.",
    "/tm-testywhere tạo trang thi offline Testywhere cho dự án \"{project}\".": "/tm-testywhere build an offline Testywhere exam page for project \"{project}\".",
    "/tm-testywhere tạo trang thi offline Testywhere cho đề hiện tại.": "/tm-testywhere build an offline Testywhere exam page for the current exam.",
    "/tm-setting cho tôi xem các thiết lập hiện tại của TestMation.": "/tm-setting show me the current TestMation settings.",
    "{name} chưa cài": "{name} not installed",
    "Chạy \"{command}\" trong terminal để đăng nhập": "Run \"{command}\" in a terminal to sign in",
    "{name} · chưa đăng nhập": "{name} · signed out",
    "Đăng nhập qua {method}": "Signed in via {method}",
    "Đã đăng nhập": "Signed in",
    "{name} · đã đăng nhập": "{name} · signed in",
    "Không xác định được trạng thái đăng nhập": "Sign-in status unknown",
    "Các CLI AI đã cài đều đã đăng nhập.": "Every installed AI CLI is signed in.",
    "Chưa đăng nhập: {names}. Chạy {commands} trong terminal.": "Signed out: {names}. Run {commands} in a terminal.",
    "{name} chưa đăng nhập. Mở terminal, chạy {command}, đăng nhập xong bấm \"Quét lại CLI\".": "{name} is signed out. Open a terminal, run {command}, sign in, then click \"Rescan CLIs\".",
    "{name} chưa đăng nhập. Chạy {command} trong terminal rồi bấm \"Quét lại CLI\".": "{name} is signed out. Run {command} in a terminal, then click \"Rescan CLIs\".",
    "Đang chờ phản hồi từ AI...": "Waiting for the AI response...",
    "Đang có một câu lệnh chạy; hãy chờ hoặc bấm Dừng ngay.": "A prompt is already running; wait, or click Stop now.",
    "Hãy nhập câu lệnh trước khi chạy.": "Type a prompt before running it.",
    "Đang chạy ({agent})...": "Running ({agent})...",
    "Hoàn tất": "Done",
    "Đã dừng": "Stopped",
    "Lỗi (mã {code})": "Error (code {code})",
    "AI đã thực hiện xong câu lệnh.": "The AI finished the prompt.",
    "Đã dừng câu lệnh.": "Prompt stopped.",
    "Câu lệnh kết thúc với lỗi.": "The prompt ended with an error.",
    "Lịch sử câu lệnh đang trống.": "The prompt history is empty.",
    "Xoá {count} câu lệnh trong lịch sử? Không thể hoàn tác.": "Delete {count} prompt(s) from the history? This cannot be undone.",
    "Đã xoá {count} câu lệnh khỏi lịch sử.": "Deleted {count} prompt(s) from the history.",
    "Xem kết quả": "View result",
    "Đang dò Antigravity CLI và Claude Code CLI…": "Looking for Antigravity CLI and Claude Code CLI…",
    "Xoá câu lệnh này khỏi lịch sử": "Delete this prompt from the history",
    "Xoá câu lệnh này khỏi lịch sử? Không thể hoàn tác.\n\n{prompt}": "Delete this prompt from the history? This cannot be undone.\n\n{prompt}",
    "Đã xoá câu lệnh khỏi lịch sử.": "Deleted the prompt from the history.",
    "Tiếp tục hội thoại": "Continue conversation",
    "(Không có nội dung phản hồi)": "(No response text)",
    "Đã nạp hội thoại để hỏi tiếp.": "Conversation loaded; ask your follow-up.",

    // --- Settings ---
    "Thiết lập TestMation": "TestMation settings",
    "Đồng bộ hai chiều qua": "Two-way sync via",
    "giữa plugin và": "between the plugin and",
    "0 mục chưa lưu": "0 unsaved changes",
    "{count} mục thay đổi chưa lưu": "{count} unsaved change(s)",
    "Hoàn tác": "Undo",
    "Lưu thay đổi": "Save changes",
    "Đã lưu thiết lập.": "Settings saved.",
    "Có {count} thay đổi thiết lập chưa lưu. Đổi mẫu sẽ bỏ các thay đổi này. Tiếp tục?": "{count} setting change(s) are not saved. Switching templates discards them. Continue?",
    "Đang dùng mẫu {name}.": "Now using template {name}.",
    "Chung & Thư mục": "General & Folders",
    "Nền tảng & Mẫu": "Platform & Templates",
    "Cấu trúc đề & Lời giải": "Exam structure & Solutions",
    "Hình vẽ & Hoạt ảnh": "Figures & Animations",
    "Đang bật (true)": "On (true)",
    "Đang tắt (false)": "Off (false)",
    "Mẫu: {name}": "Template: {name}",
    "Mẫu: chưa chọn (mặc định)": "Template: none chosen (default)",
    "Lưu riêng cho từng mẫu": "Saved separately for each template",
    "File .md ({platform})": ".md file ({platform})",
    "File Word .docx (mô phỏng)": "Word .docx file (simulated)",
    "1 — Dòng Đáp án": "1 — Answer line",
    "2 — Dấu * đáp án đúng": "2 — * on the correct answer",
    "(Để trống — hỏi khi tạo đề)": "(Empty — ask when creating an exam)",
    "Phần": "Part",
    "Số câu": "Questions",
    "Xóa phần": "Remove part",
    "Thêm phần": "Add part",
    "Giá trị không hợp lệ. Chấp nhận: {accepted}": "Invalid value. Accepted: {accepted}",
    "Ngôn ngữ của thông báo": "Language of the messages",
    "Ngôn ngữ của nút bấm và thông báo trên trang Testywhere (nội dung đề giữ nguyên)": "Language of the Testywhere page's buttons and messages (the exam text stays as written)",
    "Tiếng Việt": "Vietnamese",
    "Tiếng Anh": "English",
    "Thư mục cha của các dự án đề cương": "Parent folder of the exam projects",
    "~/Documents là thư mục Documents thật của Windows, kể cả khi nằm trong OneDrive": "~/Documents is the real Windows Documents folder, even inside OneDrive",
    "Mẫu đang dùng, ghi bằng tên một mẫu đã nạp (ví dụ olm, azota)": "Active template, named after a loaded template (for example olm, azota)",
    "Để trống tới khi người dùng chọn": "Empty until the user chooses one",
    "Nền tảng làm thêm, ghi bằng mã nền tảng": "Additional platforms to export, by platform code",
    "Cách gom các file nguồn trong raw/": "How the source files in raw/ are grouped",
    "gộp mọi file trong raw/ thành một đề cương": "merge every file in raw/ into one exam",
    "mỗi file nguồn một đề": "one exam per source file",
    "Trình biên dịch TeX": "TeX compiler",
    "Tên giao diện của Testywhere": "Testywhere theme name",
    "Giao diện có giao diện con thì viết <giao diện>/<giao diện con>, ví dụ the_world/the_end": "For a theme with sub-themes write <theme>/<sub-theme>, for example the_world/the_end",
    "Số câu rút cho từng phần của đề con, ví dụ {\"1\": 12, \"2\": 4, \"3\": 6}": "Questions drawn per part for sub-exams, for example {\"1\": 12, \"2\": 4, \"3\": 6}",
    "Để trống thì dùng cả đề": "Empty: the whole exam is used",
    "Xuất thêm file .md nhúng ảnh base64": "Also export a .md file with base64-embedded images",
    "Tạo thêm trang Testywhere": "Also build a Testywhere page",
    "Đánh số câu": "Question numbering",
    "theo mặc định của nền tảng": "the platform default",
    "liên tục toàn đề": "continuous across the whole exam",
    "đặt lại theo từng phần": "restart in each part",
    "Câu chùm": "Question groups",
    "giữ nhóm câu chùm": "keep question groups",
    "tách thành câu độc lập": "split into separate questions",
    "Lời giải": "Solutions",
    "đầy đủ": "full",
    "ngắn gọn": "brief",
    "Thêm \"câu hỏi tương đương\" vào lời giải": "Add an \"equivalent question\" to each solution",
    "có": "yes",
    "không": "no",
    "Cách đánh dấu đáp án của Azota": "How Azota marks the answer",
    "dòng Đáp án: A": "a line \"Đáp án: A\"",
    "dấu * ở phương án đúng": "a * on the correct choice",
    "Dòng **Dịch:** trong lời giải câu Tiếng Anh": "A **Dịch:** (translation) line in the solution of English questions",
    "Câu tự luận có đáp số": "Essay questions with a numeric answer",
    "chuyển thành câu trả lời ngắn": "turn into short-answer questions",
    "bỏ khỏi đề, ghi vào report.md": "leave out of the exam, list in report.md",
    "Hình tĩnh cho lời giải": "Static figures for solutions",
    "Làm hình động (chỉ khi được yêu cầu)": "Create animations (only when requested)",
    "Định dạng hình động": "Animation format",
    "Tìm ảnh minh họa trên web": "Search the web for illustration images",
    "Dùng AI sinh ảnh khi không còn cách khác": "Use AI image generation when nothing else works",
    "Tác giả ghi vào thuộc tính file Word của đề mới (tổ chức hoặc cá nhân)": "Author written into the Word file properties of new exams (organisation or person)",
    "Để trống thì lấy tên trường in trên đề gốc, nếu có": "Empty: the school printed on the source exam, if any",
    "Trạng thái của đề mới": "Status of new exams",
    "bản nháp": "draft",
    "đã duyệt": "approved",
    "File Word mẫu định dạng cho đề mới": "Word style template for new exams",
    "file Word mẫu có sẵn trong plugin": "the Word template built into the plugin",
    "tên file .docx": ".docx file name",
    "file đã nạp trong template-to-test/word/": "a file loaded in template-to-test/word/",

    // --- Templates & Word ---
    "Mẫu nền tảng & File Word mẫu": "Platform templates & Word templates",
    "Quản lý bộ quy ước OLM / Azota và file": "Manage the OLM / Azota conventions and the",
    "định dạng Word.": "Word style file.",
    "Kiểm tra tất cả mẫu": "Check all templates",
    "Mẫu nền tảng đã nạp": "Loaded platform templates",
    "Tải OLM chính thức": "Get official OLM",
    "Tải Azota chính thức": "Get official Azota",
    "Đang dùng": "In use",
    "Chọn dùng": "Use",
    "Kiểm tra": "Check",
    "Gỡ": "Remove",
    "Chưa có mẫu nào được nạp. Hãy tải OLM hoặc Azota chính thức.": "No template loaded yet. Get the official OLM or Azota template.",
    "Gỡ mẫu \"{name}\"?": "Remove template \"{name}\"?",
    "Gỡ file Word mẫu \"{name}\"?": "Remove Word template \"{name}\"?",
    "Nạp mẫu từ thư mục hoặc file .zip trên máy": "Load a template from a local folder or .zip file",
    "Đường dẫn thư mục mẫu hoặc zip": "Template folder or zip path",
    "Đường dẫn thư mục mẫu hoặc file .zip": "Path of a template folder or .zip file",
    "Ghi đè": "Overwrite",
    "Nạp mẫu": "Load template",
    "Hãy nhập đường dẫn mẫu.": "Enter the template path.",
    "File Word mẫu định dạng (reference_docx)": "Word style templates (reference_docx)",
    "Quy trình chỉnh phông & cỡ chữ Word": "Changing Word fonts & sizes",
    "1. Chép mẫu mặc định ra ngoài → 2. Sửa 5 kiểu đoạn trong Microsoft Word → 3. Nạp file .docx đã sửa vào đây.": "1. Copy the default template out → 2. Edit its 5 paragraph styles in Microsoft Word → 3. Load the edited .docx here.",
    "Tên file Word mẫu mới": "New Word template name",
    "Tên mẫu mới (vd: truong_thpt)": "New template name (e.g. my_school)",
    "Chép ra (template copy)": "Copy out (template copy)",
    "Hãy nhập tên file Word mẫu mới.": "Enter a name for the new Word template.",
    "Đường dẫn file docx đã sửa": "Path of the edited docx file",
    "Đường dẫn tới file .docx đã chỉnh sửa": "Path to the edited .docx file",
    "Nạp file Word": "Load Word file",
    "Hãy nhập đường dẫn file .docx.": "Enter the path of the .docx file.",

    // --- Theme Studio ---
    "Chỉnh màu nền sáng/tối, xem ngay chữ có đủ rõ trên nền không, rồi đóng gói thành file": "Tune the light and dark colours, see at once whether text is clear enough on its background, then package the theme into a",
    "Giao diện hiện có": "Installed themes",
    "Nạp giao diện .zip": "Load theme .zip",
    "Hoặc kéo file .zip của giao diện thả vào khung này. Giao diện được kiểm tra trước khi cài.": "Or drop a theme .zip file on this box. The theme is checked before it is installed.",
    "Chỉ nhận file .zip của giao diện.": "Only a theme .zip file is accepted.",
    "Đã có giao diện \"{name}\". Thay bằng bản trong file {file}?": "Theme \"{name}\" already exists. Replace it with the one in {file}?",
    "({count} cảnh báo)": "({count} warning(s))",
    "Đã thay giao diện \"{name}\"{note}.": "Replaced theme \"{name}\"{note}.",
    "Đã cài giao diện \"{name}\"{note}.": "Installed theme \"{name}\"{note}.",
    "Có sẵn": "Built-in",
    "Giao diện tự tạo": "User theme",
    "Nền tối: {answer}": "Dark mode: {answer}",
    "Có": "Yes",
    "Không": "No",
    "{count} giao diện con": "{count} sub-themes",
    "Giao diện con:": "Sub-theme:",
    "Giao diện con của {title}": "Sub-themes of {title}",
    "Chọn": "Use",
    "Tùy chỉnh": "Customize",
    "Kiểm": "Check",
    "Gỡ giao diện \"{name}\"?": "Remove theme \"{name}\"?",
    "Trình chỉnh màu & thông tin giao diện": "Colors & theme details",
    "Nạp từ:": "Start from:",
    "Mã giao diện (a-z, 0-9, _, -)": "Theme ID (a-z, 0-9, _, -)",
    "vd: xanh-la-toi": "e.g. dark-green",
    "Tên hiển thị": "Display name",
    "Xanh Ngọc Học Thuật": "Academic Teal",
    "Tác giả": "Author",
    "Tên tác giả": "Author name",
    "Mô tả ngắn": "Short description",
    "Giao diện tùy chỉnh": "Custom theme",
    "(Tùy chỉnh)": "(Custom)",
    "Chế độ màu đang chỉnh": "Color scheme being edited",
    "Nền sáng": "Light",
    "Nền tối": "Dark",
    "Hỗ trợ nền tối": "Supports dark mode",
    "Bề mặt & Văn bản": "Surfaces & Text",
    "Thương hiệu & Tương tác": "Brand & Interaction",
    "Trạng thái Đúng / Sai / Phần": "Correct / Wrong / Partial states",
    "Màu {key}": "Color {key}",
    "Mã hex {key}": "Hex code {key}",
    "Chọn làm giao diện mặc định sau khi cài": "Make it the default theme after installing",
    "Đóng gói & Cài đặt": "Package & Install",
    "Hãy nhập mã giao diện (chữ thường, số, _, -).": "Enter a theme ID (lowercase letters, digits, _, -).",
    "Đã đóng gói và cài đặt \"{name}\" thành công.": "Packaged and installed \"{name}\".",
    "Mô phỏng trực tiếp": "Live preview",
    "Khung thiết bị mô phỏng": "Preview device frame",
    "Khung máy tính": "Desktop frame",
    "Máy tính": "Desktop",
    "Khung điện thoại 375px": "375px phone frame",
    "Dễ đọc": "Easy to read",
    "Khó đọc": "Hard to read",
    "Độ tương phản {ratio}:1. Từ 4.5:1 trở lên là chữ đủ rõ trên nền (chuẩn WCAG AA).": "Contrast {ratio}:1. From 4.5:1 up, text is clear enough on its background (the WCAG AA standard).",
    "Chữ / Nền": "Text / Background",
    "Nút chính": "Main button",
    "PHẦN 1: TRẮC NGHIỆM NHIỀU LỰA CHỌN": "PART 1: MULTIPLE CHOICE",
    "Đề thi thử Toán 12 — Học kỳ 1": "Math 12 Practice Exam — Semester 1",
    "Câu 1.": "Question 1.",
    "Giá trị lớn nhất của hàm số y = -x² + 4x + 1 trên đoạn [0; 3] bằng": "The maximum value of y = -x² + 4x + 1 on [0; 3] is",
    "5 (Đang chọn)": "5 (selected)",
    "5 (Đáp án đúng)": "5 (correct answer)",
    "4 (Phương án sai)": "4 (wrong choice)",
    "Nộp bài": "Submit",
    "Xem lời giải": "View solution",

    // --- System & command log ---
    "Kiểm tra hệ thống & Môi trường": "System & environment check",
    "Trạng thái công cụ trên máy đọc trực tiếp từ lệnh": "Tool status on this computer, read live from",
    "Kiểm tra lại": "Check again",
    "Đang kiểm tra các công cụ trên máy…": "Checking the tools on this computer…",
    "Trạng thái cài đặt:": "Setup status:",
    "Môi trường:": "Environment:",
    "Chưa có": "Missing",
    "Phiên bản: {version}": "Version: {version}",
    "Nhật ký lệnh": "Command log",
    "Đang chạy...": "Running...",
    "Hoàn tất (0)": "Done (0)",
    "Mã thoát {code}": "Exit code {code}",
    "Lệnh hoàn tất thành công.": "Command finished successfully.",
    "Xuất Testywhere": "Export Testywhere",
    "Xoá dự án": "Delete project",
    "Kiểm tra mẫu": "Check templates",
    "Nạp mẫu chính thức": "Load official template",
    "Sao chép mẫu Word": "Copy Word template",
    "Gỡ mẫu": "Remove template",
    "Kiểm tra giao diện": "Check theme",
    "Gỡ giao diện": "Remove theme",
    "✓ Xong {job}": "✓ Done {job}",
    "✗ Lỗi {job}": "✗ Failed {job}",
    "⟳ Đang chạy {job}": "⟳ Running {job}",
    "Xong sau {seconds}s.": "Done in {seconds}s.",
    "Lỗi (mã {code}) sau {seconds}s.": "Failed (code {code}) after {seconds}s.",
    "Lỗi mã {code}": "Error code {code}",
    "Đã sao chép vào clipboard.": "Copied to the clipboard.",
    "Không thể sao chép tự động; hãy chọn và nhấn Ctrl+C.": "Could not copy automatically; select the text and press Ctrl+C.",
    // --- External projects ---
    "Mở dự án khác": "Open other project",
    "Mở dự án có sẵn ở nơi khác": "Open an existing project elsewhere",
    "Đường dẫn thư mục dự án (chứa .testmation/project.json)": "Project folder path (containing .testmation/project.json)",
    "Chọn thư mục": "Browse folder",
    "Thư mục gốc giữ nguyên tại chỗ, không sao chép hay di chuyển file. Bạn có thể gỡ khỏi danh sách bất cứ lúc nào.": "The original folder stays in place; nothing is copied or moved. You can remove it from the list at any time.",
    "Ngoài thư mục": "External",
    "Gỡ khỏi danh sách": "Remove from list",
    "Gỡ khỏi danh sách (không xóa file trên máy)": "Remove from list (files on disk are not deleted)",
    "Hãy nhập hoặc chọn đường dẫn thư mục dự án.": "Enter or choose a project folder path.",
    "Đã mở dự án \"{name}\".": "Opened project \"{name}\".",
    "Thư mục này chứa {count} dự án con — hãy chọn trực tiếp thư mục dự án con hoặc dùng \"Đổi thư mục\".": "This folder contains {count} projects — pick one of its subfolders directly, or use \"Change folder\".",
    "Không tìm thấy thư mục này trên máy.": "Folder not found on this computer.",
    "Không mở thư mục dạng liên kết (symlink/junction); hãy chọn thư mục thật.": "Links (symlink/junction) are not opened; pick the real folder.",
    "Thư mục này không phải dự án TestMation (không có .testmation/project.json).": "This folder is not a TestMation project (.testmation/project.json is missing).",
    "Đã gỡ \"{name}\" khỏi danh sách (thư mục gốc vẫn còn nguyên).": "Removed \"{name}\" from the list (the original folder is untouched).",

    // Desktop shortcut
    "Tạo shortcut Desktop": "Create Desktop shortcut",
    "Đã tạo shortcut trên Desktop: {path}": "Created Desktop shortcut: {path}",
  };

  const hasEnglish = (vi) => Object.prototype.hasOwnProperty.call(EN, vi);
  const normalize = (text) => text.replace(/\s+/g, " ").trim();

  let lang = localStorage.getItem(STORAGE_KEY) === "en" ? "en" : "vi";
  const listeners = [];
  const staticTexts = []; // { node, vi, raw }: text nodes of the page as served
  const staticAttrs = []; // { el, attr, vi, raw }
  const boundTexts = new Map(); // element -> { vi, params }, kept in step by tText()
  const missing = new Set();

  function fill(text, params) {
    if (!params) return text;
    return text.replace(/\{(\w+)\}/g, (match, key) => (key in params ? String(params[key]) : match));
  }

  // The text in the dashboard language, with its {values} filled in.
  function t(vi, params) {
    let text = vi;
    if (lang === "en") {
      if (hasEnglish(vi)) text = EN[vi];
      else if (!missing.has(vi)) {
        // The test suite keeps the dictionary complete; this flags a text added without one.
        missing.add(vi);
        console.warn(`[i18n] No English text for: ${vi}`);
      }
    }
    return fill(text, params);
  }

  // A label on a button, tab or chip keeps one width in both languages: it carries both texts
  // (data-vi, data-en), which style.css lays out invisibly under the shown one, so the control is
  // as wide as the longer of the two and does not jump when the language changes.
  const CONTROL = "button, .btn, .chip, .subtab, .seg-btn, [role='tab']";
  function fitBothLanguages(el, vi, params) {
    // Only a label inside a control, never the control itself (its own layout must stay).
    if (el.matches(CONTROL) || !el.closest(CONTROL) || !hasEnglish(vi)) return;
    el.classList.add("i18n-fit");
    el.dataset.vi = fill(vi, params);
    el.dataset.en = fill(EN[vi], params);
  }

  // Set an element's text and keep it translated: a later language switch rewrites it.
  function tText(el, vi, params) {
    if (!el) return;
    boundTexts.set(el, { vi, params });
    el.textContent = t(vi, params);
    fitBothLanguages(el, vi, params);
  }

  // Set an element's text that needs no translation (it stops following tText).
  function plainText(el, text) {
    if (!el) return;
    boundTexts.delete(el);
    el.textContent = text;
    el.classList.remove("i18n-fit");
  }

  // Remember, once, the Vietnamese text of every translatable node and attribute of the page as
  // served; app.js replaces what it draws itself, so it is translated there.
  function captureStatic() {
    const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    const inControls = [];
    for (let node = walker.nextNode(); node; node = walker.nextNode()) {
      const vi = normalize(node.nodeValue);
      if (vi && hasEnglish(vi)) {
        staticTexts.push({ node, vi, raw: node.nodeValue });
        if (node.parentElement?.closest(CONTROL)) inControls.push({ node, vi });
      }
    }
    // After the walk: a text that shares its element with icons, or sits right in the control,
    // gets a span of its own.
    for (const { node, vi } of inControls) {
      let holder = node.parentElement;
      if (holder.childNodes.length > 1 || holder.matches(CONTROL)) {
        holder = document.createElement("span");
        node.replaceWith(holder);
        holder.appendChild(node);
      }
      fitBothLanguages(holder, vi);
    }
    for (const attr of ATTRIBUTES) {
      document.querySelectorAll(`[${attr}]`).forEach((el) => {
        const raw = el.getAttribute(attr);
        const vi = normalize(raw);
        if (hasEnglish(vi)) staticAttrs.push({ el, attr, vi, raw });
      });
    }
  }

  function applyStatic() {
    for (const item of staticTexts) {
      // Keep the spaces around the text: they separate it from the inline tags next to it.
      const lead = item.raw.match(/^\s*/)[0];
      const trail = item.raw.match(/\s*$/)[0];
      item.node.nodeValue = lang === "en" ? lead + EN[item.vi] + trail : item.raw;
    }
    for (const item of staticAttrs) {
      item.el.setAttribute(item.attr, lang === "en" ? EN[item.vi] : item.raw);
    }
    for (const [el, { vi, params }] of boundTexts) {
      if (el.isConnected) el.textContent = t(vi, params);
      else boundTexts.delete(el);
    }
  }

  // The toggle shows the language it switches to, in that language.
  function renderToggle() {
    const btn = document.getElementById("btn-lang-toggle");
    if (!btn) return;
    const next = lang === "en" ? "vi" : "en";
    const tip = next === "en" ? "Switch the Dashboard to English" : "Chuyển Dashboard sang tiếng Việt";
    btn.querySelector("[data-lang-label]").textContent = next.toUpperCase();
    btn.lang = next;
    btn.title = tip;
    btn.setAttribute("aria-label", tip);
  }

  function setLang(next) {
    if (!LANGS.includes(next)) throw new Error(`Unknown dashboard language: ${next}`);
    if (next === lang) return;
    lang = next;
    localStorage.setItem(STORAGE_KEY, lang);
    document.documentElement.lang = lang;
    applyStatic();
    renderToggle();
    listeners.forEach((listener) => listener(lang));
  }

  captureStatic();
  document.documentElement.lang = lang;
  if (lang === "en") applyStatic();
  renderToggle();
  document.getElementById("btn-lang-toggle")?.addEventListener("click", () => setLang(lang === "en" ? "vi" : "en"));

  window.tmI18n = {
    t,
    tText,
    plainText,
    lang: () => lang,
    setLang,
    // app.js redraws what it drew itself when the language changes.
    onChange: (listener) => listeners.push(listener),
  };
})();
