---
template: azota
version: 0.12.23
platform: azota
file: exam
exam: vact
name: V-ACT
settings: [numbering, groups, solution_detail, equivalent_question, azota_answer_style, translation]
---

# Loại đề V-ACT (`vact`)

Đề Đánh giá năng lực của ĐHQG TP.HCM (V-ACT): 120 câu, toàn bộ trắc nghiệm bốn lựa chọn A, B, C, D, gồm câu đơn và câu hỏi chùm. Chỗ nào file này nói khác `platform.md` thì theo file này.

## 1. Metadata

Front matter: `exam: vact`, `name` theo `template.json`, `settings` là các khóa của mục 2. Đề sinh ra ghi `exam: vact` (platform.md mục 1).

## 2. Setting

Setting chỉ đổi trong `settings.json` của mẫu (`testmation config set <khóa> <giá trị>` hoặc skill `tm-setting`), không sửa mẫu.

| Khóa | Kiểu | Lựa chọn | Mặc định | Tác dụng |
|---|---|---|---|---|
| `numbering` | chuỗi | 3: `platform`, `per_part`, `continuous` | `platform` | `platform`, `per_part`: đặt lại theo từng phần (mục 3.2). `continuous`: liên tục toàn đề |
| `groups` | chuỗi | 3: `platform`, `on`, `off` | `platform` | `on`: tên nhóm `# Câu hỏi chùm [STT].` duy nhất, tăng dần trong cả đề; ngữ liệu chung đặt một lần ngay dưới tên nhóm; khoảng câu `từ [X] đến [Y]` trong lời dẫn khớp với số câu thật. `platform`, `off`: tách độc lập, chép lại ngữ liệu chung vào từng câu con; nhóm câu tiếng Anh vẫn luôn dùng `# PART [STT]` |
| `solution_detail` | chuỗi | 2: `full`, `brief` | `full` | `full`: phần giải thích chi tiết và bốn dòng `✔`/`✘`. `brief`: chỉ chốt đáp án và giải thích cốt lõi; bỏ bốn dòng `✔`/`✘` |
| `equivalent_question` | bool | 2: `true`, `false` | `false` | `true`: thêm khối câu hỏi tương đương (platform.md mục 5.4) |
| `azota_answer_style` | số | 2: `1`, `2` | `1` | `1`: phương án `**A.** ...`, dòng `Đáp án: A` chữ thường. `2`: phương án đúng viết `\***A.** ...`, bỏ dòng `Đáp án: A` |
| `translation` | bool | 2: `true`, `false` | `true` | Câu tiếng Anh (Phần 1.2). `true`: dòng `**Dịch:**` ở đầu phần giải thích, ở cả hai mức chi tiết. `false`: bỏ dòng `**Dịch:**`, giữ dẫn chứng |

Mặc định: theo quy ước chung (đặt lại theo phần, tắt câu chùm). Bộ quy tắc gốc khuyên đánh số liên tục từ `Câu 1` theo thứ tự câu trong đề (đề đủ ba phần thì là `Câu 1` tới `Câu 120`) và bật câu chùm cho loại đề này: muốn vậy thì đặt `numbering: continuous`, `groups: on`.

Không áp dụng: `essay_numeric`.

## 3. Cấu trúc đề

### 3.1 Phần và tiêu đề

- **Phần 1: Sử dụng ngôn ngữ**: 60 câu, gồm 1.1 Tiếng Việt (Câu 1–30) và 1.2 Tiếng Anh (Câu 31–60).
- **Phần 2: Toán học**: 30 câu (Câu 61–90), gồm câu đơn và các chùm 2–3 câu.
- **Phần 3: Tư duy khoa học**: 30 câu, gồm 3.1 Logic, phân tích số liệu (Câu 91–102) và 3.2 Suy luận khoa học (Câu 103–120), chủ yếu là câu hỏi chùm 3–4 câu kèm bảng số liệu, biểu đồ hoặc thí nghiệm.
- Tiêu đề cấp 1: `# PHẦN 1: SỬ DỤNG NGÔN NGỮ`, `# PHẦN 2: TOÁN HỌC`, `# PHẦN 3: TƯ DUY KHOA HỌC`, cùng `# Câu hỏi chùm [STT].` cho nhóm câu và `# PART [STT]: [Lời dẫn của đề gốc]` cho nhóm câu tiếng Anh.
- Các `# PART` của phần Tiếng Anh nằm dưới `# PHẦN 1: SỬ DỤNG NGÔN NGỮ`. Tiêu đề phần này luôn viết khi đề có Phần 1, kể cả khi đề chỉ có phần Tiếng Anh.
- Dòng chủ đề, dòng tiểu mục của đề gốc (ví dụ `1.1. TIẾNG VIỆT`, `Chủ đề Vật lí có 17 câu hỏi từ 101 đến 117`) không chép, như dòng hướng dẫn của phần; số câu không đặt lại ở các dòng đó.
- Tiêu đề câu: `## **Câu [STT]:** ...`. Câu dưới `# PART` luôn viết `## **Question [STT].** ...` (platform.md mục 5.6), không có cách viết khác.

