<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="img/TestMation-Cover-Dark.png">
    <source media="(prefers-color-scheme: light)" srcset="img/TestMation-Cover-Light.png">
    <img src="img/TestMation-Cover-Light.png" alt="TestMation Logo" width="300">
  </picture>
</p>

<h1 align="center">TestMation Plugin</h1>
<p align="center">
  <strong>Biến đề thi có sẵn thành file Word chuẩn để đưa lên nền tảng thi trực tuyến, ngay trong AI Coding Agent</strong><br>
  <em>Turn the exams you already have into Word files for online exam platforms, right inside an AI coding agent</em>
</p>

<p align="center">
  <a href="../../LICENSE"><img src="https://img.shields.io/badge/License-AGPL_v3-blue?style=for-the-badge&logo=gnu&logoColor=white" alt="License: GNU AGPLv3"></a>
  <img src="https://img.shields.io/badge/Version-v.0.12.23-informational?style=for-the-badge" alt="Version: v.0.12.23">
  <a href="https://claude.com/claude-code"><img src="https://img.shields.io/badge/Claude_Code-supported-D97757?style=for-the-badge&logo=claude&logoColor=white" alt="Agent: Claude Code"></a>
  <a href="https://antigravity.google"><img src="https://img.shields.io/badge/Antigravity-supported-4285F4?style=for-the-badge&logo=googlegemini&logoColor=white" alt="Agent: Antigravity"></a>
  <a href="https://www.python.org"><img src="https://img.shields.io/badge/Python-3.13-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python: 3.13"></a>
  <a href="https://docs.astral.sh/uv/"><img src="https://img.shields.io/badge/uv-0.13.10-DE5FE9?style=for-the-badge&logo=uv&logoColor=white" alt="uv: 0.13.10"></a>
</p>
<p align="center">
  <a href="https://azota.vn"><img src="https://img.shields.io/badge/Platform-Azota-0066FF?style=for-the-badge&logo=data%3Aimage%2Fsvg%2Bxml%3Bbase64%2CPHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHZpZXdCb3g9IjAgMCAyNCAyNCI%2BPHBhdGggZmlsbD0id2hpdGUiIGQ9Ik0xIDRoOGEzIDMgMCAwIDEgMyAzdjE0YTIuNSAyLjUgMCAwIDAtMi41LTIuNUgxek0yMyA0aC04YTMgMyAwIDAgMC0zIDN2MTRhMi41IDIuNSAwIDAgMSAyLjUtMi41SDIzeiIvPjwvc3ZnPg%3D%3D&logoColor=white" alt="Platform: Azota"></a>
  <a href="https://olm.vn"><img src="https://img.shields.io/badge/Platform-OLM-00A859?style=for-the-badge&logo=data%3Aimage%2Fsvg%2Bxml%3Bbase64%2CPHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHZpZXdCb3g9IjAgMCAyNCAyNCI%2BPHBhdGggZmlsbD0id2hpdGUiIGQ9Ik0xIDRoOGEzIDMgMCAwIDEgMyAzdjE0YTIuNSAyLjUgMCAwIDAtMi41LTIuNUgxek0yMyA0aC04YTMgMyAwIDAgMC0zIDN2MTRhMi41IDIuNSAwIDAgMSAyLjUtMi41SDIzeiIvPjwvc3ZnPg%3D%3D&logoColor=white" alt="Platform: OLM"></a>
</p>

---

<p align="center">
  <a href="#tiếng-việt"><b>Tiếng Việt</b></a> &nbsp;|&nbsp; <a href="#english"><b>English</b></a>
</p>

### Mục lục ngôn ngữ / Language Table of Contents

