---
template: azota
version: 0.12.23
platform: azota
file: exam
exam: hsa
name: HSA
settings: [numbering, groups, solution_detail, equivalent_question, azota_answer_style, translation]
---

# Loại đề HSA (`hsa`)

Đề Đánh giá năng lực của ĐHQG Hà Nội (HSA): 150 câu, gồm câu trắc nghiệm bốn lựa chọn và câu điền đáp án đặt xen kẽ nhau, kèm câu hỏi chùm; không có câu Đúng–Sai. Chỗ nào file này nói khác `platform.md` thì theo file này.

## 1. Metadata

Front matter: `exam: hsa`, `name` theo `template.json`, `settings` là các khóa của mục 2. Đề sinh ra ghi `exam: hsa` (platform.md mục 1).

## 2. Setting

Setting chỉ đổi trong `settings.json` của mẫu (`testmation config set <khóa> <giá trị>` hoặc skill `tm-setting`), không sửa mẫu.

| Khóa | Kiểu | Lựa chọn | Mặc định | Tác dụng |
|---|---|---|---|---|
| `numbering` | chuỗi | 3: `platform`, `per_part`, `continuous` | `platform` | `platform`, `per_part`: đặt lại theo từng phần (mục 3.2). `continuous`: liên tục từ `Câu 1` trong cả đề |
| `groups` | chuỗi | 3: `platform`, `on`, `off` | `platform` | `on`: giữ nguyên cụm `# Câu hỏi chùm [STT].` (phần tiếng Anh dùng `# PART [STT]: ...`), tên nhóm không trùng. `platform`, `off`: tách độc lập, chép lại ngữ liệu chung vào từng câu con; phần tiếng Anh vẫn luôn dùng `# PART [STT]` |
| `solution_detail` | chuỗi | 2: `full`, `brief` | `full` | `full`: phần giải thích chi tiết, bốn dòng `✔`/`✘` ở câu bốn lựa chọn, `**Tóm tắt:**` ở câu điền đáp án. `brief`: chỉ chốt đáp án và giải thích cốt lõi; bỏ bốn dòng `✔`/`✘`, bỏ dòng `**Tóm tắt:**` và dòng dữ kiện ngay dưới nó |
| `equivalent_question` | bool | 2: `true`, `false` | `false` | `true`: thêm khối câu hỏi tương đương (platform.md mục 5.4) |
| `azota_answer_style` | số | 2: `1`, `2` | `1` | Câu bốn lựa chọn. `1`: dòng `Đáp án: A`. `2`: phương án đúng viết `\***A.**`, bỏ dòng `Đáp án: A`. Câu điền đáp án luôn có dòng `Đáp án:` |
| `translation` | bool | 2: `true`, `false` | `true` | Câu tiếng Anh (Phần 3 tự chọn). `true`: lời giải có `**Dịch:**` rồi dẫn chứng ngữ pháp hoặc logic. `false`: bỏ dòng `**Dịch:**`, giữ dẫn chứng |

Mặc định: theo quy ước chung (đặt lại theo phần, tắt câu chùm). Bộ quy tắc gốc khuyên đánh số liên tục từ `Câu 1` trong cả đề (tránh nhảy số khi nạp lên Azota) và bật câu chùm cho loại đề này: muốn vậy thì đặt `numbering: continuous`, `groups: on`.

Không áp dụng: `essay_numeric`.

## 3. Cấu trúc đề

### 3.1 Phần và tiêu đề