### 3.2 Đánh số

Đặt lại theo từng phần: mỗi `# PHẦN` bắt đầu lại từ `Câu 1`; mỗi `# PART` của phần Tiếng Anh cũng bắt đầu lại từ `Question 1` (quy ước chung). Tiểu mục 1.1, 1.2, 3.1, 3.2 không đặt lại số.

## 4. Bố cục

Mỗi dòng trong các khung ```markdown của file này là một đoạn; khi viết file `.md`, cách hai đoạn bằng một dòng trống (trừ các dòng của một bảng hoặc một khối mã).

Chữ trong `[...]` là chỗ điền nội dung. Mỗi mẫu viết ở Cách 1, lời giải đầy đủ, `translation: true`. Với mọi mẫu: Cách 2 viết `\***A.** [Phương án A]` và bỏ dòng `Đáp án: A`; `brief` bỏ bốn dòng `✔`/`✘`; `translation: false` bỏ dòng `**Dịch:**` của câu tiếng Anh.

### 4.1 Câu hỏi đơn bốn lựa chọn (Tiếng Việt, Toán học, Tư duy khoa học)

```markdown
# PHẦN 1: SỬ DỤNG NGÔN NGỮ
## **Câu [STT]:** [Nội dung câu hỏi, giữ nguyên trích dẫn thơ, văn nếu có]
[Ảnh hoặc bảng số liệu nếu có]
**A.** [Phương án A]
**B.** [Phương án B]
**C.** [Phương án C]
**D.** [Phương án D]
**Lời giải**
Đáp án: A
**Giải thích:**
[Các bước giải, dẫn chứng ngắn gọn]
**✔** “[Phương án A]”: **ĐÚNG.** [Lý do]
**✘** “[Phương án B]”: **SAI.** [Lý do]
**✘** “[Phương án C]”: **SAI.** [Lý do]
**✘** “[Phương án D]”: **SAI.** [Lý do]
```

Câu của Phần 2, Phần 3 viết như trên, dưới `# PHẦN 2: TOÁN HỌC`, `# PHẦN 3: TƯ DUY KHOA HỌC`.

### 4.2 Câu hỏi chùm ngữ cảnh (`groups: on`)

Đọc hiểu, Toán, logic và phân tích số liệu, suy luận khoa học. Mẫu ứng với đáp án B; bốn dòng `✔`/`✘` vẫn theo thứ tự A, B, C, D.

```markdown
# Câu hỏi chùm [STT].
**Dựa vào thông tin dưới đây để trả lời các câu từ [X] đến [Y]**
::: {custom-style="TM Center"}
**[TIÊU ĐỀ NGỮ LIỆU (nếu có)]**
:::
[Toàn văn ngữ liệu, bài toán logic hoặc mô tả thí nghiệm; mỗi đoạn một dòng]
[Bảng số liệu hoặc ảnh biểu đồ]
::: {custom-style="TM Right"}
*(Nguồn: [Tên nguồn nếu có])*
:::
## **Câu [X]:** [Nội dung câu hỏi con 1]
**A.** [Phương án A]
**B.** [Phương án B]
**C.** [Phương án C]
**D.** [Phương án D]
**Lời giải**
Đáp án: B
**Giải thích:**
[Dẫn chứng từ ngữ liệu, bảng suy luận logic hoặc phép tính]
**✘** “[Phương án A]”: **SAI.** [Lý do]
**✔** “[Phương án B]”: **ĐÚNG.** [Lý do]
**✘** “[Phương án C]”: **SAI.** [Lý do]
**✘** “[Phương án D]”: **SAI.** [Lý do]
## **Câu [X + 1]:** [Nội dung câu hỏi con 2]
[...]
```

