---
template: olm
version: 0.12.23
platform: olm
file: exam
exam: mixed_en
name: Mixed - English
settings: [numbering, solution_detail, equivalent_question, translation]
---

# Loại đề Mixed - English (`mixed_en`)

Đề Tiếng Anh thi tốt nghiệp THPT từ năm 2025: toàn bộ là câu trắc nghiệm 4 lựa chọn, chia nhóm theo lời dẫn của đề gốc. Theo `platform.md` (gồm cả ba mẫu PART); chỗ file này ghi khác thì theo file này.

## 1. Metadata

Front matter: `exam: mixed_en`, `name: Mixed - English` (tên trong `template.json`), `settings` là các khóa ở mục 2. Đề sinh ra ghi `exam: mixed_en` (platform.md mục 1).

## 2. Setting

Setting chỉ đổi trong `settings.json` của mẫu (`testmation config set <khóa> <giá trị>` hoặc skill `tm-setting`), không sửa file này.

| Khóa | Kiểu | Lựa chọn | Mặc định | Tác dụng |
|---|---|---|---|---|
| `numbering` | lựa chọn | 3: `platform`, `continuous`, `per_part` | `platform` | `platform` = `continuous`: `Question 1` … `Question N` xuyên qua mọi PART; lời dẫn có khoảng số câu (ví dụ `in each of the following questions from 13 to 17`) ghi theo số `Question` đang dùng. `per_part`: mỗi PART bắt đầu từ `Question 1`; lời dẫn cập nhật `from 1 to N`. |
| `solution_detail` | lựa chọn | 2: `full`, `brief` | `full` | `full`: có 4 dòng `✔`/`✘`, trích nguyên chữ tiếng Anh của phương án. `brief`: bỏ 4 dòng `✔`/`✘`. |
| `equivalent_question` | bật/tắt | 2: `true`, `false` | `false` | `true`: thêm khối câu hỏi tương đương; "công thức" là cấu trúc câu viết bằng chữ thường, không có dòng `**Cách ngắn gọn:**`. `false`: không. |
| `translation` | bật/tắt | 2: `true`, `false` | `true` | `true`: mọi lời giải có dòng `**Dịch:**` ngay sau `**[HDG] Giải thích:**`, ở cả hai mức (nội dung dịch: mục 5). `false`: không có dòng `**Dịch:**`; dẫn chứng và 4 dòng `✔`/`✘` giữ nguyên. |

Không áp dụng: `groups` (câu chùm luôn bật, kể cả khi `groups: off`), `essay_numeric`, `azota_answer_style`.

## 3. Cấu trúc đề

- Không dùng `# PHẦN`. Mỗi nhóm câu cùng một lời dẫn của đề gốc là một `# PART [STT]: [Lời dẫn đề gốc]` (Heading 1); `[STT]` đánh `1`, `2`, `3` … theo thứ tự trong đề.
- Mỗi câu: `## **Question [STT].** [Nội dung câu hỏi]`; đáp án đúng `**[A]{.underline}.**`.
- Lời dẫn PART giữ nguyên chữ của đề gốc, chỉ sửa khoảng số cho khớp số đang dùng. Chỗ trống của mỗi bài đục lỗ luôn đánh lại `(1)` … `(N)`, nên lời dẫn của bài đó ghi `numbered blanks from 1 to N` (`OLM-06`).
- Nhóm câu của đề gốc ứng với mẫu PART: thông báo, quảng cáo, tờ rơi, bài đọc có chỗ trống đánh số (điền từ, cụm từ, mệnh đề hay câu) là bài đục lỗ, `[DIV][FIX]` … `[ONE]`; sắp xếp lời thoại hoặc câu thành đoạn hội thoại, lá thư, đoạn văn là bài sắp xếp, không có `[DIV]`; bài đọc kèm câu hỏi là bài đọc hiểu, `[DIV]` … `[ONE]`.

## 4. Bố cục

Mỗi dòng trong các khung ```markdown của file này là một đoạn; khi viết file `.md`, cách hai đoạn bằng một dòng trống (trừ các dòng của một bảng hoặc một khối mã).

Mỗi dòng của mẫu là một đoạn; `[...]` là chỗ điền; lời giải viết ở mức `full`. Cả ba mẫu: `brief` bỏ 4 dòng `✔`/`✘`; `translation: false` bỏ dòng `**Dịch:**`.

### 4.1 PART bài đục lỗ (gap-filling)

```markdown
# PART [STT]: Read the following … numbered blanks from 1 to [N].
**[DIV][FIX]**
::: {custom-style="TM Center"}
**[TIÊU ĐỀ BÀI ĐỌC, nếu đề gốc có]**
:::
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

### 4.2 PART bài sắp xếp (arrangement)

