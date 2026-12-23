---
template: azota
version: 0.12.23
platform: azota
file: exam
exam: mixed_en
name: Mixed - English
settings: [numbering, solution_detail, equivalent_question, azota_answer_style, translation]
---

# Loại đề Mixed - English (`mixed_en`)

Đề môn Tiếng Anh theo GDPT 2025: câu trắc nghiệm bốn phương án A, B, C, D, chia thành các PART theo lời dẫn của đề gốc. Chỗ nào file này nói khác `platform.md` thì theo file này.

## 1. Metadata

Front matter: `exam: mixed_en`, `name` theo `template.json`, `settings` là các khóa của mục 2. Đề sinh ra ghi `exam: mixed_en` (platform.md mục 1).

## 2. Setting

Setting chỉ đổi trong `settings.json` của mẫu (`testmation config set <khóa> <giá trị>` hoặc skill `tm-setting`), không sửa mẫu.

| Khóa | Kiểu | Lựa chọn | Mặc định | Tác dụng |
|---|---|---|---|---|
| `numbering` | chuỗi | 3: `platform`, `per_part`, `continuous` | `platform` | `platform`, `per_part`: đặt lại `Question 1` … `Question N` ở mỗi PART, sửa khoảng số trong lời dẫn PART cho khớp (`from 1 to N`). `continuous`: liên tục toàn đề |
| `solution_detail` | chuỗi | 2: `full`, `brief` | `full` | `full`: có bốn dòng `✔`/`✘`. `brief`: bỏ bốn dòng đó |
| `equivalent_question` | bool | 2: `true`, `false` | `false` | `true`: thêm khối câu hỏi tương đương; "công thức" là cấu trúc câu (platform.md mục 5.4) |
| `azota_answer_style` | số | 2: `1`, `2` | `1` | `1`: dòng `Đáp án: A`. `2`: phương án đúng viết `\***A.**`, bỏ dòng `Đáp án: A` |
| `translation` | bool | 2: `true`, `false` | `true` | `true`: mọi lời giải có `**Dịch:**` ngay sau `**Giải thích:**`, ở cả hai mức chi tiết. `false`: không có dòng `**Dịch:**` |

Không áp dụng: `groups` (PART luôn có, kể cả khi `groups: off`), `essay_numeric`.

## 3. Cấu trúc đề

- Cả đề là các PART (platform.md mục 5.6): tiêu đề `# PART [STT]: [Lời dẫn của đề gốc]`, câu `## **Question [STT].** [Nội dung câu hỏi]`; PART luôn có (`AZO-01`).
- Không dùng `# PHẦN`: `# PART` là tiêu đề cấp 1 duy nhất của đề (quy tắc số La Mã của đề Mixed không áp dụng).
- Các dạng PART: đục lỗ (gap-filling), sắp xếp (arrangement), đọc hiểu (reading comprehension).

## 4. Bố cục

Mỗi dòng trong các khung ```markdown của file này là một đoạn; khi viết file `.md`, cách hai đoạn bằng một dòng trống (trừ các dòng của một bảng hoặc một khối mã).

Chữ trong `[...]` là chỗ điền nội dung. Mỗi mẫu viết ở Cách 1, lời giải đầy đủ, `translation: true`. Với mọi mẫu: Cách 2 viết `\***A.** [Phương án A]` và bỏ dòng `Đáp án: A`; `brief` bỏ bốn dòng `✔`/`✘`; `translation: false` bỏ dòng `**Dịch:**`.

### 4.1 PART đục lỗ (gap-filling)

```markdown
# PART [STT]: Read the following ... numbered blanks from 1 to [N].
::: {custom-style="TM Center"}
**[TIÊU ĐỀ BÀI ĐỌC]**
:::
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
## **Question [STT + 1].** [Trích nguyên câu chứa chỗ trống (2)]
[...]
```

### 4.2 PART sắp xếp (arrangement)

```markdown
# PART [STT]: Mark the letter A, B, C, or D ... correct arrangement of the sentences ...
## **Question [STT].** [Lời dẫn riêng của câu, nếu đề gốc có]
a. [Câu lẻ a]
b. [Câu lẻ b]
c. [Câu lẻ c]
::: {custom-style="TM Right"}
*(Adapted from [Tên nguồn])*
:::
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

Dòng `(Adapted from ...)` chỉ viết khi đề gốc có, luôn sau câu lẻ cuối cùng, trước phương án A.

### 4.3 PART đọc hiểu (reading comprehension)

```markdown
# PART [STT]: Read the following passage and mark the letter A, B, C, or D ...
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

Dòng nguồn của bài đọc chỉ viết khi đề gốc có, ngay sau bài đọc.

### 4.4 Câu hỏi tương đương (`equivalent_question: true`)

Đặt ngay sau dòng cuối của lời giải. "Công thức" là cấu trúc câu, viết bằng chữ thường; không có dòng `**Cách ngắn gọn:**`.

```markdown
**Hướng dẫn giải các câu tương đương**
**Cách thông thường:** [Cấu trúc câu cần dùng; cách nhận ra dạng câu; cạm bẫy khi đọc đề]
```

## 5. Quy ước

Không dùng công thức LaTeX cho chữ của môn Tiếng Anh.

## 6. Quy tắc riêng

Không có.

## 7. Bảng kiểm và lỗi

### 7.1 Bảng kiểm

- [ ] Mọi nhóm câu nằm dưới một `# PART [STT]: ...` lấy theo lời dẫn của đề gốc; không có tiêu đề `# Câu hỏi chùm` thay cho PART, và không có `# PHẦN`.
- [ ] Mọi câu dùng `## **Question [STT].**`; số câu đúng `numbering`; đặt lại theo PART thì lời dẫn có `from 1 to N` khớp.
- [ ] Bài đục lỗ đã đặt lại chỗ trống `(1)`, `(2)` …, chỗ trống không gạch chân, lời dẫn ghi `numbered blanks from 1 to [N]` (`AZO-05`).
- [ ] Bài sắp xếp dùng `a.`, `b.`, `c.` hoặc `(a)`, `(b)`, `(c)`, không dùng `a)`, `b)` (`AZO-05`).
- [ ] Dòng `**Dịch:**` đúng `translation`: có ở mọi lời giải khi `true`, không có khi `false`.

### 7.2 Bảng lỗi

Không có mã riêng; dùng `AZO-xx` của platform.md mục 7.2.