| [Tiếng Việt](#tiếng-việt) | [English](#english) |
|---|---|
| [Bắt đầu nhanh](#bắt-đầu-nhanh) | [Quick start](#quick-start) |
| [1. Plugin TestMation là gì?](#1-plugin-testmation-là-gì) | [1. What is the TestMation plugin?](#1-what-is-the-testmation-plugin) |
| [2. Yêu cầu](#2-yêu-cầu) | [2. Requirements](#2-requirements) |
| [3. Cài đặt trên Claude Code](#3-cài-đặt-trên-claude-code) | [3. Install on Claude Code](#3-install-on-claude-code) |
| [4. Cài đặt trên Antigravity](#4-cài-đặt-trên-antigravity) | [4. Install on Antigravity](#4-install-on-antigravity) |
| [5. Plugin làm việc như thế nào?](#5-plugin-làm-việc-như-thế-nào) | [5. How the plugin works](#5-how-the-plugin-works) |
| [6. Lần đầu dùng: cài đặt](#6-lần-đầu-dùng-cài-đặt) | [6. First use: setup](#6-first-use-setup) |
| [7. Mẫu đề](#7-mẫu-đề) | [7. Exam templates](#7-exam-templates) |
| [8. Tạo đề đầu tiên](#8-tạo-đề-đầu-tiên) | [8. Your first exam](#8-your-first-exam) |
| [9. Mười một skill](#9-mười-một-skill) | [9. The eleven skills](#9-the-eleven-skills) |
| [10. Thiết lập và dữ liệu của bạn](#10-thiết-lập-và-dữ-liệu-của-bạn) | [10. Settings and your data](#10-settings-and-your-data) |
| [11. Cấu trúc thư mục plugin](#11-cấu-trúc-thư-mục-plugin) | [11. Plugin folder structure](#11-plugin-folder-structure) |
| [12. Phát triển](#12-phát-triển) | [12. Development](#12-development) |
| [13. Giấy phép](#13-giấy-phép) | [13. License](#13-license) |

---

# Tiếng Việt

<p align="right"><a href="#english">English ↓</a> &nbsp;|&nbsp; <a href="#mục-lục-ngôn-ngữ--language-table-of-contents">Mục lục ↑</a></p>

TestMation chuyển đề thi có sẵn (PDF, bản scan, ảnh chụp, Word) thành file Word chuẩn để tải lên nền
tảng thi trực tuyến. Plugin chạy trong một AI Coding Agent: **Claude Code** hoặc **Antigravity**. Các
agent khác sẽ được hỗ trợ ở bản sau. Bạn chỉ cần nhờ bằng lời, tiếng Việt hay tiếng Anh.

### Bắt đầu nhanh

<p align="center">
  <img src="img/README/vi/TestMation-Plugin-3-Steps.png" alt="3 bước với plugin TestMation" width="420">
</p>

1. **Cài plugin** cho [Claude Code](#3-cài-đặt-trên-claude-code) hoặc
   [Antigravity](#4-cài-đặt-trên-antigravity).
2. **Mở phiên mới.** Agent tự chạy `tm-setup`, hỏi ý bạn rồi cài những gì máy còn thiếu
   ([mục 6](#6-lần-đầu-dùng-cài-đặt)).
3. **Tạo đề:** "Tạo đề OLM từ file D:/Đề thi/đề toán.pdf" ([mục 8](#8-tạo-đề-đầu-tiên)). Chưa có mẫu
   đề của nền tảng đó thì agent hỏi nạp giúp ([mục 7](#7-mẫu-đề)).
4. **Xem lại rồi tải lên:** đọc `report.md`, rồi tải file `.docx` lên nền tảng.

---

## 1. Plugin TestMation là gì?

Bản web (`cloud-template/`) cần tải bộ câu lệnh, đính kèm vào ChatGPT hay Gemini, gõ `P1`, `P2`,
`P3` rồi tự tải file về. Plugin làm hết trên máy bạn: đọc đề nguồn, viết lại theo mẫu của nền tảng,
dựng file Word, tự kiểm lỗi và ghi lại chỗ nên xem qua. Plugin chỉ chuyển đề có sẵn, không ra câu
hỏi mới.

- **Một câu lệnh, trọn một đề:** agent chỉ dừng lại khi cần hỏi bạn.
- **Công thức Word gốc (OMML):** sắc nét, sửa được trong Word.
- **Hình đúng chỗ:** cắt từ đề nguồn hoặc vẽ lại bằng TikZ, PGFPlots, Matplotlib; cả ảnh động
  `.gif`/`.mp4`.
- **Lời giải chi tiết** từng câu, giữ đúng cấu trúc của đề gốc.
- **Sửa thẳng trong Word:** mỗi đề có hai bản, file Word `.docx` và bản chữ `.md` mà agent dùng để
  dựng lại đề. Sửa xong trong Word, bạn nói "đồng bộ lại" để agent cập nhật bản `.md` theo, lần dựng sau
  không mất chỗ bạn sửa.
- **Testywhere:** trang `.html` làm bài trên điện thoại hay máy tính, không cần mạng.
- **Xuất LaTeX:** file `.tex` dùng gói ex_test.
- **Hai agent dùng chung** mẫu đề, thiết lập và thư mục đề trên cùng máy; cập nhật plugin không làm
  mất chúng.

### Các từ cần chú ý

README này dành cho người đã quen dùng AI Coding Agent (Claude Code hoặc Antigravity): biết cài
plugin, mở phiên và nhờ agent bằng prompt. Các từ dưới đây có nghĩa riêng trong TestMation:

- **Skill `tm-*`**: 11 skill của TestMation; agent tự chọn skill theo việc bạn nhờ
  ([mục 9](#9-mười-một-skill)).
- **Đề nguồn**: đề có sẵn đưa cho agent chuyển (PDF, bản scan, ảnh chụp, Word).
- **Mẫu đề** (template): bộ quy ước viết đề riêng của một nền tảng ([mục 7](#7-mẫu-đề)).
- **Bản chữ `.md`**: đề viết theo mẫu đề, là nguồn để dựng file Word; mỗi đề có một bản.
- **Thư mục đề** (`~/Documents/TestMation`): mỗi đề nằm trong một thư mục con riêng.
- **`~/.testmation/`**: môi trường Python, công cụ, thiết lập, mẫu đề và theme của bạn; cập nhật
  plugin không đụng tới.
- **`~/`**: thư mục người dùng trên Windows, ví dụ `C:/Users/<tên bạn>/`.

---

## 2. Yêu cầu

- **Windows 10 hoặc 11.** Bản v.0.12.23 chỉ chạy trên Windows; Linux và macOS sẽ được hỗ trợ sau.
- **Claude Code** hoặc **Antigravity** (lệnh `agy`), đã đăng nhập.
- **Git**: cả hai agent cần để tải plugin từ GitHub.
- **Kết nối mạng**: cho lần cài đặt đầu và khi tải mẫu đề chính thức.
- **Microsoft Word hoặc LibreOffice (không bắt buộc):** để agent xem ảnh từng trang và sửa công
  thức, bảng tràn lề. Không có thì đề vẫn được tạo, báo cáo ghi rõ bước này bị bỏ qua.

Không cần cài sẵn Python, Pandoc hay TeX: agent cài khi dùng lần đầu, sau khi bạn đồng ý
([mục 6](#6-lần-đầu-dùng-cài-đặt)).

---

## 3. Cài đặt trên Claude Code

**Cài đặt** trong một phiên Claude Code. Lệnh đầu thêm repo TestMation làm chợ plugin (marketplace:
nơi liệt kê plugin Claude Code cài được), lệnh sau cài plugin từ chợ đó:

```text
/plugin marketplace add Vyhettien/TestMation
/plugin install testmation@testmation
```

Hoặc từ PowerShell; khi đó phiên đang mở chỉ thấy plugin sau `/reload-plugins` hoặc ở phiên mới:

```powershell
claude plugin marketplace add Vyhettien/TestMation
claude plugin install testmation@testmation
```

**Cập nhật**, rồi mở phiên mới. Thiết lập và mẫu đề ở `~/.testmation/` vẫn nguyên vẹn:

```powershell
claude plugin marketplace update testmation
claude plugin update testmation@testmation
```

**Gọi skill** bằng tên có tiền tố plugin: `/testmation:tm-create`, `/testmation:tm-template`, ...
Thường không cần: cứ nhờ bằng lời, agent tự chọn skill.

---

## 4. Cài đặt trên Antigravity

**Cài đặt** trong PowerShell. Lệnh đầu tải bản sao (clone) của repo; lệnh sau để `agy` chép thư mục
plugin vào `~/.gemini/config/plugins/testmation/`:

```powershell
git clone https://github.com/Vyhettien/TestMation
agy plugin install TestMation/plugins/testmation
```

**Cập nhật**, tại thư mục chứa bản clone. Thiết lập và mẫu đề ở `~/.testmation/` vẫn nguyên vẹn:

```powershell
git -C TestMation pull
agy plugin install TestMation/plugins/testmation
```

**Gọi skill** bằng đúng tên, ví dụ `/tm-template`. Phiên đầu sau khi cài, agent tự khởi động
`tm-setup` ([mục 6](#6-lần-đầu-dùng-cài-đặt)).

### Cho phép các lệnh TestMation chạy

Phần kỹ thuật, chỉ cần khi dùng `agy -p`; bình thường bạn chỉ việc đồng ý khi agent xin phép.

<details>
<summary><b>Dành cho <code>agy -p</code>: quy tắc cho phép lệnh TestMation (bấm để mở)</b></summary>

Khi Python có trên PATH, skill chạy file khởi chạy của plugin đã cài:

`python "C:/Users/<you>/.gemini/config/plugins/testmation/tm.py" <lệnh>`

Antigravity có thể chạy lệnh trong hộp cát. Khi đó lệnh cần ghi file (cài đặt, thiết lập, tạo đề,
nạp mẫu) báo "Access is denied" hoặc "Permission denied", và agent xin chạy lệnh ngoài hộp cát.

- **Trong phiên tương tác** (trò chuyện trực tiếp với agent): đồng ý, chọn cho phép luôn để khỏi hỏi
  lại.
- **Với `agy -p`** (chạy một yêu cầu không chờ trả lời): không hỏi được nên từ chối mọi lệnh chưa được
  cho phép. Trước khi chạy, thêm quy tắc sau vào `~/.gemini/antigravity-cli/settings.json` (thay
  `<you>` bằng tên thư mục người dùng Windows, gộp với các khóa sẵn có):

```json
{
  "permissions": {
    "allow": [
      "command(regex:python \"([A-Za-z]:)?[/\\\\]Users[/\\\\]<you>[/\\\\]\\.gemini[/\\\\]config[/\\\\]plugins[/\\\\]testmation[/\\\\]tm\\.py\"( +(\"[^\"`$%\r\n\u0085\u2028\u2029\u201c\u201d\u201e]*\"|[^ \t\"'`$%;&|<>(){}@^\r\n\u0085\u2028\u2029\u2018\u2019\u201a\u201b\u201c\u201d\u201e]|\\{\\})+)*)"
    ]
  }
}
```

Quy tắc này:

- **Chỉ cho phép file khởi chạy của TestMation**, không phải mọi lệnh `python`.
- **Ngoài dấu ngoặc kép**, đối số không được chứa ký tự đặc biệt của PowerShell hay Command Prompt,
  nên chặn được: lệnh nối phía sau (`;`, `&&`, `|`, xuống dòng hay carriage return), chuyển hướng
  (`>`), đối số PowerShell chạy như lệnh (`(...)`, `@(...)`, `$(...)`) và khối lệnh (`{...}`; chỉ
  cho phép `{}` rỗng).
- **Trong dấu ngoặc kép**, các ký tự đó chỉ là chữ, nên tên file như `"D:/Đề thi/đề (1).md"` vẫn dùng
  được; riêng `$`, `%`, backtick, xuống dòng và dấu ngoặc kép cong vẫn bị chặn, vì shell mở rộng
  chúng hoặc coi đó là chỗ đóng ngoặc kép.
- **Dạng `regex:`** vì theo trang quyền của Antigravity (https://antigravity.google/docs/permissions),
  quy tắc `command` áp dụng cho lệnh cả trong lẫn ngoài hộp cát, và trên Windows phải khớp cả dòng
  lệnh.
- **Tên thư mục người dùng có `(`, `)`, `[`, `+` hoặc `*`:** thêm `\\` trước ký tự đó trong quy tắc.

Quy tắc này đã được thử một lần với TestMation: `/tm-create` qua `agy -p` (Antigravity CLI 1.6.1) chạy
được mọi lệnh TestMation. Khi dùng `agy -p`, thêm cả `--add-dir "$HOME\.testmation"`: hộp cát của agy
cho lệnh thấy thư mục đó nhưng không cho đọc, và TestMation sẽ dừng với lỗi "Không đọc được
…setup.json". Nếu `agy -p` vẫn từ chối một lệnh TestMation, hãy nhờ đúng việc đó trong một phiên
tương tác và cho phép lệnh ở đó.

Trên máy chưa có Python trên PATH, `tm-setup` cài uv và Python vào `~/.testmation/` rồi chạy
`~/.testmation/bin/python.exe` thay cho `python`; nếu bạn từ chối cài, nó chạy
`hooks/session-start.ps1 -Decline`. Quy tắc trên không phủ các lệnh này: trên máy như vậy, chạy
`tm-setup` trong một phiên tương tác, và chỉ dùng `agy -p` sau khi `tm-setup` đã xong và (nếu bạn
đồng ý) đã thêm `~/.testmation/bin` vào PATH.

</details>

---

## 5. Plugin làm việc như thế nào?

<p align="center">
  <img src="img/README/vi/TestMation-Plugin-Diagram.png" alt="Phía sau một câu lệnh: agent tự chạy từng skill" width="760">
</p>

1. **Mở phiên:** máy chưa cài đặt xong thì plugin nhắc agent chạy `tm-setup` trước.
2. **Chọn skill:** agent tự chọn skill hợp với yêu cầu.
3. **`tm.py`:** mọi skill gọi file khởi chạy `python tm.py <lệnh>`; nó chạy lệnh offline trong môi
   trường Python riêng của plugin, và báo cho skill nếu máy chưa cài đặt xong.
4. **Ba nơi chứa dữ liệu:**
   - thư mục plugin: mã nguồn, skill, thiết lập mặc định;
   - `~/.testmation/`: môi trường Python, công cụ, thiết lập, mẫu đề, theme; cập nhật plugin không
     đụng tới;
   - thư mục đề (`~/Documents/TestMation`): mỗi đề một thư mục.

Mã thoát, các bước đồng bộ lúc khởi động, quy ước code: [hướng dẫn kỹ thuật của plugin](AGENTS.md)
(tiếng Anh).

---

## 6. Lần đầu dùng: cài đặt

<p align="center">
  <img src="img/README/vi/TestMation-Plugin-Step-1-Install.png" alt="Cài plugin, agent tự tải các tài nguyên cần thiết" width="420">
</p>

Ở phiên đầu tiên sau khi cài plugin, agent tự khởi động skill `tm-setup` trước mọi việc khác của
TestMation. Gọi lại lúc nào cũng được: "Cài đặt TestMation".

1. **Kiểm tra máy:** cho xem máy đã có gì và sẽ cài gì: uv (công cụ quản lý Python), môi trường
   Python của plugin và Pandoc (công cụ dựng file Word); không bắt buộc: Matplotlib (biểu đồ) và
   TinyTeX (hình TikZ). ffmpeg (xuất `.mp4`) chỉ cài sau, khi bạn thật sự cần.
2. **Hỏi bạn một lần:** skill không cài gì trước khi bạn đồng ý. Mọi thứ cài vào `~/.testmation/`;
   riêng TinyTeX vào một thư mục riêng trong `ProgramData` nếu tên thư mục người dùng có dấu. Các
   chương trình khác không bị đổi. PATH cũng không bị đổi, trừ trên máy chưa có Python: khi đó
   `tm-setup` hỏi có thêm `~/.testmation/bin` vào PATH của bạn không. Tải về mất vài phút.
3. **Trả lời "để sau":** các skill TestMation chưa dùng được; agent hỏi lại lần tới.
4. **Cài xong:** agent hỏi có nạp mẫu đề luôn không ([mục 7](#7-mẫu-đề)).

---

## 7. Mẫu đề

Plugin mới cài chưa có mẫu nào. Hiện có hai mẫu, `olm` (OLM) và `azota` (Azota), mỗi mẫu gồm các
loại đề Mixed, Mixed - English, HSA và V-ACT. `tm-create` chỉ tạo được đề khi đã nạp ít nhất một mẫu.
Bạn không phải tự nạp trước: agent hỏi nạp ngay sau khi cài xong, và khi bạn nhờ tạo đề cho nền tảng
chưa có mẫu.

Mẫu chỉ được đưa vào plugin qua skill `/tm-template` (trong Claude Code là
`/testmation:tm-template`), không chép file bằng tay. Để tự nạp, chọn hay gỡ mẫu, cứ nói:

| Bạn nói | Điều gì xảy ra |
|---|---|
| "nạp mẫu OLM" | chạy `template add --official olm`: tải mẫu OLM chính thức đúng phiên bản plugin, rồi kiểm từng file bằng mã băm đi kèm plugin |
| "nạp mẫu Azota" | chạy `template add --official azota`, tương tự cho Azota |
| "dùng mẫu OLM" | chọn mẫu đang dùng: đề mới làm theo mẫu này cho tới khi bạn đổi |
| "cho tôi xem các mẫu đang có" | liệt kê các mẫu đã nạp, đánh dấu mẫu đang dùng |
| "gỡ mẫu Azota" | gỡ mẫu đó khỏi plugin |

**Agent chọn mẫu nào khi tạo đề?** Nạp mẫu không tự chọn mẫu, kể cả khi chỉ có một mẫu. Khi nhờ tạo
đề, hãy nêu nền tảng, như "Tạo đề OLM từ file …": agent dùng mẫu OLM đã nạp. Nếu bạn không nêu OLM
hay Azota và chưa chọn mẫu nào, hoặc có từ hai mẫu đã nạp trở lên cùng nền tảng bạn nêu, agent hỏi
"làm theo mẫu nào?" trước.

**Mẫu riêng:** nạp từ thư mục hay file `.zip` trên máy (ví dụ bản mẫu chính thức đã sửa). Agent cho
xem nguồn gốc và nội dung mẫu rồi mới hỏi nạp, vì khi soạn đề agent làm theo những gì mẫu viết.

**Bộ câu lệnh web không phải là mẫu:** `tm-template` từ chối file câu lệnh trong `cloud-template/`
(như `OLMation.md`) và gợi ý mẫu chính thức cùng nền tảng. Bộ câu lệnh này được giữ nguyên, không còn
cập nhật song song với plugin.

**Nơi cất:** mẫu đã nạp được chép vào `template-to-test/` của plugin và lưu ở
`~/.testmation/templates/`, nên còn nguyên sau cập nhật và dùng chung giữa Claude Code và Antigravity.

**Phông chữ, cỡ chữ, lề trang** do file Word mẫu quyết định, không phải mẫu đề: nói "đổi phông chữ của
đề sang Times New Roman", `tm-template` hướng dẫn từng bước.

---

## 8. Tạo đề đầu tiên

<p align="center">
  <img src="img/README/vi/TestMation-Plugin-Step-2-Requests.png" alt="Nhờ agent bằng lời thường" width="420">
</p>

1. Lưu đề nguồn (PDF, bản scan, ảnh chụp các trang hoặc Word) trên máy, ví dụ `D:/Đề thi/đề toán.pdf`.
2. Chưa nạp mẫu cũng không sao: agent sẽ hỏi nạp giúp bạn (mục trên).
3. Nhắn cho agent: "Tạo đề OLM từ file D:/Đề thi/đề toán.pdf".
4. Agent tự làm trọn (đọc đề nguồn, viết đề kèm đáp án và lời giải chi tiết, vẽ hình, dựng file
   Word, kiểm và sửa lỗi), chỉ dừng hỏi khi thật sự cần.

Mỗi đề một thư mục trong thư mục đề (mặc định `~/Documents/TestMation`, đổi bằng `projects_root`):

| File | Là gì |
|---|---|
| file `.docx` | file Word để tải lên nền tảng thi trực tuyến |
| file `.md` | bản chữ của đề, agent làm việc trên file này |
| `media/` | ảnh dùng trong đề |
| `report.md` | agent đã làm gì, và những chỗ bạn nên tự xem lại (đề nguồn thiếu đáp án, hình chưa rõ, bước bị bỏ qua) |

**Tiếp theo:** đọc `report.md`, rồi tải `.docx` lên nền tảng. Muốn sửa, nhắn agent ("sửa câu 12: đáp
án B"), hoặc sửa thẳng `.docx` trong Word rồi nói "tôi vừa sửa trong Word, đồng bộ lại": agent chép
chỗ sửa về `.md` trước khi đổi gì khác.

**Kết quả khác:**

- **Testywhere:** "Tạo đề Testywhere từ file …". Đề viết theo cú pháp OLM (Testywhere chưa có cú pháp
  riêng; cần nạp mẫu OLM) và ra trang Testywhere (`.html` chạy offline) thay cho `.docx`.
- **LaTeX:** "Xuất đề này ra LaTeX" cho file `.tex` dùng gói ex_test 3.1 (`\choice`, `\choiceTF`,
  `\shortans`, `\loigiai`, bảng đáp án). Plugin không kèm `ex_test.sty`: đặt file đó cạnh file `.tex`
  rồi biên dịch bằng pdfLaTeX.

---

## 9. Mười một skill

Có thể gọi riêng từng skill, nhưng không cần nhớ tên: nói giống prompt mẫu là agent tự chọn đúng.

| Skill | Dùng để | Prompt mẫu |
|---|---|---|
| `tm-setup` | Cài đặt lần đầu: kiểm tra máy, hỏi ý bạn, cài những gì còn thiếu; về sau cài thêm một thứ không bắt buộc | "Cài đặt TestMation trên máy này" |
| `tm-setting` | Xem và đổi thiết lập (ngôn ngữ thông báo, độ chi tiết lời giải, cách đánh số, sản phẩm thêm, ...) | "Cho tôi xem thiết lập TestMation" |
| `tm-create` | Tạo đề OLM hoặc Azota từ đề nguồn bằng một prompt; sửa đề, đồng bộ chỗ sửa trong Word, làm thêm bản cho nền tảng kia | "Tạo đề OLM từ file D:/Đề thi/đề toán.pdf" |
| `tm-doc-scan` | Đọc file nguồn: ảnh từng trang, chữ ra file `.txt`, trang scan, cắt hình thành file JPEG | "Lấy chữ trong file PDF này và cắt các hình ở trang 2" |
| `tm-template` | Nạp, liệt kê, xem, gỡ và chọn mẫu đề; đổi file Word mẫu (phông, cỡ chữ, lề) | "Nạp mẫu OLM và dùng mẫu đó" |
| `tm-tex-img` | Vẽ hình toán, khoa học bằng TikZ, PGFPlots hoặc tkz-tab: ra file `.tex` gốc và ảnh `.png` | "Vẽ đồ thị hàm số y = x^2 - 2x bằng TikZ" |
| `tm-plot` | Vẽ biểu đồ từ số liệu bằng Matplotlib: ra file `.py` gốc và ảnh `.png` | "Vẽ biểu đồ cột từ bảng điểm này" |
| `tm-animate` | Làm ảnh động `.gif` (hoặc `.mp4` nếu muốn) từ khung hình TeX, Matplotlib hay ảnh | "Làm ảnh gif điểm M chạy trên đường tròn" |
| `tm-testywhere` | Biến file `.md` của một đề do plugin tạo thành trang Testywhere: một file `.html` làm bài không cần mạng, chế độ thi hoặc luyện tập | "Tạo trang làm bài offline từ đề này" |
| `tm-testywhere-theme` | Liệt kê, tạo, kiểm tra, cài và gỡ theme (giao diện) của trang Testywhere | "Làm một theme màu xanh dương có nền tối cho Testywhere" |
| `tm-dashboard` | Mở, kiểm tra hoặc tắt giao diện web TestMation để quản lý đề, thiết lập và theme | "Mở dashboard TestMation" |

### Dashboard

Nói "Mở dashboard TestMation" là agent mở một trang web trên máy bạn (không cần mạng, không gửi gì ra ngoài). Ở đó bạn làm được hầu hết mọi việc bằng chuột, không cần gõ lệnh:

<p align="center">
  <img src="img/README/vi/Dashboard-Projects.png" alt="Danh sách các đề và tình trạng của từng đề" width="400">
  <img src="img/README/vi/Dashboard-Project.png" alt="Một đề: Sync, Build, Check, tài liệu nguồn và prompt cho agent" width="400">
</p>

<p align="center">
  <img src="img/README/vi/Dashboard-Prompts.png" alt="Chạy câu lệnh AI bằng Antigravity CLI hoặc Claude Code CLI ngay trên dashboard" width="400">
  <img src="img/README/vi/Dashboard-Theme-Studio.png" alt="Giao diện Testywhere: chọn, chỉnh màu và đóng gói giao diện Testywhere" width="400">
</p>

- **Dự án đề cương:** mọi đề trong thư mục đề, đề nào đã đồng bộ Word, đề nào còn chỗ cần xem lại.
- **Một đề:** Sync, Build `.docx`, Check, đổi nền tảng, tạo trang Testywhere; thêm file nguồn vào `raw/` bằng cách kéo thả hoặc dán đường dẫn; xem `report.md` và bản xem trước.
- **Chạy câu lệnh AI:** gửi câu lệnh cho Antigravity CLI hoặc Claude Code CLI đã cài trên máy, xem kết quả chạy trực tiếp. Bấm các nút `/tm-create`, `/tm-tex-img`, `/tm-plot`, `/tm-animate` để ghép sẵn câu lệnh.
- **Giao diện Testywhere** và **Thiết lập Testywhere:** chọn giao diện, chỉnh màu, kiểm độ tương phản, chọn ngôn ngữ của trang thi.
- **Thiết lập:** mọi thiết lập của plugin, có giải thích từng mục. Nút **EN/VI** ở góc dưới đổi ngôn ngữ dashboard.

Tự làm theme: xem [Hướng dẫn làm theme](testywhere/docs/themes.md) (tiếng Anh).

---

## 10. Thiết lập và dữ liệu của bạn

| Nơi | Chứa gì |
|---|---|
| `tm_settings.json` | Thiết lập, nằm trong thư mục plugin, kèm một bản ở `~/.testmation/`. Chỉ đổi qua `tm-setting` (ví dụ "lời giải ngắn gọn thôi", "đổi thông báo của TestMation sang tiếng Anh"), không sửa tay. |
| `~/.testmation/` | Môi trường Python, công cụ đã cài, thiết lập, mẫu đề và theme của bạn. Cập nhật hay cài lại plugin không xóa thư mục này. |
| Thư mục đề | Các đề đã tạo, mặc định `~/Documents/TestMation`; đổi chỗ bằng thiết lập `projects_root`. |

---

## 11. Cấu trúc thư mục plugin

Phần này dành cho ai muốn tìm hiểu hoặc sửa mã nguồn plugin. Nếu chỉ dùng plugin, bạn có thể bỏ qua.

```text
plugins/testmation/
├── .claude-plugin/plugin.json      # Khai báo plugin (tên, phiên bản, logo) cho Claude Code
├── .antigravity-plugin/plugin.json # Khai báo plugin cho Antigravity
├── hooks/                          # Hook mở phiên của Claude Code: nhắc chạy tm-setup khi chưa cài xong
├── hooks.json                      # Hook mở phiên của Antigravity (phải nằm ở gốc plugin)
├── tm.py                           # File khởi chạy: mọi skill gọi `python tm.py <lệnh>`
├── setup/                          # Script PowerShell cài uv và môi trường Python
├── pyproject.toml, uv.lock         # Phiên bản plugin và danh sách thư viện Python đã khóa
├── config/                         # Thiết lập mặc định, mã băm mẫu chính thức, file Word tham chiếu
├── skills/                         # 11 skill, mỗi skill một file tm-*/SKILL.md (bảng ở mục 9)
├── src/testmation/                 # Mã Python của các lệnh: đề thi, mẫu đề, hình, Testywhere, dashboard
├── dashboard/                      # Giao diện web (HTML, JS, CSS) của tm-dashboard
├── testywhere/                     # Khuôn trang Testywhere, các theme có sẵn và tài liệu làm theme
├── template-to-test/               # Bản chép các mẫu đề đã nạp, tạo lúc chạy (không đưa lên git)
├── dev-tests/                      # Bộ test và script bảo trì (chỉ trên máy người bảo trì, không đưa lên git)
├── assets/                         # Logo plugin hiện trong danh sách plugin của agent
├── img/                            # Logo và ảnh minh họa của README (chép từ img/ ở gốc repo)
├── AGENTS.md                       # Hướng dẫn kỹ thuật cho AI Coding Agent sửa plugin (tiếng Anh)
└── README.md                       # Hướng dẫn dùng plugin (Tiếng Việt & English)
```

Cây đầy đủ và vai trò từng mô-đun trong `src/testmation/`: xem
[hướng dẫn kỹ thuật của plugin](AGENTS.md).

---

## 12. Phát triển

Dành cho ai muốn sửa mã nguồn plugin. Trước khi sửa, đọc [hướng dẫn kỹ thuật của plugin](AGENTS.md)
và [hướng dẫn kỹ thuật của repo](../../AGENTS.md): quy ước code, cách đặt tên nhánh và những gì không
được commit.

**Chạy từ mã nguồn**, trong thư mục `plugins/testmation/`:

| Việc | Lệnh |
|---|---|
| Chạy một lệnh TestMation từ mã nguồn | `uv run testmation <lệnh>` |
| Chạy qua file khởi chạy, đúng như skill gọi | `python tm.py <lệnh>` |
| Xem phiên bản plugin | `uv run testmation --version` |
| Chạy bộ test của plugin | `uv run pytest` |
| Chạy bộ test của dự án | `uv run pytest ../../dev-tests/tests` |

**Hai bộ test** chỉ nằm trên máy người bảo trì, không đưa lên GitHub:

- **Plugin** (`plugins/testmation/dev-tests/`): mã nguồn, skill, README plugin, cùng các script bảo
  trì trong `dev/` (dựng file Word tham chiếu, chỉ mục mã băm mẫu chính thức, trang xem thử
  Testywhere).
- **Dự án** (`dev-tests/` ở gốc repo): README gốc và nội dung mẫu đề chính thức trong
  `agent-template/`. Bộ này chạy bằng môi trường Python của plugin.

**Cài bản đang phát triển (chưa phát hành):**

| Với | Cách làm |
|---|---|
| Claude Code | `/plugin marketplace add Vyhettien/TestMation#<nhánh>` |
| Antigravity | `git clone -b <nhánh> https://github.com/Vyhettien/TestMation`, rồi `agy plugin install TestMation/plugins/testmation` |
| Mẫu đề chính thức | Mặc định, khi chưa có thẻ `v0.12.23`, plugin tải mẫu từ `main`. Muốn tải từ nhánh đang thử, đặt biến môi trường `TESTMATION_OFFICIAL_SOURCE` thành `https://raw.githubusercontent.com/Vyhettien/TestMation/<nhánh>` trước khi mở agent. Mã băm vẫn được kiểm như thường. |

---

## 13. Giấy phép

Plugin dùng hai giấy phép:

- **GNU AGPLv3** ([LICENSE](../../LICENSE)): áp dụng cho toàn bộ plugin, trừ các theme Testywhere.
- **SIL Open Font License 1.1 (OFL)**: áp dụng cho font chữ trong các theme Testywhere
  (`testywhere/themes/`). Thông tin bản quyền của từng font nằm trong file `OFL.txt` ở mỗi thư mục
  `fonts/`.

### Liên hệ

- Email: [xxorleans0@gmail.com](mailto:xxorleans0@gmail.com)

---

# English

<p align="right"><a href="#tiếng-việt">Tiếng Việt ↑</a> &nbsp;|&nbsp; <a href="#mục-lục-ngôn-ngữ--language-table-of-contents">Table of Contents ↑</a></p>

TestMation converts existing exams (PDFs, scans, page photos, Word files) into standard Word files
for online exam platforms. It runs inside an AI coding agent: **Claude Code** or **Antigravity**.
Other agents will be supported in a later version. One prompt, in Vietnamese or English, makes a
whole exam.

### Quick start

<p align="center">
  <img src="img/README/en/TestMation-Plugin-3-Steps.png" alt="3 steps with the TestMation plugin" width="420">
</p>

1. **Install the plugin** on [Claude Code](#3-install-on-claude-code) or
   [Antigravity](#4-install-on-antigravity).
2. **Open a new session.** The agent runs `tm-setup` by itself and asks before installing anything
   missing ([section 6](#6-first-use-setup)).
3. **Make an exam:** say "Make an OLM exam from D:/Exams/math.pdf" ([section 8](#8-your-first-exam)).
   If that platform's template is not loaded, the agent offers to load it
   ([section 7](#7-exam-templates)).
4. **Review and upload:** read `report.md`, then upload the `.docx` file to the platform.

---

## 1. What is the TestMation plugin?

The web version (`cloud-template/`) needs a prompt file attached in ChatGPT or Gemini, `P1`, `P2`,
`P3` typed in turn and a manual download. The plugin runs the whole job locally: the agent reads
the source exam, rewrites it to the platform's template, builds and checks the Word file, and
reports what needs your review.

- **One prompt, one exam:** the agent stops only when it must ask.
- **Native Word equations (OMML):** sharp and editable.
- **Figures in place:** cropped from the source or redrawn with TikZ, PGFPlots or Matplotlib; also
  `.gif`/`.mp4` animations.
- **Worked solutions** for every question, keeping the source exam's structure.
- **Edit directly in Word:** each exam has two copies, the Word `.docx` and the `.md` text the agent
  rebuilds it from. After editing in Word, say "sync it" and the agent updates the `.md` to match, so
  the next build keeps your edits.
- **Testywhere:** a single offline `.html` page to take the exam on a phone or computer.
- **LaTeX export** to a `.tex` file for the ex_test package.
- **Shared data:** Claude Code and Antigravity on one computer share templates, settings and the
  exams folder; plugin updates keep them.

TestMation converts existing exams only; it does not write new questions.

### Key terms

This guide assumes you already use an AI coding agent (Claude Code or Antigravity): you know how to
install a plugin, open a session and prompt the agent. These terms have a specific meaning in
TestMation:

- **`tm-*` skills**: TestMation's 11 skills; the agent picks one from your request
  ([section 9](#9-the-eleven-skills)).
- **Source exam**: the existing exam to convert (PDF, scan, page photos, Word).
- **Exam template**: one platform's exam-writing rules ([section 7](#7-exam-templates)).
- **`.md` text**: the exam written to the template; the Word file is built from it, one per exam.
- **Exams folder** (`~/Documents/TestMation`): each exam lives in its own subfolder.
- **`~/.testmation/`**: your Python environment, tools, settings, templates and themes; plugin
  updates leave it alone.
- **`~/`**: your Windows user folder, e.g. `C:/Users/<your name>/`.

---

## 2. Requirements

- **Windows 10 or 11.** Version v.0.12.23 runs on Windows only; Linux and macOS will be supported later.
- **Claude Code** or **Antigravity** (the `agy` command), signed in.
- **Git**: both agents use it to fetch the plugin from GitHub.
- **Internet**: for the first setup and official template downloads.
- **Microsoft Word or LibreOffice (optional):** the agent renders each page and fixes formulas or
  tables that overflow the margin. Without either, the exam is still made and the report notes the
  skipped step.

No need to pre-install Python, Pandoc or TeX: on first use the agent installs what is missing,
after you agree ([section 6](#6-first-use-setup)).

---

## 3. Install on Claude Code

**Install.** In a Claude Code session:

```text
/plugin marketplace add Vyhettien/TestMation
/plugin install testmation@testmation
```

The first adds the repository as a plugin marketplace (a plugin catalog); the second installs
`testmation` from it. Or from PowerShell:

```powershell
claude plugin marketplace add Vyhettien/TestMation
claude plugin install testmation@testmation
```

After a terminal install, an open session sees the plugin only after `/reload-plugins` or in a new
session.

**Update**, then open a new session:

```powershell
claude plugin marketplace update testmation
claude plugin update testmation@testmation
```

Settings and templates live in `~/.testmation/`, so they survive the update.

**Calling a skill.** Claude Code prefixes the plugin name: `/testmation:tm-create`,
`/testmation:tm-template`, ... Plain-language requests usually suffice.

---

## 4. Install on Antigravity

**Install.** In PowerShell:

```powershell
git clone https://github.com/Vyhettien/TestMation
agy plugin install TestMation/plugins/testmation
```

The first clones the repository; the second has `agy` copy the plugin folder to
`~/.gemini/config/plugins/testmation/`.

**Update**, from the folder you cloned into:

```powershell
git -C TestMation pull
agy plugin install TestMation/plugins/testmation
```

Settings and templates live in `~/.testmation/`, so they survive the update.

**Calling a skill.** Antigravity uses the bare skill name, e.g. `/tm-template`. In the first session
after install, the agent starts `tm-setup` by itself ([section 6](#6-first-use-setup)).

### Permission for the TestMation commands

Needed only for `agy -p`; in an interactive session, just approve when asked.

<details>
<summary><b>For <code>agy -p</code>: the allow rule for TestMation commands (click to expand)</b></summary>

Once Python is on PATH, the skills run the installed plugin's launcher:

`python "C:/Users/<you>/.gemini/config/plugins/testmation/tm.py" <command>`

Antigravity may run commands in a sandbox. Commands that write files (setup, settings, exams,
templates) then fail with "Access is denied" or "Permission denied", and the agent asks to run them
outside the sandbox.

- **Interactive session** (you chat with the agent): approve the command and choose to always
  allow it.
- **`agy -p`** (runs one request without waiting for answers): it cannot ask, so it refuses every
  command not yet allowed. First add this rule to `~/.gemini/antigravity-cli/settings.json`,
  replacing `<you>` with your Windows user folder name and merging it with the existing keys:

```json
{
  "permissions": {
    "allow": [
      "command(regex:python \"([A-Za-z]:)?[/\\\\]Users[/\\\\]<you>[/\\\\]\\.gemini[/\\\\]config[/\\\\]plugins[/\\\\]testmation[/\\\\]tm\\.py\"( +(\"[^\"`$%\r\n\u0085\u2028\u2029\u201c\u201d\u201e]*\"|[^ \t\"'`$%;&|<>(){}@^\r\n\u0085\u2028\u2029\u2018\u2019\u201a\u201b\u201c\u201d\u201e]|\\{\\})+)*)"
    ]
  }
}
```

What the rule does:

- **Allows only the TestMation launcher**, not every `python` command.
- **Outside double quotes**, arguments may not contain characters special to PowerShell or Command
  Prompt. It refuses a second command (`;`, `&&`, `|`, a line feed or carriage return), a
  redirection (`>`), an argument PowerShell runs as a command (`(...)`, `@(...)`, `$(...)`) and a
  script block (`{...}`; only an empty `{}` is allowed).
- **Inside double quotes**, those characters are plain text, so `"D:/Đề thi/đề (1).md"` works.
  `$`, `%`, a backtick, a line break or a curly quote are still refused: the shell expands them or
  ends the quotes there.
- **Why `regex:`:** per https://antigravity.google/docs/permissions, a `command` rule covers a
  command inside and outside the sandbox, and on Windows it must match the whole command line.
- **User folder name with `(`, `)`, `[`, `+` or `*`:** put `\\` before that character in the rule.

The rule was tried once with TestMation: `/tm-create` through `agy -p` (Antigravity CLI 1.6.1) ran
every TestMation command. Also give `agy -p` the data folder with `--add-dir "$HOME\.testmation"`:
its sandbox lets a command see that folder but not read it, and TestMation then stops with "Cannot
read …setup.json". If `agy -p` still refuses a TestMation command, make the same request in an
interactive session and approve it there.

On a machine where Python is not on PATH, `tm-setup` installs uv and Python into `~/.testmation/`
and runs `~/.testmation/bin/python.exe` instead of `python`; if you decline, it runs
`hooks/session-start.ps1 -Decline`. The rule does not cover these commands, so run `tm-setup` there
in an interactive session, and use `agy -p` only after `tm-setup` has finished and, if you agreed,
added `~/.testmation/bin` to PATH.

</details>

---

## 5. How the plugin works

<p align="center">
  <img src="img/README/en/TestMation-Plugin-Diagram.png" alt="Behind one prompt: the agent runs each skill in turn" width="760">
</p>

1. **Session start:** if setup is unfinished, the plugin tells the agent to run `tm-setup` first.
2. **Skill choice:** the agent picks the skill matching the request.
3. **Launcher:** every skill calls `python tm.py <command>`, which runs offline in the plugin's own
   Python environment or reports that setup is unfinished.
4. **Data in three places:**
   - plugin folder: code, skills, default settings;
   - `~/.testmation/`: Python environment, tools, settings, exam templates, your themes; plugin
     updates never touch it;
   - exams folder (`~/Documents/TestMation`): one folder per exam.

Exit codes, startup sync steps and coding conventions: [plugin technical guide](AGENTS.md).

---

## 6. First use: setup

<p align="center">
  <img src="img/README/en/TestMation-Plugin-Step-1-Install.png" alt="Install the plugin; the agent downloads what it needs" width="420">
</p>

In the first session after install, the agent starts the `tm-setup` skill by itself, before any
other TestMation work. To rerun it, say "Set up TestMation".

1. **Check:** the skill shows what is installed and what it would add:
   - uv (Python manager), the plugin's Python environment and Pandoc (builds the Word file);
   - optional: Matplotlib (charts) and TinyTeX (TikZ figures);
   - ffmpeg (`.mp4` animations), installed later and only when needed.
2. **Ask:** the skill installs nothing before you agree. Everything goes into `~/.testmation/`;
   TinyTeX goes into its own `ProgramData` folder if your user folder name has accented letters.
   Other programs are not changed. PATH is not changed either, except on a machine without Python:
   there `tm-setup` asks whether to add `~/.testmation/bin` to your PATH. Downloads take a few
   minutes.
3. **"Later":** the TestMation skills stay unavailable; the agent asks again next time.
4. **Done:** the agent offers to load an exam template right away (next section).

---

## 7. Exam templates

A freshly installed plugin has no template. Two exist, `olm` (OLM) and `azota` (Azota), each with
the exam types Mixed, Mixed - English, HSA and V-ACT. `tm-create` can only make an exam once at
least one template is loaded.

You need not load one first: the agent offers to right after setup, and again when you ask for an
exam on a platform whose template is missing. The table below is for managing templates yourself.

Templates enter the plugin only through the `/tm-template` skill (`/testmation:tm-template` in
Claude Code), never by copying files by hand:

| You say | What happens |
|---|---|
| "load the OLM template" | runs `template add --official olm`: downloads the official OLM template for your plugin version and checks every file against the hashes shipped with the plugin |
| "load the Azota template" | runs `template add --official azota`: the same for Azota |
| "use the OLM template" | sets the active template; new exams follow it until you change it |
| "show the loaded templates" | lists the loaded templates and marks the active one |
| "remove the Azota template" | removes that template from the plugin |

**Which template does the agent use?** Loading a template does not choose it, even when it is the
only one. When you ask for an exam, name the platform, as in "Make an OLM exam from …": the agent
then uses the loaded OLM template. If you name neither OLM nor Azota and no template is chosen, or
two or more loaded templates have the platform you name, the agent first asks "which template?".

**Your own template** can come from a local folder or `.zip`, e.g. an edited official template.
Since the agent follows a template's instructions, it first shows you its source and content and
asks for approval.

**Web prompt sets are not templates.** `tm-template` refuses the `cloud-template/` prompt files
(such as `OLMation.md`) and suggests the same platform's official template. These prompts are kept
as they are and are no longer updated alongside the plugin.

**Storage:** a loaded template is copied into the plugin's `template-to-test/` and saved in
`~/.testmation/templates/`, so it survives plugin updates and is shared by Claude Code and
Antigravity on the same computer.

**Font, font size, margins** come from the Word reference document, not the exam template. Say
"change the font of my exams to Times New Roman" and `tm-template` guides you.

---

## 8. Your first exam

<p align="center">
  <img src="img/README/en/TestMation-Plugin-Step-2-Requests.png" alt="Ask the agent in plain words" width="420">
</p>

1. Save the source exam (PDF, scan, page photos or Word file) anywhere, e.g. `D:/Exams/math.pdf`.
2. No template loaded yet? That's fine: the agent offers to load one (section above).
3. Ask, e.g.: "Make an OLM exam from D:/Exams/math.pdf".
4. The agent does the rest, stopping only when it must ask: reads the source, writes the exam with
   answers and worked solutions, draws figures, builds and checks the Word file, and fixes what the
   check finds.

**Output:** one folder per exam in the exams folder (`~/Documents/TestMation` unless you change the
`projects_root` setting):

| File | What it is |
|---|---|
| the `.docx` file | the Word file to upload to the online exam platform |
| the `.md` file | the text version of the exam, which the agent works on |
| `media/` | the pictures used in the exam |
| `report.md` | what the agent did and what you should check (answers missing from the source, unclear figures, skipped steps) |

**Next:** read `report.md`, then upload the `.docx` file. To change a question, ask ("fix question
12: the answer is B"), or edit the `.docx` in Word and say "I edited it in Word, sync it": the agent
copies your edits back into the `.md` file before changing anything else.

**Other outputs:**

- **Testywhere**: say "Make a Testywhere exam from …". Testywhere has no syntax of its own yet, so
  the exam uses OLM syntax (an OLM template must be loaded). You get an offline `.html` page instead
  of a `.docx` file.
- **LaTeX (ex_test package)**: say "Export this exam to LaTeX" to get a `.tex` file for ex_test 3.1
  (`\choice`, `\choiceTF`, `\shortans`, `\loigiai`, an answer table). `ex_test.sty` is not
  included: put it next to the `.tex` file and compile with pdfLaTeX.

---

## 9. The eleven skills

Each skill can be called directly, but a request like its sample prompt is enough: the agent picks
the skill.

| Skill | What it is for | Sample prompt |
|---|---|---|
| `tm-setup` | First setup: checks the computer, asks, installs what is missing; later, adds optional items | "Set up TestMation on this computer" |
| `tm-setting` | Shows and changes settings (message language, solution detail, numbering, extra outputs, ...) | "Show my TestMation settings" |
| `tm-create` | Makes an OLM or Azota exam from a source in one prompt; edits exams, syncs Word edits, converts to the other platform | "Make an OLM exam from D:/Exams/math.pdf" |
| `tm-doc-scan` | Reads a source file: page images, text to `.txt`, scanned pages, figures cropped to JPEG | "Extract the text of this PDF and crop the figures of page 2" |
| `tm-template` | Loads, lists, shows, removes and chooses exam templates; changes the Word reference document (font, size, margins) | "Load the OLM template and use it" |
| `tm-tex-img` | Draws math and science figures with TikZ, PGFPlots or tkz-tab: a `.tex` source and a `.png` image | "Draw the graph of y = x^2 - 2x with TikZ" |
| `tm-plot` | Draws charts from data with Matplotlib: a `.py` source and a `.png` image | "Draw a bar chart from this score table" |
| `tm-animate` | Makes a `.gif` (or `.mp4` on request) from TeX or Matplotlib frames or from images | "Make a gif of point M moving around the circle" |
| `tm-testywhere` | Turns the `.md` file of a plugin-made exam into a Testywhere page: one offline `.html` file, in test or practice mode | "Make an offline test page from this exam" |
| `tm-testywhere-theme` | Lists, makes, checks, installs and removes Testywhere page themes (the look) | "Make a dark blue theme for Testywhere" |
| `tm-dashboard` | Opens, checks or stops the local web dashboard for exams, settings and themes | "Open the TestMation dashboard" |

### Dashboard

Say "Open the TestMation dashboard" and the agent opens a web page on your computer (no internet needed, nothing is sent out). There you can do most of the work with the mouse instead of commands:

<p align="center">
  <img src="img/README/en/Dashboard-Projects.png" alt="The list of exams and the state of each one" width="400">
  <img src="img/README/en/Dashboard-Project.png" alt="One exam: Sync, Build, Check, source documents and a prompt for the agent" width="400">
</p>

<p align="center">
  <img src="img/README/en/Dashboard-Prompts.png" alt="Run a prompt with the Antigravity CLI or Claude Code CLI from the dashboard" width="400">
  <img src="img/README/en/Dashboard-Theme-Studio.png" alt="Testywhere themes: pick, recolour and package Testywhere themes" width="400">
</p>

- **Exam projects:** every exam in the exams folder, which ones match their Word file, which ones still need a look.
- **One exam:** Sync, Build `.docx`, Check, convert to the other platform, build the Testywhere page; add source files to `raw/` by dragging them in or pasting their paths; read `report.md` and the preview.
- **Run AI prompt:** send a prompt to the Antigravity CLI or Claude Code CLI installed on your computer and watch it work. The `/tm-create`, `/tm-tex-img`, `/tm-plot` and `/tm-animate` buttons combine into a ready-made prompt.
- **Testywhere themes** and **Testywhere settings:** pick a theme, change its colours, check the contrast, choose the language of the test page.
- **Settings:** every setting of the plugin, each one explained. The **EN/VI** button at the bottom switches the dashboard's language.

To make a theme yourself, see the [Theme guide](testywhere/docs/themes.md).

---

## 10. Settings and your data

| Where | What it holds |
|---|---|
| `tm_settings.json` | Settings, in the plugin folder with a copy in `~/.testmation/`. Change them only through `tm-setting` (e.g. "shorter worked solutions", "show TestMation messages in English"), never by hand. |
| `~/.testmation/` | Python environment, installed tools, settings, exam templates and your themes. Updating or reinstalling the plugin does not delete it. |
| Exams folder | Your exams, in `~/Documents/TestMation` by default; change the `projects_root` setting to move it. |

---

## 11. Plugin folder structure

This section is for anyone who wants to explore or change the plugin's source. If you only use the plugin, you can skip it.

```text
plugins/testmation/
├── .claude-plugin/plugin.json      # Plugin manifest (name, version, logo) for Claude Code
├── .antigravity-plugin/plugin.json # Plugin manifest for Antigravity
├── hooks/                          # Claude Code session-start hook: prompts tm-setup until setup is done
├── hooks.json                      # Antigravity session-start hook (must stay at the plugin root)
├── tm.py                           # Launcher: every skill runs `python tm.py <command>`
├── setup/                          # PowerShell script that installs uv and the Python environment
├── pyproject.toml, uv.lock         # Plugin version and the locked Python dependencies
├── config/                         # Default settings, official template hashes, Word reference file
├── skills/                         # 11 skills, one tm-*/SKILL.md each (table in section 9)
├── src/testmation/                 # Python code behind the commands: exams, templates, figures, Testywhere, dashboard
├── dashboard/                      # Web UI (HTML, JS, CSS) of tm-dashboard
├── testywhere/                     # Testywhere page template, built-in themes and theme docs
├── template-to-test/               # Copies of the loaded templates, made at run time (not in git)
├── dev-tests/                      # Test suite and maintainer scripts (maintainer's computer only, not in git)
├── assets/                         # Plugin logo shown in the agent's plugin list
├── img/                            # README logo and illustrations (copied from the repo-root img/)
├── AGENTS.md                       # Technical guide for AI coding agents that edit the plugin
└── README.md                       # User guide (Vietnamese & English)
```

Full tree and the role of every module in `src/testmation/`: [plugin technical guide](AGENTS.md).

---

## 12. Development

For anyone changing the plugin's source. Before you start, read the
[plugin technical guide](AGENTS.md) and the [repository technical guide](../../AGENTS.md): coding
conventions, branch naming and what must never be committed.

**Run from source**, in `plugins/testmation/`:

| Task | Command |
|---|---|
| Run a TestMation command from source | `uv run testmation <command>` |
| Run it through the launcher, exactly as the skills do | `python tm.py <command>` |
| Show the plugin version | `uv run testmation --version` |
| Run the plugin test suite | `uv run pytest` |
| Run the project test suite | `uv run pytest ../../dev-tests/tests` |

**Two test suites**, kept only on the maintainer's computer and not published on GitHub:

- **Plugin** (`plugins/testmation/dev-tests/`): the source code, skills and plugin README, plus the
  maintenance scripts in `dev/` (Word reference file, official template hash index, Testywhere
  preview page).
- **Project** (`dev-tests/` at the repository root): the root README and the official templates in
  `agent-template/`. It runs in the plugin's Python environment.

**Install a development branch (not released yet):**

| For | How |
|---|---|
| Claude Code | `/plugin marketplace add Vyhettien/TestMation#<branch>` |
| Antigravity | `git clone -b <branch> https://github.com/Vyhettien/TestMation`, then `agy plugin install TestMation/plugins/testmation` |
| Official templates | By default, until the `v0.12.23` tag exists, the plugin downloads them from `main`. To load them from the branch under test, set the environment variable `TESTMATION_OFFICIAL_SOURCE` to `https://raw.githubusercontent.com/Vyhettien/TestMation/<branch>` before starting the agent. The hashes are still checked. |

---

## 13. License

The plugin uses two licenses:

- **GNU AGPLv3** ([LICENSE](../../LICENSE)): covers the whole plugin, except the Testywhere themes.
- **SIL Open Font License 1.1 (OFL)**: covers the fonts in the Testywhere themes
  (`testywhere/themes/`). Copyright details for each font are in the `OFL.txt` file in every
  `fonts/` folder.

### Contact

- Email: [xxorleans0@gmail.com](mailto:xxorleans0@gmail.com)