- **Phần 1: Toán học và Xử lí số liệu**: 50 câu, gồm 35 câu bốn lựa chọn và 15 câu điền đáp án, xen kẽ nhau.
- **Phần 2: Ngôn ngữ - Văn học**: 50 câu, gồm 25 câu đơn và 5 chùm đọc hiểu × 5 câu; toàn bộ là câu bốn lựa chọn.
- **Phần 3: Khoa học** (thí sinh chọn 3 trong 5 chủ đề; mã câu của đề gốc: Vật lí `101–117`, Hóa học `201–217`, Sinh học `301–317`, Lịch sử `401–417`, Địa lí `501–517`; Vật lí, Hóa học, Sinh học có xen câu điền đáp án và chùm 3 câu) **hoặc Tiếng Anh** (mã `601–650`: 35 câu đơn và 3 chùm × 5 câu).
- Tiêu đề phần dùng số `1`, `2`, `3` và tên phần của đề gốc, viết hoa: `# PHẦN 1: TOÁN HỌC VÀ XỬ LÍ SỐ LIỆU`, `# PHẦN 2: NGÔN NGỮ - VĂN HỌC`, `# PHẦN 3: KHOA HỌC`.
- Đề làm phần Tiếng Anh thay cho Khoa học thì tiêu đề là `# PHẦN 3: TIẾNG ANH`, rồi tới các tiêu đề `# PART [STT]: ...` (mục 6.4). Đề nguồn có cả hai lựa chọn thì giữ thứ tự của đề gốc, với `# PHẦN 3: KHOA HỌC` và `# PHẦN 3: TIẾNG ANH`.
- Câu bốn lựa chọn và câu điền đáp án giữ đúng thứ tự xen kẽ như đề gốc; không tách câu điền đáp án sang một phần riêng.
- Dòng chủ đề, dòng tiểu mục của đề gốc (ví dụ `1.1. TIẾNG VIỆT`, `Chủ đề Vật lí có 17 câu hỏi từ 101 đến 117`) không chép, như dòng hướng dẫn của phần; số câu không đặt lại ở các dòng đó.

### 3.2 Đánh số

- Đặt lại theo từng phần: mỗi `# PHẦN` bắt đầu lại từ `Câu 1`; mỗi `# PART` của phần Tiếng Anh cũng bắt đầu lại từ `Question 1` (quy ước chung). Bộ quy tắc gốc đặt lại theo từng Phần / Chủ đề khi mỗi phần, mỗi chủ đề là một file riêng: đề chỉ gồm một chủ đề của Phần 3 (ví dụ chỉ Vật lí) cũng bắt đầu từ `Câu 1`.
- Một đề gồm nhiều chủ đề của Phần 3 thì các chủ đề nằm chung dưới một tiêu đề `# PHẦN 3` (mẫu không có tiêu đề riêng cho chủ đề), theo đúng thứ tự của đề gốc, và số câu chạy tiếp qua các chủ đề, không đặt lại giữa hai chủ đề.
- Mã câu theo chủ đề của Phần 3 (`101–117`, `201–217` … `601–650`) không giữ: đánh lại theo `numbering`. Mã câu nhảy giữa hai chủ đề là bình thường, không phải câu thiếu; chỉ khi thiếu câu thật trong cùng một chủ đề mới đánh dấu `**[???]**` như chỗ số câu bị nhảy (platform.md mục 5.7).

## 4. Bố cục

Mỗi dòng trong các khung ```markdown của file này là một đoạn; khi viết file `.md`, cách hai đoạn bằng một dòng trống (trừ các dòng của một bảng hoặc một khối mã).

Chữ trong `[...]` là chỗ điền nội dung. Mỗi mẫu viết ở Cách 1, lời giải đầy đủ, `translation: true`; dòng dưới mẫu nêu cách viết theo setting khác.

### 4.1 Câu bốn lựa chọn

```markdown
# PHẦN 1: TOÁN HỌC VÀ XỬ LÍ SỐ LIỆU
## **Câu [STT]:** [Nội dung câu hỏi, giữ nguyên đồ thị, bảng số liệu nếu có]
[Ảnh đồ thị hoặc bảng số liệu nếu có]
**A.** [Phương án A, đổi từ (A)]
**B.** [Phương án B, đổi từ (B)]
**C.** [Phương án C, đổi từ (C)]
**D.** [Phương án D, đổi từ (D)]
**Lời giải**
Đáp án: A
**Giải thích:**
[Các bước giải, dẫn chứng]
**✔** “[Phương án A]”: **ĐÚNG.** [Lý do]
**✘** “[Phương án B]”: **SAI.** [Lý do]
**✘** “[Phương án C]”: **SAI.** [Lý do]
**✘** “[Phương án D]”: **SAI.** [Lý do]
```

Cách 2: phương án đúng viết `\***A.** [Phương án A]` và bỏ dòng `Đáp án: A`. `brief`: bỏ bốn dòng `✔`/`✘`. Câu của Phần 2, Phần 3 viết như trên, dưới `# PHẦN 2: NGÔN NGỮ - VĂN HỌC`, `# PHẦN 3: KHOA HỌC`.

