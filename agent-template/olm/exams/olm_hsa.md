---
template: olm
version: 0.12.23
platform: olm
file: exam
exam: hsa
name: HSA
settings: [numbering, groups, solution_detail, equivalent_question, translation]
---

# Loại đề HSA (`hsa`)

Đề Đánh giá năng lực của ĐHQG Hà Nội (HSA): trọn bộ 150 câu hoặc một số phần, chủ đề do người dùng đưa; câu 4 lựa chọn và câu điền đáp án xen kẽ, kèm câu chùm; không có câu Đúng – Sai. Theo `platform.md`; chỗ file này ghi khác thì theo file này.

## 1. Metadata

Front matter: `exam: hsa`, `name: HSA` (tên trong `template.json`), `settings` là các khóa ở mục 2. Đề sinh ra ghi `exam: hsa` (platform.md mục 1).

## 2. Setting

Setting chỉ đổi trong `settings.json` của mẫu (`testmation config set <khóa> <giá trị>` hoặc skill `tm-setting`), không sửa file này.

| Khóa | Kiểu | Lựa chọn | Mặc định | Tác dụng |
|---|---|---|---|---|
| `numbering` | lựa chọn | 3: `platform`, `continuous`, `per_part` | `platform` | `platform` = `continuous`: đánh lại liên tục từ `Câu 1.` cho cả đề, để OLM không bị nhảy số khi nạp; mã câu theo chủ đề của Phần 3 (`101–117`, `201–217` … `601–650`) cũng được đánh lại liên tục. `per_part`: mỗi `# PHẦN` bắt đầu lại từ `Câu 1.`; mỗi `# PART` của phần Tiếng Anh cũng bắt đầu lại từ `Question 1` (quy ước chung). Một đề gồm nhiều chủ đề của Phần 3 thì các chủ đề nằm chung dưới một tiêu đề `# PHẦN 3`, theo đúng thứ tự của đề gốc, và số câu chạy tiếp qua các chủ đề, không đặt lại giữa hai chủ đề; đề chỉ gồm một chủ đề của Phần 3 (ví dụ chỉ Vật lí) thì bắt đầu từ `Câu 1.`. |
| `groups` | lựa chọn | 3: `platform`, `on`, `off` | `platform` | `platform` = `on`: chùm theo mục 4.3. `off`: tách độc lập, chép lại ngữ liệu chung vào từng câu con; chủ đề Tiếng Anh vẫn luôn bật. |
| `solution_detail` | lựa chọn | 2: `full`, `brief` | `full` | `full`: giải thích chi tiết; câu 4 lựa chọn có 4 dòng `✔`/`✘`; câu điền đáp án có `**Tóm tắt:**`. `brief`: chỉ chốt đáp án và giải thích cốt lõi; bỏ 4 dòng `✔`/`✘`, bỏ dòng `**Tóm tắt:**` và dòng dữ kiện ngay dưới nó. |
| `equivalent_question` | bật/tắt | 2: `true`, `false` | `false` | `true`: thêm khối câu hỏi tương đương (platform.md mục 5.4). `false`: không. |
| `translation` | bật/tắt | 2: `true`, `false` | `true` | Chủ đề Tiếng Anh. `true`: lời giải có `**Dịch:**` và dẫn chứng ngữ pháp, logic. `false`: bỏ dòng `**Dịch:**`, giữ dẫn chứng. |

Không áp dụng: `essay_numeric`, `azota_answer_style`.

## 3. Cấu trúc đề

| Phần | Nội dung | Mã câu ở đề gốc |
|---|---|---|
| Phần 1: Toán học và Xử lí số liệu | 50 câu: 35 câu 4 lựa chọn và 15 câu điền đáp án, xen kẽ nhau | |
| Phần 2: Ngôn ngữ - Văn học | 50 câu, toàn bộ 4 lựa chọn: 25 câu đơn và 5 chùm đọc hiểu, mỗi chùm 5 câu | |
| Phần 3: Khoa học (chọn 3 trong 5 chủ đề) | Vật lí, Hóa học, Sinh học có câu điền đáp án xen kẽ và chùm 3 câu; Lịch sử, Địa lí | Vật lí `101–117`, Hóa học `201–217`, Sinh học `301–317`, Lịch sử `401–417`, Địa lí `501–517` |
| Phần 3: Tiếng Anh (thay cho Khoa học) | 35 câu đơn và 3 chùm, mỗi chùm 5 câu | `601–650` |