```markdown
# PART [STT]: Mark the letter A, B, C or D … the best arrangement of utterances or sentences …
## **Question [STT].** [Lời dẫn của câu, nếu đề gốc có]
a. [Câu lẻ thứ nhất]
b. [Câu lẻ thứ hai]
c. [Câu lẻ thứ ba]
::: {custom-style="TM Right"}
*(Adapted from [Tên nguồn, nếu đề gốc có])*
:::
**[A]{.underline}.** [Thứ tự đúng, ví dụ b – a – c]
**B.** [Thứ tự khác]
**C.** [Thứ tự khác]
**D.** [Thứ tự khác]
**[HDG] Giải thích:**
**Dịch:** [Bản dịch tiếng Việt trọn đoạn theo thứ tự đúng]
[Dẫn chứng logic nối câu]
**✔** “[Thứ tự ở phương án A]”: **ĐÚNG.** [Lý do]
**✘** “[Thứ tự ở phương án B]”: **SAI.** [Lý do]
**✘** “[Thứ tự ở phương án C]”: **SAI.** [Lý do]
**✘** “[Thứ tự ở phương án D]”: **SAI.** [Lý do]
```

Lá thư: dòng chào và dòng ký tên giữ nguyên, mỗi dòng một đoạn, nằm cùng các câu lẻ; dòng nguồn luôn đặt sau dòng cuối cùng đó.

### 4.3 PART bài đọc hiểu (reading comprehension)

```markdown
# PART [STT]: Read the following passage and mark the letter A, B, C or D …
**[DIV]**
::: {custom-style="TM Center"}
**[TIÊU ĐỀ BÀI ĐỌC, nếu đề gốc có]**
:::
[Bài đọc, mỗi đoạn văn một đoạn; giữ nguyên **từ in đậm**, [từ gạch chân]{.underline}, [I] … [IV]]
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

## 5. Quy ước

- Tiêu đề bài đọc căn giữa, in đậm (mục 4.1, 4.3); dòng nguồn của bài (ví dụ `(Adapted from ...)`) căn phải, in nghiêng như dòng nguồn của tư liệu.
- Giữ nguyên từ in đậm, từ gạch chân, ký hiệu vị trí `[I]` … `[IV]` và ký hiệu của đề gốc.
- Bài đục lỗ: chỗ trống giữ dạng `______`, không gạch chân; câu con trích nguyên câu chứa chỗ trống đã đánh lại số.
- Bài sắp xếp: mỗi câu lẻ một đoạn, nhãn `a.`, `b.` … hoặc `(a)`, `(b)` …, không dùng `a)`, `b)` (`OLM-06`). Dòng chào và dòng ký tên của lá thư giữ nguyên, mỗi dòng một đoạn. Phương án là thứ tự các câu, ví dụ `**[A]{.underline}.** b – a – c`. Dòng nguồn riêng của câu (ví dụ `(Adapted from Global Success)`, đề gốc in sau phương án D) đặt sau câu lẻ cuối cùng, trước phương án A, căn phải, in nghiêng (mục 4.2).
- Dòng gạch đầu dòng của tờ rơi giữ dấu đầu dòng, viết `\-` ở đầu dòng theo cách thoát ký tự của quy tắc chung của plugin.
- **Lời giải** (dòng `**Dịch:**` chỉ có khi `translation: true`): bài đục lỗ dịch trọn câu chứa chỗ trống, in đậm từ điền vào, rồi dẫn chứng ngữ pháp, ngữ nghĩa; bài sắp xếp dịch trọn đoạn theo thứ tự đúng, rồi dẫn chứng logic nối câu; bài đọc hiểu dịch đoạn văn liên quan, rồi câu trích từ bài đọc chứa thông tin trả lời.
- Không dùng công thức `$..$`: Tiếng Anh là môn không có công thức.

## 6. Quy tắc riêng

Không có.

## 7. Bảng kiểm và lỗi

### 7.1 Bảng kiểm

- [ ] Mọi nhóm câu có `# PART [STT]:` theo lời dẫn gốc; đề không còn `# PHẦN`.
- [ ] Mọi câu dùng `## **Question [STT].**`.
- [ ] Bài đục lỗ: `[DIV][FIX]` … `[ONE]`, chỗ trống đánh lại từ `(1)`, lời dẫn ghi `from 1 to N`, câu con trích nguyên câu (`OLM-06`). Bài đọc hiểu: `[DIV]` … `[ONE]`. Bài sắp xếp: nhãn `a.` hoặc `(a)` (`OLM-06`).
- [ ] Dòng `**Dịch:**` có ở mọi lời giải khi `translation: true`, không có ở lời giải nào khi `false`.

### 7.2 Bảng lỗi

Theo platform.md mục 7.2.