### 4.2 Câu điền đáp án

```markdown
## **Câu [STT]:** [Nội dung câu hỏi, giữ nguyên hướng dẫn đơn vị, làm tròn của đề gốc]
[Ảnh hình vẽ, biểu đồ, phổ IR, phả hệ nếu có]
**Lời giải**
Đáp án: [Giá trị đúng] | [Biến thể tương đương]
**Tóm tắt:**
[Dữ kiện → Cần tìm]
**Giải thích:**
[Công thức và các bước biến đổi]
$$[Công thức căn giữa]$$
[Thay số, chốt đáp án]
```

Ở cả hai cách đều có dòng `Đáp án:`. `brief`: bỏ dòng `**Tóm tắt:**` và dòng dữ kiện ngay dưới nó.

### 4.3 Câu hỏi chùm ngữ cảnh (`groups: on`)

```markdown
# Câu hỏi chùm [STT].
**Dựa vào thông tin cung cấp dưới đây để trả lời các câu hỏi từ [X] đến [Y].**
[Toàn văn đoạn trích, ngữ cảnh khoa học, bản đồ hoặc sơ đồ quy trình; mỗi đoạn một dòng]
::: {custom-style="TM Right"}
*(Nguồn: [Tên nguồn nếu có])*
:::
## **Câu [X]:** [Nội dung câu hỏi con 1]
**A.** [Phương án A]
**B.** [Phương án B]
**C.** [Phương án C]
**D.** [Phương án D]
**Lời giải**
Đáp án: A
**Giải thích:**
[Dẫn chứng từ ngữ liệu hoặc các bước giải]
**✔** “[Phương án A]”: **ĐÚNG.** [Lý do]
**✘** “[Phương án B]”: **SAI.** [Lý do]
**✘** “[Phương án C]”: **SAI.** [Lý do]
**✘** “[Phương án D]”: **SAI.** [Lý do]
## **Câu [X + 1]:** [Nội dung câu hỏi con 2]
[Câu bốn lựa chọn hoặc câu điền đáp án, theo thứ tự của đề gốc]
```

`groups: off` (mặc định), hoặc nhóm có câu đơn đứng sau trong cùng phần: không có tiêu đề nhóm và dòng lời dẫn; chép toàn văn ngữ liệu chung vào từng câu con, ngay dưới tiêu đề câu.

### 4.4 Tiếng Anh: PART câu đơn

Dùng cho `Sentence completion`, `Synonyms`, `Antonyms`, `Dialogue completion`, `Sentence rewriting`, `Sentence combination`, `Logical thinking`. Với mọi mẫu tiếng Anh (mục 4.4 … 4.7): Cách 2 và `brief` như mục 4.1; `translation: false` bỏ dòng `**Dịch:**`.

```markdown
# PHẦN 3: TIẾNG ANH
# PART [STT]: [Lời dẫn của đề gốc]
## **Question [STT].** [Nội dung câu hỏi]
**A.** [Phương án A]
**B.** [Phương án B]
**C.** [Phương án C]
**D.** [Phương án D]
**Lời giải**
Đáp án: A
**Giải thích:**
**Dịch:** [Bản dịch tiếng Việt của câu]
[Dẫn chứng ngữ pháp hoặc logic]
**✔** “[Phương án A]”: **ĐÚNG.** [Lý do]
**✘** “[Phương án B]”: **SAI.** [Lý do]
**✘** “[Phương án C]”: **SAI.** [Lý do]
**✘** “[Phương án D]”: **SAI.** [Lý do]
```