- Tiêu đề phần viết hoa theo tên phần của đề gốc, số Ả Rập, ví dụ `# PHẦN 1: TOÁN HỌC VÀ XỬ LÍ SỐ LIỆU`, `# PHẦN 3: KHOA HỌC`.
- Đề làm phần Tiếng Anh thay cho Khoa học thì tiêu đề là `# PHẦN 3: TIẾNG ANH`, rồi tới các `# PART [STT]: [Lời dẫn đề gốc]` của chủ đề này (mục 4.4 – 4.7). Đề nguồn có cả hai lựa chọn thì giữ thứ tự của đề gốc, với `# PHẦN 3: KHOA HỌC` và `# PHẦN 3: TIẾNG ANH`.
- Câu 4 lựa chọn và câu điền đáp án giữ **đúng thứ tự xen kẽ như đề gốc**, không gom câu điền đáp án thành một phần riêng.
- Dòng chủ đề, dòng tiểu mục của đề gốc (ví dụ `1.1. TIẾNG VIỆT`, `Chủ đề Vật lí có 17 câu hỏi từ 101 đến 117`) không chép, như dòng hướng dẫn của phần; số câu không đặt lại ở các dòng đó.
- Số câu: `numbering` (mục 2).

## 4. Bố cục

Mỗi dòng trong các khung ```markdown của file này là một đoạn; khi viết file `.md`, cách hai đoạn bằng một dòng trống (trừ các dòng của một bảng hoặc một khối mã).

Mỗi dòng của mẫu là một đoạn; `[...]` là chỗ điền; lời giải viết ở mức `full`. Tiêu đề phần theo tên phần của đề gốc: `# PHẦN 1: TOÁN HỌC VÀ XỬ LÍ SỐ LIỆU`, `# PHẦN 2: NGÔN NGỮ - VĂN HỌC`, `# PHẦN 3: KHOA HỌC` hoặc `# PHẦN 3: TIẾNG ANH`. Câu 4 lựa chọn (4.1) và câu điền đáp án (4.2) xen kẽ dưới cùng một tiêu đề phần, đúng thứ tự đề gốc.

### 4.1 Câu 4 lựa chọn

```markdown
# PHẦN 1: TOÁN HỌC VÀ XỬ LÍ SỐ LIỆU
## **Câu [STT].** [Nội dung câu hỏi]
[Ảnh, bảng số liệu của câu, nếu có]
**[A]{.underline}.** [Phương án A, đúng]
**B.** [Phương án B]
**C.** [Phương án C]
**D.** [Phương án D]
**[HDG] Giải thích:**
[Các bước làm, dẫn chứng]
**✔** “[Phương án A]”: **ĐÚNG.** [Lý do]
**✘** “[Phương án B]”: **SAI.** [Lý do]
**✘** “[Phương án C]”: **SAI.** [Lý do]
**✘** “[Phương án D]”: **SAI.** [Lý do]
```

`brief`: bỏ 4 dòng `✔`/`✘`.

### 4.2 Câu điền đáp án

```markdown
## **Câu [STT].** [Nội dung câu hỏi, giữ nguyên hướng dẫn đơn vị, làm tròn của đề gốc]
[Ảnh hình vẽ, biểu đồ, phổ IR, phả hệ nếu có]
**Trả lời:** [[Giá trị đúng||Cách ghi tương đương]]
**[HDG] Giải thích:**
**Tóm tắt:**
[Dữ kiện → Cần tìm]
[Công thức và các bước biến đổi]
$$[Công thức chính, đặt riêng một dòng]$$
[Thay số, chốt đáp án]
```

`brief`: bỏ dòng `**Tóm tắt:**` và dòng dữ kiện ngay dưới nó.

### 4.3 Câu chùm ngữ cảnh

