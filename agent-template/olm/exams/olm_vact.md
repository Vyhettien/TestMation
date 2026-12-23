---
template: olm
version: 0.12.23
platform: olm
file: exam
exam: vact
name: V-ACT
settings: [numbering, groups, solution_detail, equivalent_question, translation]
---

# Loại đề V-ACT (`vact`)

Đề Đánh giá năng lực của ĐHQG TP.HCM (V-ACT): 120 câu, toàn bộ trắc nghiệm 4 lựa chọn A – D, gồm câu đơn và câu chùm; không có câu Đúng – Sai, không có câu trả lời ngắn. Theo `platform.md`; chỗ file này ghi khác thì theo file này.

## 1. Metadata

Front matter: `exam: vact`, `name: V-ACT` (tên trong `template.json`), `settings` là các khóa ở mục 2. Đề sinh ra ghi `exam: vact` (platform.md mục 1).

## 2. Setting

Setting chỉ đổi trong `settings.json` của mẫu (`testmation config set <khóa> <giá trị>` hoặc skill `tm-setting`), không sửa file này.

| Khóa | Kiểu | Lựa chọn | Mặc định | Tác dụng |
|---|---|---|---|---|
| `numbering` | lựa chọn | 3: `platform`, `continuous`, `per_part` | `platform` | `platform` = `continuous`: đánh số liên tục từ `Câu 1` theo thứ tự câu trong đề, kể cả khi đề thiếu phần; đề đủ ba phần thì là `Câu 1` … `Câu 120` như cấu trúc V-ACT. `per_part`: mỗi `# PHẦN` bắt đầu lại từ `Câu 1`; mỗi `# PART` của phần Tiếng Anh cũng bắt đầu lại từ `Question 1` (quy ước chung). Tiểu mục 1.1, 1.2, 3.1, 3.2 không đặt lại số. |
| `groups` | lựa chọn | 3: `platform`, `on`, `off` | `platform` | `platform` = `on`: chùm theo mục 4.2 (đọc hiểu, Toán, Logic và phân tích số liệu, Suy luận khoa học). `off`: tách độc lập, chép lại ngữ liệu chung vào từng câu con; phần Tiếng Anh vẫn luôn bật. |
| `solution_detail` | lựa chọn | 2: `full`, `brief` | `full` | `full`: giải thích chi tiết, rồi 4 dòng `✔`/`✘` theo thứ tự phương án A → D. `brief`: chỉ chốt đáp án và giải thích cốt lõi, bỏ 4 dòng `✔`/`✘`. |
| `equivalent_question` | bật/tắt | 2: `true`, `false` | `false` | `true`: thêm khối câu hỏi tương đương (platform.md mục 5.4). `false`: không. |
| `translation` | bật/tắt | 2: `true`, `false` | `true` | Phần Tiếng Anh. `true`: dòng `**Dịch:**` đứng đầu lời giải, ngay sau `**[HDG] Giải thích:**`, ở cả hai mức. `false`: bỏ dòng `**Dịch:**`, phần còn lại của lời giải giữ nguyên. |

Không áp dụng: `essay_numeric`, `azota_answer_style`.

## 3. Cấu trúc đề

| Phần | Tiêu đề phần | Nội dung |
|---|---|---|
| Phần 1: Sử dụng ngôn ngữ (60 câu) | `# PHẦN 1: SỬ DỤNG NGÔN NGỮ` | 1.1 Tiếng Việt: Câu 1 – 30; 1.2 Tiếng Anh: Câu 31 – 60 |
| Phần 2: Toán học (30 câu) | `# PHẦN 2: TOÁN HỌC` | Câu 61 – 90, câu đơn và chùm 2 – 3 câu |
| Phần 3: Tư duy khoa học (30 câu) | `# PHẦN 3: TƯ DUY KHOA HỌC` | 3.1 Logic, phân tích số liệu: Câu 91 – 102; 3.2 Suy luận khoa học: Câu 103 – 120; chủ yếu là chùm 3 – 4 câu kèm bảng số liệu, biểu đồ, thí nghiệm |

- Câu: `## **Câu [STT].** [Nội dung câu hỏi]` (dấu chấm, không dùng `Câu [STT]:`). Câu dưới `# PART` luôn viết `## **Question [STT].**` (quy ước chung, mục 5.6), không có cách viết khác.
- Phần Tiếng Anh chia nhóm bằng `# PART [STT]: [Lời dẫn đề gốc]` (mục 4.3 – 4.5, 5); các `# PART` của phần Tiếng Anh nằm dưới `# PHẦN 1: SỬ DỤNG NGÔN NGỮ`. Tiêu đề phần này luôn viết khi đề có Phần 1, kể cả khi đề chỉ có phần Tiếng Anh.
- Dòng chủ đề, dòng tiểu mục của đề gốc (ví dụ `1.1. TIẾNG VIỆT`, `Chủ đề Vật lí có 17 câu hỏi từ 101 đến 117`) không chép, như dòng hướng dẫn của phần; số câu không đặt lại ở các dòng đó.
- Đề không dùng thẻ `[TF]` và dòng `**Trả lời:** [[...]]`.
- Số câu: `numbering` (mục 2).