### 4.5 Tiếng Anh: PART `Cloze text`

```markdown
# PART [STT]: [Lời dẫn của đề gốc] ... numbered blanks from 1 to 5.
[Bài đọc với chỗ trống đã đặt lại số: ... (1) ______ ... (2) ______ ...]
## **Question [STT].** [Trích nguyên câu chứa chỗ trống (1)]
**A.** [Phương án A]
**B.** [Phương án B]
**C.** [Phương án C]
**D.** [Phương án D]
**Lời giải**
Đáp án: A
**Giải thích:**
**Dịch:** [Bản dịch tiếng Việt hoàn chỉnh của câu, **từ điền vào** in đậm]
[Dẫn chứng ngữ pháp, ngữ nghĩa]
**✔** “[Phương án A]”: **ĐÚNG.** [Lý do]
**✘** “[Phương án B]”: **SAI.** [Lý do]
**✘** “[Phương án C]”: **SAI.** [Lý do]
**✘** “[Phương án D]”: **SAI.** [Lý do]
```

### 4.6 Tiếng Anh: PART `Dialogue arrangement`

```markdown
# PART [STT]: [Lời dẫn của đề gốc]
## **Question [STT].** [Lời dẫn riêng của câu, nếu đề gốc có]
a. [Câu lẻ a]
b. [Câu lẻ b]
c. [Câu lẻ c]
**A.** [Thứ tự A, ví dụ b – a – c]
**B.** [Thứ tự B]
**C.** [Thứ tự C]
**D.** [Thứ tự D]
**Lời giải**
Đáp án: A
**Giải thích:**
**Dịch:** [Bản dịch tiếng Việt hoàn chỉnh theo thứ tự đúng]
[Dẫn chứng logic nối câu]
**✔** “[Phương án A]”: **ĐÚNG.** [Lý do]
**✘** “[Phương án B]”: **SAI.** [Lý do]
**✘** “[Phương án C]”: **SAI.** [Lý do]
**✘** “[Phương án D]”: **SAI.** [Lý do]
```

Đề gốc có dòng nguồn (`(Adapted from ...)`) thì viết sau câu lẻ cuối cùng, trước phương án A, căn phải, in nghiêng.

### 4.7 Tiếng Anh: PART `Reading comprehension`

```markdown
# PART [STT]: [Lời dẫn của đề gốc]
::: {custom-style="TM Center"}
**[TIÊU ĐỀ BÀI ĐỌC]**
:::
[Bài đọc, mỗi đoạn một dòng; giữ nguyên **từ in đậm**, [từ gạch chân]{.underline}, ký hiệu [I] … [IV]]
::: {custom-style="TM Right"}
*(Adapted from [Tên nguồn])*
:::
## **Question [STT].** [Nội dung câu hỏi]
**A.** [Phương án A]
**B.** [Phương án B]
**C.** [Phương án C]
**D.** [Phương án D]
**Lời giải**
Đáp án: A
**Giải thích:**
**Dịch:** [Bản dịch tiếng Việt đoạn văn liên quan]
[Trích câu chứa thông tin trả lời từ bài đọc]
**✔** “[Phương án A]”: **ĐÚNG.** [Lý do]
**✘** “[Phương án B]”: **SAI.** [Lý do]
**✘** “[Phương án C]”: **SAI.** [Lý do]
**✘** “[Phương án D]”: **SAI.** [Lý do]
```

### 4.8 Bảng số liệu

Dòng tên bảng, dòng đơn vị, dòng nguồn chỉ viết khi đề gốc có, chép đúng chữ của đề gốc.

```markdown
::: {custom-style="TM Center"}
**[TÊN BẢNG]**
:::
::: {custom-style="TM Right"}
*(Đơn vị: [đơn vị])*
:::
| **[Cột 1]** | **[Cột 2]** |
| :---: | :---: |
| **[Hàng 1]** | [Dữ liệu] |
::: {custom-style="TM Right"}
*(Nguồn: [Tên nguồn])*
:::
```