Đọc hiểu Văn và Tiếng Anh có chùm 5 câu; Toán và Khoa học có chùm 3 câu.

```markdown
**[DIV][FIX]**
**Dựa vào thông tin cung cấp dưới đây để trả lời các câu hỏi từ [X] đến [Y].**
[Toàn văn đoạn trích, ngữ cảnh khoa học, bản đồ, sơ đồ quy trình; mỗi đoạn một đoạn]
::: {custom-style="TM Right"}
*(Nguồn: [Tên nguồn, nếu có])*
:::
## **Câu [X].** [Nội dung câu hỏi con thứ nhất]
**A.** [Phương án A]
**B.** [Phương án B]
**[C]{.underline}.** [Phương án C, đúng]
**D.** [Phương án D]
**[HDG] Giải thích:**
[Dẫn chứng từ ngữ liệu hoặc các bước làm]
**✘** “[Phương án A]”: **SAI.** [Lý do]
**✘** “[Phương án B]”: **SAI.** [Lý do]
**✔** “[Phương án C]”: **ĐÚNG.** [Lý do]
**✘** “[Phương án D]”: **SAI.** [Lý do]
## **Câu [X + 1].** [Nội dung câu hỏi con thứ hai, 4 lựa chọn hoặc điền đáp án]
[...]
**[ONE]**
```

- `[X]`, `[Y]` trong dòng dẫn là số câu đầu và cuối của chùm, theo số đang dùng. Dòng dẫn luôn là một đoạn riêng, in đậm, ngay dưới thẻ mở; câu mẫu trên chỉ dùng khi đề gốc không có lời dẫn (mục 6).
- Câu con của chùm có thể là câu 4 lựa chọn hoặc câu điền đáp án, theo đúng thứ tự của đề gốc.
- `groups: off`: không dùng khối này (mục 2).

### 4.4 PHẦN 3 Tiếng Anh: câu đơn

```markdown
# PHẦN 3: TIẾNG ANH
# PART [STT]: [Lời dẫn đề gốc]
## **Question [STT].** [Nội dung câu hỏi]
**[A]{.underline}.** [Phương án A, đúng]
**B.** [Phương án B]
**C.** [Phương án C]
**D.** [Phương án D]
**[HDG] Giải thích:**
**Dịch:** [Bản dịch tiếng Việt của câu]
[Dẫn chứng ngữ pháp, ngữ nghĩa]
**✔** “[Phương án A]”: **ĐÚNG.** [Lý do]
**✘** “[Phương án B]”: **SAI.** [Lý do]
**✘** “[Phương án C]”: **SAI.** [Lý do]
**✘** “[Phương án D]”: **SAI.** [Lý do]
```

Mục 4.4 – 4.7: `brief` bỏ 4 dòng `✔`/`✘`; `translation: false` bỏ dòng `**Dịch:**`. Tiêu đề `# PHẦN 3: TIẾNG ANH` viết một lần, trước PART đầu tiên.

### 4.5 PHẦN 3 Tiếng Anh: bài đục lỗ (cloze text)

```markdown
# PART [STT]: [Lời dẫn đề gốc, khoảng số chỗ trống from 1 to 5]
**[DIV][FIX]**
[Bài đọc với chỗ trống đã đánh lại: … (1) ______ … (2) ______ …]
## **Question [STT].** [Trích nguyên câu chứa chỗ trống (1)]
**[A]{.underline}.** [Phương án A, đúng]
**B.** [Phương án B]
**C.** [Phương án C]
**D.** [Phương án D]
**[HDG] Giải thích:**
**Dịch:** [Bản dịch tiếng Việt trọn câu, **từ điền vào** in đậm]
[Dẫn chứng ngữ pháp, ngữ nghĩa]
**✔** “[Phương án A]”: **ĐÚNG.** [Lý do]
**✘** “[Phương án B]”: **SAI.** [Lý do]
**✘** “[Phương án C]”: **SAI.** [Lý do]
**✘** “[Phương án D]”: **SAI.** [Lý do]
## **Question [STT + 1].** [Trích nguyên câu chứa chỗ trống (2)]
[...]
**[ONE]**
```