## 4. Bố cục

Mỗi dòng trong các khung ```markdown của file này là một đoạn; khi viết file `.md`, cách hai đoạn bằng một dòng trống (trừ các dòng của một bảng hoặc một khối mã).

Mỗi dòng của mẫu là một đoạn; `[...]` là chỗ điền; lời giải viết ở mức `full`. Tiêu đề phần: `# PHẦN 1: SỬ DỤNG NGÔN NGỮ`, `# PHẦN 2: TOÁN HỌC`, `# PHẦN 3: TƯ DUY KHOA HỌC`; các `# PART` Tiếng Anh (mục 4.3 – 4.5) nằm dưới `# PHẦN 1: SỬ DỤNG NGÔN NGỮ`, sau các câu Tiếng Việt.

### 4.1 Câu đơn

```markdown
# PHẦN 2: TOÁN HỌC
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

`brief`: bỏ 4 dòng `✔`/`✘`. Câu đơn Tiếng Việt (Phần 1) và Phần 3 viết giống hệt, dưới tiêu đề phần của chúng.

### 4.2 Câu chùm ngữ cảnh

Mở bằng `**[DIV]**` hoặc `**[DIV][FIX]**`, đóng bằng `**[ONE]**` ngay sau câu con cuối cùng.

```markdown
**[DIV][FIX]**
**Dựa vào thông tin dưới đây để trả lời các câu từ [X] đến [Y]**
::: {custom-style="TM Center"}
**[TIÊU ĐỀ NGỮ LIỆU, nếu có]**
:::
[Toàn văn ngữ liệu, bài toán logic, mô tả thí nghiệm; mỗi đoạn một đoạn]
[Bảng số liệu Markdown hoặc ảnh biểu đồ]
::: {custom-style="TM Right"}
*(Nguồn: [Tên nguồn, nếu có])*
:::
## **Câu [X].** [Nội dung câu hỏi con thứ nhất]
**A.** [Phương án A]
**[B]{.underline}.** [Phương án B, đúng]
**C.** [Phương án C]
**D.** [Phương án D]
**[HDG] Giải thích:**
[Dẫn chứng từ ngữ liệu, bảng suy luận logic hoặc phép tính]
**✘** “[Phương án A]”: **SAI.** [Lý do]
**✔** “[Phương án B]”: **ĐÚNG.** [Lý do]
**✘** “[Phương án C]”: **SAI.** [Lý do]
**✘** “[Phương án D]”: **SAI.** [Lý do]
## **Câu [X + 1].** [Nội dung câu hỏi con thứ hai]
[...]
**[ONE]**
```

- `[X]`, `[Y]` trong dòng dẫn là số câu đầu và cuối của chùm, theo số đang dùng. Dòng dẫn luôn là một đoạn riêng, in đậm, ngay dưới thẻ mở; câu mẫu trên chỉ dùng khi đề gốc không có lời dẫn (mục 6).
- Bảng số liệu viết theo mẫu bảng số liệu của quy ước chung: tên bảng (căn giữa, in đậm), dòng đơn vị và dòng nguồn (căn phải, in nghiêng) chép đủ khi đề gốc có; dòng nào đề gốc không có thì bỏ, không tự đặt ra.
- `brief`: bỏ 4 dòng `✔`/`✘`. `groups: off`: không dùng khối này (mục 2).

### 4.3 PART câu đơn Tiếng Anh (điền từ vào câu, viết lại câu)

```markdown
# PART [STT]: [Lời dẫn đề gốc, bỏ khoảng số Questions …:]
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

`brief`: bỏ 4 dòng `✔`/`✘`; `translation: false`: bỏ dòng `**Dịch:**`. Mỗi câu đứng độc lập dưới tiêu đề PART, không có `[DIV]`.

### 4.4 PART câu tìm lỗi sai (Questions 36 – 40)

```markdown
# PART [STT]: [Lời dẫn đề gốc, bỏ khoảng số Questions 36-40:]
## **Question [STT].** [Chữ] [cụm 1]{.underline} (A) [chữ] [cụm 2]{.underline} (B) [chữ] [cụm 3]{.underline} (C) [chữ] [cụm 4]{.underline} (D) [chữ].
**[A]{.underline}.** [cụm 1, là chỗ sai]
**B.** [cụm 2]
**C.** [cụm 3]
**D.** [cụm 4]
**[HDG] Giải thích:**
**Dịch:** [Bản dịch tiếng Việt của câu đã sửa]
[Chỉ ra lỗi và cách sửa]
**✔** “[cụm 1]”: **ĐÚNG.** [Vì sao đây là chỗ sai]
**✘** “[cụm 2]”: **SAI.** [Vì sao cụm này đúng ngữ pháp]
**✘** “[cụm 3]”: **SAI.** [Lý do]
**✘** “[cụm 4]”: **SAI.** [Lý do]
```

`brief`: bỏ 4 dòng `✔`/`✘`; `translation: false`: bỏ dòng `**Dịch:**`.