### 4.9 Câu hỏi tương đương (`equivalent_question: true`)

Đặt ngay sau dòng cuối của lời giải, chỉ ở câu có tính toán hoặc có cách giải tổng quát. Câu tiếng Anh: "công thức" là cấu trúc câu, viết bằng chữ thường, không có dòng `$$..$$` và dòng `**Cách ngắn gọn:**`.

```markdown
**Hướng dẫn giải các câu tương đương**
**Cách thông thường:** [Dữ kiện có sẵn và dữ kiện cần tính; công thức cần dùng; các bước giải; cạm bẫy khi đọc đề]
$$[Công thức chính, nếu câu có]$$
**Cách ngắn gọn:** [Cách giải ngắn hơn, chỉ khi thật sự có]
```

## 5. Quy ước

- Công thức: viết đồng bộ cho mọi công thức, biểu thức, biến số, phân số, lũy thừa, tích phân, xác suất, công thức hóa học ở Toán, Vật lí, Hóa học, Sinh học, trong cả đề bài, phương án, `**Tóm tắt:**`, `**Giải thích:**` và bốn dòng `✔`/`✘`. Không dùng công thức cho chữ thường, năm, thời gian, và cho phần Ngữ văn, Tiếng Anh.
- Địa lí, Lịch sử: số liệu, tỉ lệ phần trăm, năm trong đề và trong bảng viết như đề gốc, không dùng `$...$`; chỉ phép tính trong lời giải (ví dụ tính tỉ lệ, tốc độ tăng trưởng) viết bằng `$...$`, vì quy tắc đi theo nội dung, không theo tên môn.
- Công thức hóa học dùng `\mathrm{...}`, không dùng `\ce{}`; ký hiệu khác theo quy tắc chung của plugin.
- Hình ảnh: lấy đồ thị, hình học, mạch điện, phổ IR, phả hệ, biểu đồ, bản đồ; bỏ logo HSA, chân trang bản quyền, ô chữ nhật xám để điền đáp án.

## 6. Quy tắc riêng

### 6.1 Chuẩn hóa nhãn của đề gốc (`HSA-01`)

Đề gốc HSA dùng phương án `(A)`, `(B)`, `(C)`, `(D)` và nhãn câu `Câu hỏi 01`. Bắt buộc đổi về nhãn chuẩn để Azota nhận đúng: nhãn câu thành `## **Câu [STT]:**` (câu tiếng Anh: `## **Question [STT].**`), đủ dấu `:`; phương án `(A)` … `(D)` thành `**A.**` … `**D.**` (Cách 2: phương án đúng viết `\***A.**`).

### 6.2 Câu điền đáp án (`HSA-02`)

Dạng trả lời ngắn của HSA, nằm xen kẽ trong Phần 1 và Phần 3; không có phương án A–D, đề gốc có ô chữ nhật xám để điền.

- Bỏ ô chữ nhật xám của đề gốc (không đưa ảnh ô xám vào đề).
- Giữ nguyên yêu cầu về đơn vị, cách làm tròn của đề gốc trong nội dung câu.
- Ở cả hai cách đánh dấu, luôn có `**Lời giải**` và dòng `Đáp án: [giá trị] | [biến thể]`.
- Dòng `Đáp án:` không ghi đơn vị; được nhiều ký tự (Azota thi trực tuyến nhận đáp án dài; giới hạn 4 ký tự của Mixed không áp dụng), ví dụ `Đáp án: 136650`, `Đáp án: 2,5 | 2.5`, `Đáp án: 1/2 | 0,5 | 0.5`. Các biến thể ngăn bằng ` | `.

### 6.3 Câu hỏi chùm ngữ cảnh