`groups: off` (mặc định), hoặc nhóm có câu đơn đứng sau trong cùng phần: không có tiêu đề nhóm và dòng lời dẫn; chép toàn văn ngữ liệu chung vào từng câu con, ngay dưới tiêu đề câu.

### 4.3 Tiếng Anh: PART câu đơn

```markdown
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
[Dẫn chứng ngữ pháp, ngữ nghĩa]
**✔** “[Phương án A]”: **ĐÚNG.** [Lý do]
**✘** “[Phương án B]”: **SAI.** [Lý do]
**✘** “[Phương án C]”: **SAI.** [Lý do]
**✘** “[Phương án D]”: **SAI.** [Lý do]
```

Các `# PART` nằm dưới `# PHẦN 1: SỬ DỤNG NGÔN NGỮ`.

### 4.4 Tiếng Anh: câu tìm lỗi sai (Questions 36–40)

```markdown
# PART [STT]: [Lời dẫn của đề gốc]
## **Question [STT].** [Phần đầu câu] [Cụm A]{.underline} (A) [...] [Cụm B]{.underline} (B) [...] [Cụm C]{.underline} (C) [...] [Cụm D]{.underline} (D) [phần cuối câu]
**A.** [Cụm A]
**B.** [Cụm B]
**C.** [Cụm C]
**D.** [Cụm D]
**Lời giải**
Đáp án: A
**Giải thích:**
**Dịch:** [Bản dịch tiếng Việt của câu]
[Dẫn chứng ngữ pháp, cách sửa]
**✔** “[Cụm A]”: **ĐÚNG.** [Lỗi sai và cách sửa]
**✘** “[Cụm B]”: **SAI.** [Lý do cụm này không sai]
**✘** “[Cụm C]”: **SAI.** [Lý do cụm này không sai]
**✘** “[Cụm D]”: **SAI.** [Lý do cụm này không sai]
```

### 4.5 Tiếng Anh: PART đọc hiểu (Questions 46–60)

```markdown
# PART [STT]: Read the passage carefully.
1\. [Đoạn 1 của bài đọc, giữ nguyên **từ in đậm**]
2\. [Đoạn 2 của bài đọc]
## **Question [STT].** [Nội dung câu hỏi]
**A.** [Phương án A]
**B.** [Phương án B]
**C.** [Phương án C]
**D.** [Phương án D]
**Lời giải**
Đáp án: A
**Giải thích:**
**Dịch:** [Bản dịch tiếng Việt đoạn liên quan]
[Dẫn chứng từ bài đọc]
**✔** “[Phương án A]”: **ĐÚNG.** [Lý do]
**✘** “[Phương án B]”: **SAI.** [Lý do]
**✘** “[Phương án C]”: **SAI.** [Lý do]
**✘** “[Phương án D]”: **SAI.** [Lý do]
```

### 4.6 Bảng số liệu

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

### 4.7 Câu hỏi tương đương (`equivalent_question: true`)

Đặt ngay sau dòng cuối của lời giải, chỉ ở câu có tính toán hoặc có cách giải tổng quát. Câu tiếng Anh: "công thức" là cấu trúc câu, viết bằng chữ thường, không có dòng `$$..$$` và dòng `**Cách ngắn gọn:**`.

```markdown
**Hướng dẫn giải các câu tương đương**
**Cách thông thường:** [Dữ kiện có sẵn và dữ kiện cần tính; công thức cần dùng; các bước giải; cạm bẫy khi đọc đề]
$$[Công thức chính, nếu câu có]$$
**Cách ngắn gọn:** [Cách giải ngắn hơn, chỉ khi thật sự có]
```

## 5. Quy ước