### 4.6 PHẦN 3 Tiếng Anh: bài đọc hiểu (reading comprehension)

```markdown
# PART [STT]: [Lời dẫn đề gốc]
**[DIV]**
[Bài đọc, mỗi đoạn văn một đoạn; giữ nguyên **từ in đậm**, [từ gạch chân]{.underline}]
::: {custom-style="TM Right"}
*(Adapted from [Tên nguồn, nếu đề gốc có])*
:::
## **Question [STT].** [Nội dung câu hỏi]
**[A]{.underline}.** [Phương án A, đúng]
**B.** [Phương án B]
**C.** [Phương án C]
**D.** [Phương án D]
**[HDG] Giải thích:**
**Dịch:** [Bản dịch tiếng Việt đoạn văn liên quan]
[Câu trích từ bài đọc chứa thông tin trả lời]
**✔** “[Phương án A]”: **ĐÚNG.** [Lý do]
**✘** “[Phương án B]”: **SAI.** [Lý do]
**✘** “[Phương án C]”: **SAI.** [Lý do]
**✘** “[Phương án D]”: **SAI.** [Lý do]
## **Question [STT + 1].** [...]
[...]
**[ONE]**
```

### 4.7 PHẦN 3 Tiếng Anh: câu sắp xếp hội thoại

```markdown
# PART [STT]: [Lời dẫn đề gốc]
## **Question [STT].** [Lời dẫn của câu, nếu đề gốc có]
a. [Lời thoại thứ nhất]
b. [Lời thoại thứ hai]
c. [Lời thoại thứ ba]
**[A]{.underline}.** [Thứ tự đúng, ví dụ b – a – c]
**B.** [Thứ tự khác]
**C.** [Thứ tự khác]
**D.** [Thứ tự khác]
**[HDG] Giải thích:**
**Dịch:** [Bản dịch tiếng Việt đoạn hội thoại theo thứ tự đúng]
[Dẫn chứng logic nối câu]
**✔** “[Thứ tự ở phương án A]”: **ĐÚNG.** [Lý do]
**✘** “[Thứ tự ở phương án B]”: **SAI.** [Lý do]
**✘** “[Thứ tự ở phương án C]”: **SAI.** [Lý do]
**✘** “[Thứ tự ở phương án D]”: **SAI.** [Lý do]
```

## 5. Quy ước

- **Nhãn (`HSA-01`):** `Câu hỏi 01` của đề gốc đổi thành `## **Câu 1.**` (dấu chấm, không dùng `Câu 1:`); câu Tiếng Anh dùng `## **Question [STT].**`. Phương án `(A)` … `(D)` đổi thành `**A.**` … `**D.**`; phương án đúng `**[A]{.underline}.**`.
- **Câu điền đáp án (`HSA-02`):** bỏ ô chữ nhật xám dùng để điền đáp án của đề gốc (không giữ ảnh ô xám); giữ nguyên hướng dẫn về đơn vị, cách làm tròn trong câu hỏi; chốt bằng `**Trả lời:** [[Giá trị đúng||Cách ghi tương đương]]`, không ghi đơn vị trong `[[...]]`. Ví dụ: `[[2,5||2.5]]`, `[[1/2||0,5||0.5]]`, `[[136650]]`.
- **Chủ đề Tiếng Anh:** các nhóm câu nằm dưới `# PHẦN 3: TIẾNG ANH`, mỗi nhóm một `# PART [STT]: [Lời dẫn đề gốc]`. Bài đục lỗ (cloze text): `**[DIV][FIX]**` … `**[ONE]**`, chỗ trống trong bài đọc đánh lại `(1)` … `(5)`, câu con trích nguyên câu chứa chỗ trống (`OLM-06`). Bài đọc hiểu: `**[DIV]**` … `**[ONE]**`. Câu sắp xếp hội thoại giữ nhãn `a.`, `b.`, `c.`. Dòng `**Dịch:**`: theo `translation` (mục 2).
- **Công thức:** dùng đồng bộ ở Toán, Vật lí, Hóa học, Sinh học (đề bài, phương án, `**Tóm tắt:**`, lời giải và 4 dòng `✔`/`✘`), kể cả xác suất và công thức hóa học (`\mathrm{..}`, không dùng `\ce{}`). Không dùng ở chữ thường, năm, thời gian, và ở Ngữ văn, Tiếng Anh. Địa lí, Lịch sử: số liệu, tỉ lệ phần trăm, năm trong đề và trong bảng viết như đề gốc, không dùng `$..$`; chỉ phép tính trong lời giải (ví dụ tính tỉ lệ, tốc độ tăng trưởng) viết bằng `$..$`, vì quy tắc đi theo nội dung, không theo tên môn.
- **Ảnh:** giữ ảnh đồ thị, hình học, mạch điện, phổ IR, phả hệ, biểu đồ, bản đồ của câu hỏi; bỏ logo HSA, chân trang bản quyền và ô xám điền đáp án.