### 4.5 PART bài đọc hiểu (Questions 46 – 60)

```markdown
# PART [STT]: Read the passage carefully.
**[DIV]**
::: {custom-style="TM Center"}
**[TIÊU ĐỀ BÀI ĐỌC, nếu có]**
:::
1\. [Đoạn văn thứ nhất, giữ nguyên **từ in đậm**]
2\. [Đoạn văn thứ hai]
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

`brief`: bỏ 4 dòng `✔`/`✘`; `translation: false`: bỏ dòng `**Dịch:**`. Phần Tiếng Anh luôn dùng `[DIV]` … `[ONE]` cho bài đọc, kể cả khi `groups: off`.

## 5. Quy ước

- **Phần Tiếng Anh (Câu 31 – 60):** mỗi nhóm câu cùng một lời dẫn có một tiêu đề `# PART [STT]: [Lời dẫn đề gốc]`, lấy chữ của lời dẫn, bỏ khoảng số `Questions 46-52:` đứng trước, ví dụ `# PART 4: Read the passage carefully.`. Câu điền từ vào câu và câu viết lại câu là câu 4 lựa chọn bình thường, đứng độc lập dưới tiêu đề PART của chúng.
- **Đọc hiểu (Questions 46 – 60):** `# PART [STT]: Read the passage carefully.`, rồi `**[DIV]**` … `**[ONE]**`. Giữ nguyên số thứ tự đoạn `1.`, `2.` … (viết `1\.`, `2\.` theo cách thoát của quy tắc chung của plugin) và từ in đậm. Lời giải có `**Dịch:**` đoạn liên quan (khi `translation: true`) và dẫn chứng.
- **Công thức:** dùng đồng bộ ở Phần 2 (Toán học) và Phần 3 (Logic, số liệu, khoa học), ở cả đề bài, phương án và 4 dòng `✔`/`✘`, kể cả xác suất và công thức hóa học (`\mathrm{..}`, không dùng `\ce{}`). Không dùng ở chữ thường, năm, thời gian và ở Phần 1 (Tiếng Việt, Tiếng Anh).
- **Ảnh:** chỉ giữ ảnh biểu đồ, đồ thị, sơ đồ thuộc nội dung câu hỏi; bỏ logo, hình mờ của trung tâm luyện thi, đầu trang, chân trang, con dấu.

## 6. Quy tắc riêng

- **Câu tìm lỗi sai (Questions 36 – 40, mục 4.4):** trong câu dẫn, giữ nguyên các cụm từ gạch chân và nhãn `(A)`, `(B)`, `(C)`, `(D)` ngay sau từng cụm; rồi liệt kê 4 dòng phương án `**A.**` … `**D.**` là các cụm đó, gạch chân chữ cái nhãn của cụm sai `**[A]{.underline}.**`.
- **Bảo toàn ngữ liệu (`VACT-01`):** giữ nguyên văn toàn bộ đoạn trích văn học, bài đọc hiểu Tiếng Việt và Tiếng Anh, mô tả bài toán logic, dữ kiện thí nghiệm, bảng số liệu, biểu đồ và nguồn trích dẫn; tuyệt đối không tóm tắt, lược bỏ hay cắt ngắn. Từ in đậm và từ gạch chân trong bài đọc là ngữ liệu đề bài: giữ nguyên, viết `**từ**` và `[từ]{.underline}`. Đề gốc có lời dẫn chùm riêng thì giữ nguyên chữ đó, chỉ sửa khoảng số theo số đang dùng.

## 7. Bảng kiểm và lỗi

### 7.1 Bảng kiểm

- [ ] Đủ câu của đề (hoặc của phần được đưa), không nhảy số; ngữ liệu đọc hiểu, bài toán logic, bảng số liệu và nguồn trích dẫn giữ nguyên văn.
- [ ] Mọi câu có đúng 4 phương án `A.` … `D.`; không có `[TF]`, không có `[[...]]`.
- [ ] Câu tìm lỗi sai còn đủ 4 cụm gạch chân kèm `(A)` … `(D)` trong câu dẫn.
- [ ] Đoạn đọc hiểu giữ số thứ tự đoạn `1.`, `2.` … và từ in đậm.
- [ ] Chùm có `**[DIV]**` hoặc `**[DIV][FIX]**` và `**[ONE]**`; dòng dẫn ghi đúng khoảng số câu; bảng số liệu giữ tên bảng, dòng đơn vị, dòng nguồn mà đề gốc có.

### 7.2 Bảng lỗi

| Mã | Lỗi | Cách sửa |
|---|---|---|
| `VACT-01` | Tự ý tóm tắt, cắt ngắn bài đọc hiểu hoặc dữ kiện logic, thí nghiệm | Giữ nguyên văn toàn bộ ngữ liệu và nguồn trích dẫn |

Các lỗi khác theo platform.md mục 7.2 (thường gặp: thiếu `[ONE]`, đặt `#` trước `[DIV]`, gạch chân dấu chấm, dùng cú pháp Azota như `*`, `Đáp án: A`, `Câu 1:`).