- Nhóm câu tiếng Anh (`# PART`, `## **Question [STT].**`, dòng `**Dịch:**`) theo platform.md mục 5.6.
- Bảng số liệu viết theo mẫu bảng số liệu của quy ước chung: tên bảng (căn giữa, in đậm), dòng đơn vị và dòng nguồn (căn phải, in nghiêng) chép đủ khi đề gốc có; dòng nào đề gốc không có thì bỏ, không tự đặt ra. Mẫu: mục 4.6.
- Công thức: viết đồng bộ cho mọi công thức, biểu thức, biến số, phân số, lũy thừa, tích phân, xác suất, công thức hóa học ở Phần 2 (Toán học) và Phần 3 (logic, số liệu, khoa học), trong cả đề bài, phương án và bốn dòng `✔`/`✘`. Không dùng công thức cho chữ thường, năm, thời gian, và cho Phần 1 (Tiếng Việt, Tiếng Anh). Công thức hóa học dùng `\mathrm{...}`, không dùng `\ce{}`; ký hiệu khác theo quy tắc chung của plugin.
- Hình ảnh: lấy biểu đồ, đồ thị, sơ đồ thuộc nội dung câu hỏi; bỏ logo, watermark của trung tâm luyện thi, đầu trang, chân trang, con dấu.

## 6. Quy tắc riêng

### 6.1 Câu tìm lỗi sai tiếng Anh (Questions 36–40, `VACT-02`)

Mẫu: mục 4.4. Trong câu dẫn giữ nguyên các cụm từ gạch chân, mỗi cụm kèm nhãn `(A)`, `(B)`, `(C)`, `(D)` ngay sau nó; rồi liệt kê đủ bốn dòng phương án `**A.** [cụm A]` … `**D.** [cụm D]` để Azota nhận đủ bốn phương án.

### 6.2 Đọc hiểu tiếng Anh (Questions 46–60)

Mẫu: mục 4.5. Dùng `# PART [STT]: Read the passage carefully.`; giữ nguyên số thứ tự đoạn `1.`, `2.` … (viết `1\.`, `2\.` …) và các từ in đậm của bài đọc; lời giải có `**Dịch:**` đoạn liên quan (theo `translation`) và dẫn chứng.

### 6.3 Bảo toàn ngữ liệu (`VACT-01`)

Giữ nguyên văn toàn bộ đoạn trích văn học, bài đọc hiểu tiếng Việt và tiếng Anh, mô tả bài toán logic, bảng số liệu, biểu đồ và nguồn trích dẫn; tuyệt đối không tóm tắt hay cắt ngắn. Giữ nguyên từ in đậm, từ gạch chân và cách đánh số đoạn của bài đọc (`(1)`, `(2)` … hoặc `1.`, `2.` …): đó là ngữ liệu, không phải định dạng.

## 7. Bảng kiểm và lỗi

### 7.1 Bảng kiểm

- [ ] Đủ câu V-ACT (hoặc đủ câu của phần được gửi), không nhảy số; bảo toàn toàn văn ngữ liệu đọc hiểu, bài toán logic, bảng số liệu và nguồn trích dẫn.
- [ ] Câu hỏi chùm đúng `groups` (`# Câu hỏi chùm [STT].` hoặc `# PART [STT]: ...`, tên duy nhất; lời dẫn `từ X đến Y` khớp số câu).
- [ ] Câu tìm lỗi sai tiếng Anh có đủ bốn dòng `**A.**` … `**D.**` (`VACT-02`).
- [ ] Nhãn Azota nhất quán (Cách 1 `Đáp án: A` chữ thường, hoặc Cách 2 `\***A.**`; không trộn); `✔`/`✘` đúng ký tự; lời giải đúng `solution_detail`; dòng `**Dịch:**` đúng `translation`.
- [ ] Công thức đồng bộ ở Toán học và Tư duy khoa học; ảnh không có watermark.

### 7.2 Bảng lỗi

| Mã | Lỗi | Cách sửa |
|---|---|---|
| `VACT-01` | Tự ý tóm tắt, cắt ngắn bài đọc hiểu hoặc dữ kiện logic, thí nghiệm | Không được; giữ nguyên văn 100% ngữ liệu và nguồn trích dẫn |
| `VACT-02` | Câu tìm lỗi sai tiếng Anh thiếu bốn dòng `A.` … `D.` | Giữ cụm gạch chân trong câu dẫn và tách rõ bốn dòng `**A.**` … `**D.**` |

Các mã `AZO-01` … `AZO-06` theo platform.md mục 7.2.