- Chùm đọc hiểu Văn, Anh có 5 câu; chùm Toán, Khoa học có 3 câu. Ngữ liệu chung (đoạn trích, ngữ cảnh khoa học, bản đồ, sơ đồ quy trình) chép toàn văn, mỗi đoạn một dòng.
- Khoảng câu `từ [X] đến [Y]` trong lời dẫn khớp với số câu đã đánh lại.
- Câu con của chùm có thể là câu bốn lựa chọn hoặc câu điền đáp án, theo đúng thứ tự của đề gốc.

### 6.4 Phần tiếng Anh (Phần 3 tự chọn)

Viết theo platform.md mục 5.6; điểm riêng của HSA:

- Mỗi nhóm dùng `# PART [STT]: [Lời dẫn của đề gốc]`, theo các nhóm của đề: `Sentence completion`, `Synonyms`, `Antonyms`, `Dialogue completion`, `Dialogue arrangement`, `Sentence rewriting`, `Sentence combination`, `Cloze text`, `Reading comprehension 1`, `Reading comprehension 2`, `Logical thinking`. Câu: `## **Question [STT].**`.
- `Cloze text` (mục 4.5): đặt lại chỗ trống `(1)` … `(5)` trong bài đọc và trích nguyên câu chứa chỗ trống vào câu con (`AZO-05`).
- `Reading comprehension 1`, `Reading comprehension 2`: mục 4.7; các nhóm câu đơn còn lại: mục 4.4.
- `Dialogue arrangement` (mục 4.6): các câu lẻ giữ dạng `a.`, `b.`, `c.`; không dùng `a)`, `b)`, để Azota không nhận nhầm sang câu Đúng–Sai (`HSA-01`, `AZO-05`).

### 6.5 Bảo toàn ngữ liệu (`HSA-03`)

Giữ nguyên văn đoạn trích văn học, ngữ cảnh khoa học, bài đọc tiếng Anh, bảng số liệu, biểu đồ, Atlat và bản đồ. Tuyệt đối không tóm tắt hay cắt ngắn ngữ liệu của chùm 3–5 câu.

## 7. Bảng kiểm và lỗi

### 7.1 Bảng kiểm

- [ ] Đủ câu của các phần, chủ đề có trong đề; đánh số đúng `numbering` (mặc định đặt lại theo phần); bảo toàn toàn văn ngữ liệu chùm và nguồn trích dẫn.
- [ ] Mọi phương án đã đổi từ `(A)` … `(D)` sang `A.` … `D.`; không còn nhãn `Câu hỏi 01`.
- [ ] Mọi câu điền đáp án đã bỏ ô xám và có `**Lời giải**` cùng dòng `Đáp án: ...` không ghi đơn vị.
- [ ] Nhãn Azota nhất quán, không trộn Cách 1 và Cách 2; tên chùm duy nhất; bài `Cloze text` đã đặt lại `(1)` … `(5)`; bài sắp xếp dùng `a.`, `b.`; dòng `**Dịch:**` đúng `translation`.
- [ ] Công thức đồng bộ ở Toán, Lý, Hóa, Sinh; ảnh không có logo HSA, watermark.

### 7.2 Bảng lỗi

| Mã | Lỗi | Cách sửa |
|---|---|---|
| `HSA-01` | Còn nhãn `(A)` … `(D)`, nhãn `Câu hỏi 01` thiếu `:`, hoặc bài sắp xếp dùng `a)`, `b)` | Đổi hết sang `## **Câu [STT]:**` và `**A.**` … `**D.**`; bài sắp xếp dùng `a.`, `b.` |
| `HSA-02` | Giữ ảnh ô xám điền đáp án, hoặc ghi đơn vị trong dòng `Đáp án:` | Bỏ ô xám; dòng `Đáp án:` chỉ có giá trị và các biến thể, ngăn bằng dấu gạch đứng |
| `HSA-03` | Tự ý tóm tắt ngữ liệu của chùm 3–5 câu | Không được; giữ nguyên văn 100% đoạn trích, ngữ cảnh |

Các mã `AZO-01` … `AZO-06` theo platform.md mục 7.2.