## 6. Quy tắc riêng

- Câu điền đáp án của HSA **không bị giới hạn 4 ký tự** (khác `OLM-05`, platform.md mục 6): nhận số nguyên, số thập phân dài, phân số và nhiều cách ghi tương đương.
- Khoảng nhảy giữa các mã chủ đề của Phần 3 (ví dụ `117` sang `201`) là cách đánh mã của HSA, không phải số câu bị lệch: chỉ đánh lại số, không đặt `**[???]**`.
- **Bảo toàn ngữ liệu (`HSA-03`):** giữ nguyên văn đoạn trích văn học, ngữ cảnh khoa học, bài đọc Tiếng Anh, bảng số liệu, biểu đồ, bản đồ và nguồn trích dẫn; tuyệt đối không tóm tắt hay cắt ngắn. Đề gốc có lời dẫn chùm riêng (ví dụ `Đọc đoạn trích dưới đây và trả lời các câu hỏi từ 71 đến 75.`, `Dựa vào bản đồ dưới đây và kiến thức đã học, trả lời các câu hỏi từ 515 đến 517.`) thì giữ nguyên chữ đó, chỉ sửa khoảng số theo số đang dùng.

## 7. Bảng kiểm và lỗi

### 7.1 Bảng kiểm

- [ ] Đủ câu của các phần, chủ đề được đưa; số câu đúng `numbering`; ngữ liệu chùm và nguồn trích dẫn giữ nguyên văn.
- [ ] Mọi phương án đã đổi từ `(A)` … `(D)` sang `A.` … `D.`; mọi nhãn `Câu hỏi 01` đã đổi sang `## **Câu [STT].**`.
- [ ] Mọi câu điền đáp án đã bỏ ô xám và có `**Trả lời:** [[...]]`, không ghi đơn vị trong `[[...]]`.
- [ ] Câu 4 lựa chọn và câu điền đáp án đúng thứ tự xen kẽ của đề gốc; không có câu Đúng – Sai.
- [ ] Chùm có `**[DIV]**` hoặc `**[DIV][FIX]**` và `**[ONE]**`; dòng dẫn ghi đúng khoảng số câu; bài đục lỗ Tiếng Anh đánh lại `(1)` … `(5)`.
- [ ] Ảnh không còn logo HSA, chân trang, ô xám.

### 7.2 Bảng lỗi

| Mã | Lỗi | Cách sửa |
|---|---|---|
| `HSA-01` | Còn nhãn `(A)` … `(D)` hoặc `Câu hỏi 01` | Đổi sang `## **Câu [STT].**` và `**A.**` … `**D.**` |
| `HSA-02` | Còn ảnh ô xám điền đáp án, hoặc ghi đơn vị trong `[[...]]` | Bỏ ô xám; dùng `**Trả lời:** [[...]]` không kèm đơn vị |
| `HSA-03` | Tự ý tóm tắt, cắt ngắn ngữ liệu của chùm 3 – 5 câu | Giữ nguyên văn đoạn trích, ngữ cảnh |

Các lỗi khác theo platform.md mục 7.2 (trừ giới hạn 4 ký tự của `OLM-05`, không áp dụng cho câu điền đáp án HSA).
