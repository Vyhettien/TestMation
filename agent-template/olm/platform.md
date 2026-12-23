---
template: olm
version: 0.12.23
platform: olm
file: platform
---

# Mẫu OLM: quy ước chung

Cách viết một đề `.md` để nạp lên OLM, dùng chung cho 4 loại đề (Mixed, Mixed - English, HSA, V-ACT); file loại đề (`exams/olm_<id>.md`) ghi khác thì theo file loại đề. `sample.md` viết đúng mọi quy ước dưới đây.

## 1. Metadata

Đầu file này là metadata của mẫu: `template` (tên mẫu), `version` (phiên bản mẫu), `platform` (nền tảng), `file` (`platform` hoặc `exam`). File loại đề có thêm `exam` (mã loại đề), `name` (tên trong `template.json`), `settings` (các khóa ở mục 2 của file đó).

**Metadata của đề sinh ra (bắt buộc):** mọi file đề `.md` viết theo mẫu này mở đầu bằng khối dưới đây (dòng 1 là `---`), sau dấu `---` đóng là một dòng trống.

```markdown
---
template: olm
version: 0.12.23
platform: olm
exam: mixed
subject: Vật lí
grade: 12
author: "Trường THPT Nguyễn Du"
description: "Đề kiểm tra giữa kỳ 1 Vật lí 12, 28 câu, có lời giải chi tiết"
status: draft
lang: vi
---
```

`testmation build` ghi các khóa này vào thuộc tính của file Word (File → Info → Properties), không in ra trang đề.

| Trường | Bắt buộc | Giá trị | Trong file Word |
|---|---|---|---|
| `template` | có | Tên mẫu đã dùng (`olm`, `azota` hoặc tên mẫu của người dùng) | Custom `template` |
| `version` | không | Phiên bản của mẫu đó (`x.y.z`) | Custom `version` |
| `platform` | có | `olm` hoặc `azota`; phải trùng nền tảng dùng để kiểm đề | Custom `platform` |
| `exam` | có | Mã loại đề: `mixed`, `mixed_en`, `hsa`, `vact` | Custom `exam` |
| `subject` | có | Môn, ví dụ `Toán`; đề nhiều môn ghi danh sách `[Toán, Vật lí]` | Subject |
| `grade` | không | Lớp, ví dụ `12` | Custom `grade` |
| `author` | không | Tổ chức hoặc cá nhân: `metadata.author` trong `settings.json` của mẫu; để trống thì tên trường in trên đề gốc; không có nữa thì bỏ dòng này | Author |
| `description` | có | Một câu: loại kiểm tra, môn, lớp, số câu, có lời giải hay không | Comments |
| `status` | không | `draft` (bản nháp) hoặc `approved` (đã duyệt); theo `metadata.status` của mẫu, đổi thành `approved` khi người dùng duyệt đề; thiếu thì là `draft` | Status |
| `lang` | không | `vi` hoặc `en`; thiếu thì `en` với `mixed_en`, `vi` với loại đề khác | Language |

- Mỗi dòng một cặp `khóa: giá trị`, không lồng nhau, chỉ 10 khóa trên. Khóa khác (ví dụ `title`) là lỗi, vì Pandoc sẽ in nó vào file Word. `stage` và `code` của phiên bản trước không còn dùng: xóa hai dòng đó.
- `author` và `description` luôn viết trong ngoặc kép (`author: "Sở GD&ĐT Hà Nội"`); giá trị khác có dấu `:`, `#`, `&` hay dấu nháy cũng vậy. Thiếu ngoặc kép thì `check` báo `META-02`.
- `testmation check` báo lỗi đề thiếu hoặc sai khối này (`META-01` … `META-03`, mục 7.2); sửa hết lỗi này trước khi build.

## 2. Setting

Setting chỉ đổi trong file thiết lập của mẫu (`settings.json`), bằng `testmation config set <khóa> <giá trị>` hoặc skill `tm-setting`; không sửa file mẫu để đổi setting.

| Khóa | Kiểu | Lựa chọn | Mặc định | Tác dụng |
|---|---|---|---|---|
| `numbering` | lựa chọn | 3: `platform`, `continuous`, `per_part` | `platform` | Đánh số câu. `platform`: theo mặc định OLM, là `continuous`. `continuous`: `Câu 1` … `Câu N` xuyên qua mọi phần, kể cả `Question` của Tiếng Anh. `per_part`: mỗi `# PHẦN` hoặc `# PART` bắt đầu lại từ 1; lời dẫn của PART Tiếng Anh cập nhật khoảng số `from 1 to N` cho khớp. |
| `groups` | lựa chọn | 3: `platform`, `on`, `off` | `platform` | Câu chùm (mục 5.5). `platform`: theo mặc định OLM, là `on`. `on`: gom nhóm bằng `**[DIV]**` hoặc `**[DIV][FIX]**` … `**[ONE]**`. `off`: tách câu độc lập, chép dữ kiện chung vào từng câu con. Nhóm câu Tiếng Anh dùng chung một bài đọc luôn như `on`. |
| `solution_detail` | lựa chọn | 2: `full`, `brief` | `full` | Mức lời giải (mục 5.3). `full`: các bước làm, dẫn chứng; câu nhiều lựa chọn và câu Đúng – Sai có 4 dòng `✔`/`✘`; câu trả lời ngắn có `**Tóm tắt:**`. `brief`: chỉ chốt đáp án và giải thích cốt lõi; bỏ 4 dòng `✔`/`✘`, bỏ dòng `**Tóm tắt:**` và dòng dữ kiện ngay dưới nó. |
| `equivalent_question` | bật/tắt | 2: `true`, `false` | `false` | `true`: thêm khối "Hướng dẫn giải các câu tương đương" sau lời giải (mục 5.4). `false`: lời giải chỉ giải câu hiện tại. |
| `translation` | bật/tắt | 2: `true`, `false` | `true` | Câu Tiếng Anh (`mixed_en`, phần Tiếng Anh của `hsa`, `vact`). `true`: lời giải có dòng `**Dịch:**` ngay sau `**[HDG] Giải thích:**`, ở cả hai mức lời giải. `false`: bỏ dòng `**Dịch:**`, phần còn lại của lời giải giữ nguyên. |
| `essay_numeric` | lựa chọn | 2: `short_answer`, `skip` | `short_answer` | Câu tự luận có đáp số (`mixed`). `short_answer`: chuyển thành câu trả lời ngắn, đặt ở phần trả lời ngắn. `skip`: không đưa vào đề; ghi từng câu vào `report.md` (mục `Cần xem lại`, kèm chữ của đề gốc). |

Không áp dụng: `azota_answer_style` (chỉ dùng cho Azota).

## 3. Cấu trúc đề

### 3.1 Phần và câu

- **Tiêu đề phần (Heading 1):** `# PHẦN [STT]: [TÊN PHẦN]`, số Ả Rập `1`, `2`, `3`; không dùng số La Mã (`# PHẦN I` là sai, `OLM-03`). Tiếng Anh: `# PART [STT]: [Lời dẫn đề gốc]` (mục 5.6). Tên và thứ tự các phần: theo file loại đề.
- **Tiêu đề câu (Heading 2):** `## **Câu [STT].** [Nội dung câu hỏi]`, dấu chấm ngay sau số câu, không dùng dấu hai chấm (`Câu 1:` là sai, `OLM-03`). Câu Đúng – Sai: `## **Câu [STT]. [TF]** [Câu dẫn]`, thẻ `[TF]` nằm trong phần in đậm. Tiếng Anh: `## **Question [STT].** [Nội dung câu hỏi]`.
- **Số câu:** theo `numbering` (mục 2).
- **Mỗi thành phần là một đoạn riêng:** tiêu đề phần, tiêu đề câu, mỗi thẻ `[DIV]`, `[DIV][FIX]`, `[ONE]`, mỗi đoạn tư liệu, mỗi phương án, mỗi nhận định, dòng `**Trả lời:**`, mỗi dòng lời giải. Không ngắt dòng trong một đoạn, không có đoạn rỗng.
- **Câu tự luận có đáp số:** theo `essay_numeric` (mục 2); câu tự luận không có đáp số: theo file loại đề.

### 3.2 Chữ nằm ngoài câu hỏi

**Chữ nằm ngoài câu hỏi của đề nguồn:**

- **Đầu đề và cuối đề** (tên bộ, sở, kì thi, môn, thời gian làm bài, mã đề, dòng họ tên, số báo danh, dòng `HẾT` hoặc `THE END`, lời dặn thí sinh và giám thị ở cuối đề): bỏ, vì không thuộc câu hỏi nào.
- **Dòng hướng dẫn của phần** (ví dụ `PHẦN I. Thí sinh trả lời từ câu 1 đến câu 18. Mỗi câu hỏi thí sinh chỉ chọn một phương án.`): tiêu đề `# PHẦN` thay cho dòng này, không chép lại. Lời dẫn của nhóm câu Tiếng Anh thành tiêu đề `# PART` (mục 5.6).
- **Lời dẫn của nhóm câu** (ví dụ `Sử dụng các thông tin sau cho Câu 3 và Câu 4:`): giữ nguyên chữ của đề gốc, chỉ sửa số câu trong đó theo số đang dùng (ví dụ ở phần trả lời ngắn của đề đánh số liên tục, `cho Câu 1 và Câu 2` thành `cho Câu 23 và Câu 24`). `groups: on`: lời dẫn là đoạn đầu tiên ngay dưới thẻ mở, trước dữ kiện chung; đề gốc viết lời dẫn và dữ kiện liền một đoạn thì giữ một đoạn. `groups: off`: bỏ phần lời dẫn nêu số câu, chỉ chép dữ kiện vào từng câu con.
- **Dữ kiện dùng cho cả đề** (ví dụ dòng `Cho biết:` các hằng số ở đầu đề Vật lí) không phải đầu đề: giữ nguyên văn và chép vào mỗi câu dùng tới, ngay dưới tiêu đề câu, như tư liệu của câu.

## 4. Bố cục

Mỗi dòng trong các khung ```markdown của file này là một đoạn; khi viết file `.md`, cách hai đoạn bằng một dòng trống (trừ các dòng của một bảng hoặc một khối mã).

Mỗi dòng của mẫu là một đoạn; `[...]` là chỗ điền. Lời giải viết ở mức `full`; `brief` bỏ 4 dòng `✔`/`✘`, bỏ dòng `**Tóm tắt:**` và dòng dữ kiện ngay dưới nó. `translation: false` bỏ dòng `**Dịch:**`.

### 4.1 Trắc nghiệm nhiều lựa chọn

```markdown
# PHẦN 1: TRẮC NGHIỆM NHIỀU LỰA CHỌN
## **Câu [STT].** [Nội dung câu hỏi]
[Tư liệu, ảnh, khối mã của câu, nếu có]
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

### 4.2 Trắc nghiệm Đúng – Sai

```markdown
# PHẦN 2: TRẮC NGHIỆM ĐÚNG – SAI
## **Câu [STT]. [TF]** [Nội dung câu dẫn]
[Tư liệu, ảnh, khối mã của câu, nếu có]
**[A]{.underline}.** [Nhận định A, đúng]
**B.** [Nhận định B, sai]
**[C]{.underline}.** [Nhận định C, đúng]
**D.** [Nhận định D, sai]
**[HDG] Giải thích:**
[Các bước làm]
**✔** “[Nhận định A]”: **ĐÚNG.** [Lý do]
**✘** “[Nhận định B]”: **SAI.** [Lý do]
**✔** “[Nhận định C]”: **ĐÚNG.** [Lý do]
**✘** “[Nhận định D]”: **SAI.** [Lý do]
```

### 4.3 Trắc nghiệm trả lời ngắn

```markdown
# PHẦN 3: TRẮC NGHIỆM TRẢ LỜI NGẮN
## **Câu [STT].** [Nội dung câu hỏi] ([đơn vị, nếu có])
[Tư liệu, ảnh, khối mã của câu, nếu có]
**Trả lời:** [[Đáp án tối đa 4 ký tự||Cách ghi tương đương]]
**[HDG] Giải thích:**
**Tóm tắt:**
[Dữ kiện → Cần tìm]
[Công thức và các bước giải]
$$[Công thức chính, đặt riêng một dòng]$$
[Thay số, chốt đáp án, lưu ý cạm bẫy]
```

### 4.4 Câu chùm (`groups: on`)

```markdown
**[DIV]**
[Lời dẫn của nhóm, nếu đề gốc có, số câu theo số đang dùng (mục 3.2)]
[Dữ kiện chung: tư liệu, ảnh, bài đọc]
## **Câu [STT].** [Câu con thứ nhất]
[Phương án hoặc nhận định hoặc dòng Trả lời, rồi lời giải, theo mẫu của loại câu]
## **Câu [STT + 1].** [Câu con thứ hai]
[...]
**[ONE]**
```

Nhóm cố định thứ tự: thay `**[DIV]**` bằng `**[DIV][FIX]**`. `groups: off`: không dùng khối này (mục 5.5).

### 4.5 PART bài đục lỗ (gap-filling)

```markdown
# PART [STT]: Read the following … numbered blanks from 1 to [N].
**[DIV][FIX]**
::: {custom-style="TM Center"}
**[TIÊU ĐỀ BÀI ĐỌC]**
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

### 4.6 PART bài sắp xếp (arrangement)

```markdown
# PART [STT]: Mark the letter A, B, C or D … the best arrangement of utterances or sentences …
## **Question [STT].** [Lời dẫn của câu, nếu đề gốc có]
a. [Câu lẻ thứ nhất]
b. [Câu lẻ thứ hai]
c. [Câu lẻ thứ ba]
::: {custom-style="TM Right"}
*(Adapted from [Tên nguồn])*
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

### 4.7 PART bài đọc hiểu (reading comprehension)

```markdown
# PART [STT]: Read the following passage and mark the letter A, B, C or D …
**[DIV]**
::: {custom-style="TM Center"}
**[TIÊU ĐỀ BÀI ĐỌC]**
:::
[Bài đọc, mỗi đoạn văn một đoạn; giữ nguyên **từ in đậm**, [từ gạch chân]{.underline}, [I] … [IV]]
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

### 4.8 Tư liệu: văn bản, bảng số liệu, khối mã

Dòng tên tư liệu, tên bảng, dòng đơn vị và dòng nguồn trong các mẫu dưới đây chỉ viết khi đề gốc có, và chép đúng chữ của đề gốc; đề gốc không có dòng nào thì bỏ dòng đó, không tự đặt ra.

Tư liệu văn bản:

```markdown
::: {custom-style="TM Center"}
**[TÊN TƯ LIỆU, nếu đề gốc có]**
:::
[Đoạn thứ nhất của tư liệu]
[Đoạn thứ hai của tư liệu]
::: {custom-style="TM Right"}
*(Nguồn: [Tên nguồn, nếu đề gốc có])*
:::
```

Bảng số liệu:

```markdown
::: {custom-style="TM Center"}
**[TÊN BẢNG, nếu đề gốc có]**
:::
::: {custom-style="TM Right"}
*(Đơn vị: [đơn vị, nếu đề gốc có])*
:::
| **[Cột 1]** | **[Cột 2]** |
| :---: | :---: |
| **[Hàng 1]** | [Số liệu] |
::: {custom-style="TM Right"}
*(Nguồn: [Tên nguồn, nếu đề gốc có])*
:::
```

Khối mã:

~~~markdown
```
[Dòng mã thứ nhất]
[Dòng mã thứ hai]
```
~~~

## 5. Quy ước

### 5.1 Nhãn và chữ in đậm

- **Bảo toàn:** giữ nguyên văn đề và ký hiệu (chữ nằm ngoài câu hỏi: mục 3.2). Từ in đậm, từ gạch chân trong bài đọc là đề bài, không phải đáp án: giữ nguyên, viết `**từ**` và `[từ]{.underline}`.
- **Chỉ nhãn in đậm:** nhãn câu, nhãn phương án (kể cả `[TF]`), các thẻ và nhãn của lời giải in đậm; nội dung câu hỏi, phương án, nhận định không in đậm. Chữ in đậm vốn có trong đề gốc thì giữ, trừ khi cả nội dung một câu, một phương án hay một nhận định in đậm: khi đó viết chữ thường (`OLM-02`).
- **Một dấu cách** sau mọi nhãn: `**Câu 1.** Nội dung`, `**A.** Nội dung`.
- **Ký hiệu đúng / sai:** chỉ dùng `✔` (U+2714) và `✘` (U+2718); cấm `X`, `x`, `✓`, `✗` và emoji (`OLM-04`).

### 5.2 Đánh dấu đáp án

- **Nhiều lựa chọn:** bốn phương án `A.` … `D.`, mỗi phương án một đoạn. Phương án đúng: gạch chân **chỉ chữ cái** của nhãn, `**[A]{.underline}.** [Nội dung]`; dấu chấm không gạch chân (`**[A.]{.underline}**` là sai, `OLM-02`).
- **Đúng – Sai:** tiêu đề câu bắt buộc có `[TF]` (thiếu là lỗi `OLM-03`); bốn nhận định `A.` … `D.` (`a)` … `d)` của đề nguồn đổi sang `A.` … `D.`); nhận định đúng `**[A]{.underline}.**`, nhận định sai để nguyên `**B.**`.
- **Trả lời ngắn:** dòng `**Trả lời:** [[Đáp án||Cách ghi tương đương]]` đặt sau câu hỏi (và sau tư liệu, ảnh của câu); thiếu `[[..]]` là lỗi `OLM-03`. Nhiều cách ghi đúng ngăn bằng `||`, ví dụ `[[2,5||2.5]]`. Đơn vị (nếu có) ghi trong ngoặc ở cuối câu hỏi, không ghi trong `[[..]]`. Giới hạn độ dài: mục 6.

### 5.3 Lời giải

- Lời giải đặt ngay sau phương án cuối (hoặc sau dòng `**Trả lời:**`), mở đầu bằng đoạn riêng `**[HDG] Giải thích:**`; không viết dòng `Lời giải` (thiếu `[HDG]` là lỗi `OLM-03`). Mức chi tiết: `solution_detail` (mục 2).
- **Dòng phân tích:** `**✔** “[nội dung phương án]”: **ĐÚNG.** [Lý do]` hoặc `**✘** “[nội dung phương án]”: **SAI.** [Lý do]`. Trong ngoặc kép “ ” chỉ trích nội dung phương án hoặc nhận định, không lặp nhãn `A.`, `B.` để OLM không tách nhầm (`OLM-04`). Bốn dòng theo thứ tự phương án A → D; câu nhiều lựa chọn có đúng một dòng `✔`, câu Đúng – Sai có `✔` cho mỗi nhận định đúng, `✘` cho mỗi nhận định sai.
- **Trả lời ngắn (`full`):** `**Tóm tắt:**`, dòng `[Dữ kiện → Cần tìm]`, công thức và các bước giải, công thức chính đặt riêng một dòng `$$..$$`, thay số, chốt đáp án, lưu ý cạm bẫy.
- **Câu Tiếng Anh:** `translation: true`: dòng `**Dịch:**` (bản dịch tiếng Việt) ngay sau `**[HDG] Giải thích:**`, ở cả hai mức; `translation: false`: không có dòng này. Tiếp theo là dẫn chứng ngữ pháp, ngữ nghĩa hoặc logic, rồi 4 dòng `✔`/`✘` nếu `full`.

### 5.4 Câu hỏi tương đương

Khóa `equivalent_question`, mặc định tắt.

- **Tắt** (mặc định): lời giải chỉ giải câu hiện tại, không viết phần câu hỏi tương đương.
- **Bật:** sau dòng cuối cùng của lời giải (sau 4 dòng `✔`/`✘` khi lời giải đầy đủ, hoặc sau dòng giải thích cuối cùng khi lời giải ngắn gọn), thêm khối dưới đây, mỗi dòng một đoạn:

```markdown
**Hướng dẫn giải các câu tương đương**
**Cách thông thường:** [Dữ kiện có sẵn và dữ kiện cần tính; công thức cần dùng; các bước giải; cạm bẫy khi đọc đề]
**Cách ngắn gọn:** [Cách giải ngắn hơn, chỉ khi thật sự có]
```

- Chỉ viết khối này cho câu có tính toán hoặc có cách giải tổng quát; không viết cho câu chỉ hỏi lại kiến thức (nhận biết). Đề không ghi thẻ mức độ: chỉ dựa vào nội dung của câu.
- Dòng `**Cách ngắn gọn:**` chỉ có khi có cách ngắn hơn cách thông thường, và không bao giờ có ở câu không tính toán.
- Công thức trong khối viết như công thức của lời giải. Câu có công thức chính thì công thức đó đặt riêng một dòng `$$..$$`, ngay sau dòng `**Cách thông thường:**`; không có thì không viết dòng này.
- Với Tiếng Anh, "công thức" là cấu trúc câu, viết bằng chữ thường trong dòng `**Cách thông thường:**`, không dùng `$..$`, và không có dòng `**Cách ngắn gọn:**`.
- Khối thuộc lời giải của câu: nằm ngay sau lời giải, trước câu tiếp theo, trước tiêu đề tiếp theo và trước dòng đóng nhóm (nếu nền tảng có).
- Khối chỉ hướng dẫn cách giải dạng câu đó; không thêm câu hỏi mới vào đề.

### 5.5 Câu chùm

- `groups: on`: `**[DIV]**` mở nhóm câu dùng chung dữ kiện (tư liệu, ảnh, bài đọc) mà OLM được đảo thứ tự câu con; `**[DIV][FIX]**` mở nhóm cố định thứ tự, bắt buộc cho bài đọc đục lỗ và cho chuỗi câu dùng kết quả của câu trước; `**[ONE]**` đóng nhóm, bắt buộc, ngay sau câu con cuối cùng (sau cả lời giải của câu đó). Mỗi thẻ là một đoạn thường, in đậm, đứng riêng; tuyệt đối không đặt `#` trước thẻ (`OLM-01`). Dữ kiện chung viết một lần, ngay dưới thẻ mở; sau đó là các câu con theo mẫu của loại câu (mục 4).
- `groups: off`: tách thành các câu độc lập, chép lại dữ kiện chung vào từng câu con; không còn câu nào dùng chung dữ kiện mà chưa tách (`OLM-01`).
- Tiếng Anh luôn chia nhóm bằng `# PART [STT]`, kể cả khi `groups: off`. `[DIV]` hoặc `[DIV][FIX]` … `[ONE]` chỉ dùng cho nhóm câu dùng chung một bài đọc (bài đục lỗ, bài đọc hiểu), và luôn dùng cho các nhóm đó; câu sắp xếp và câu đơn đứng độc lập dưới tiêu đề PART của chúng.

### 5.6 Phần Tiếng Anh (PART)

Dùng cho đề Tiếng Anh và phần Tiếng Anh của các loại đề khác.

- Mỗi nhóm câu có một tiêu đề `# PART [STT]: [Lời dẫn đề gốc]` (Heading 1), tên lấy theo lời dẫn của đề gốc. Câu: `## **Question [STT].**`, số theo `numbering`; đáp án đúng `**[A]{.underline}.**`.
- **Bài đục lỗ:** `**[DIV][FIX]**` … `**[ONE]**`. Chỗ trống của mỗi bài đánh lại từ `(1)`, `(2)` …, không giữ số câu của đề; lời dẫn ghi `numbered blanks from 1 to [N]` (`OLM-06`). Chỗ trống giữ dạng gạch `______`, không gạch chân. Mỗi câu con trích nguyên câu chứa chỗ trống (với số đã đánh lại). `**Dịch:**` là bản dịch trọn câu, in đậm từ điền vào; tiếp theo là dẫn chứng ngữ pháp, ngữ nghĩa.
- **Bài sắp xếp** (không có bài đọc chung, không có `[DIV]`): các câu bị xáo trộn, mỗi câu một đoạn, nhãn `a.`, `b.`, `c.` … hoặc `(a)`, `(b)`, `(c)` …; không dùng `a)`, `b)` (`OLM-06`). Dòng nguồn của câu (ví dụ `(Adapted from Global Success)`), nếu đề gốc có, viết như dòng nguồn của tư liệu (căn phải, in nghiêng) và luôn đặt sau câu lẻ cuối cùng (sau cả dòng ký tên của lá thư), trước phương án A, dù đề gốc in dòng này sau phương án D; đề gốc không có thì không viết. Bộ quy tắc gốc không nêu dòng này; mẫu viết nó như mọi dòng nguồn của tư liệu, giống mẫu Azota. `**Dịch:**` là bản dịch trọn đoạn theo thứ tự đúng; tiếp theo là dẫn chứng logic nối câu.
- **Bài đọc hiểu:** `**[DIV]**` … `**[ONE]**` sau câu cuối của bài. Bài đọc giữ nguyên từ in đậm, từ gạch chân và ký hiệu vị trí `[I]` … `[IV]` nếu có. `**Dịch:**` là bản dịch đoạn văn liên quan; tiếp theo là câu trích từ bài đọc chứa thông tin trả lời.

### 5.7 Tư liệu

Tư liệu của một câu nằm ngay dưới tiêu đề câu; tư liệu dùng chung nằm ngay dưới thẻ mở nhóm; mỗi đoạn tư liệu là một đoạn. Bảng viết bằng bảng Markdown, các cột căn giữa, ô tiêu đề cột và ô đầu mỗi hàng in đậm. Khối mã: mỗi dòng mã là một dòng của khối, không gộp dòng.

### 5.8 Công thức

- **Dùng công thức ở đâu (đồng bộ toàn đề):** mọi công thức, biểu thức, biến số, phân số, lũy thừa, chỉ số, căn thức, tích phân, vectơ, khoảng, đoạn và ký hiệu toán – lý – hóa đều viết bằng `$..$` (trong dòng) hoặc `$$..$$` (dòng riêng, căn giữa), ở mọi vị trí: câu hỏi, phương án, `**Tóm tắt:**`, lời giải và cả 4 dòng `✔`/`✘`. Ví dụ `$x$`, `$e^x$`, `$x^\alpha$`, `$v = 5\text{ m/s}$`, `$\mathrm{H_2O}$`. Không viết công thức bằng chữ chay như `e^x`, `x^α`, `a/b`, `√`, `∫` (`FMT-01`).
- **Không dùng công thức** cho chữ thường, số đếm, năm, thời gian thông thường (`2025`, `50 phút`, `Câu 1`) và cho môn không có công thức (Ngữ văn, Tiếng Anh …). File loại đề nêu rõ phần nào của đề dùng công thức.
- **Quy ước ký hiệu, mã chương trình (Tin học):** theo quy tắc chung của plugin (dấu phẩy thập phân, đơn vị, vectơ, góc, khoảng, hóa học, mã chương trình nhắc lại ngoài khối mã), giống nhau trên mọi nền tảng; mẫu này không ghi lại.

### 5.9 Ngoài phạm vi mẫu

Theo quy tắc chung của plugin, giống nhau trên mọi nền tảng, mẫu này không ghi lại: cách viết Markdown để Pandoc hiểu đúng (dòng trống giữa hai thành phần, thoát `\+`, `\-`, `\*`, `\>`, `1\.` ở đầu dòng, khối căn giữa, căn phải, khối mã, ảnh trong `media/`); chỗ bất thường của đề nguồn và dòng đánh dấu: theo quy tắc chung của plugin (`DAT-01` … `DAT-06`), chỗ số câu nhảy là bình thường (ví dụ mã chủ đề của HSA) do file loại đề nói; định dạng Word (phông, cỡ chữ, màu chữ) do file Word mẫu lo.

## 6. Quy tắc riêng

- Không thêm `#` sau nhãn phương án, nhận định: không có `#` thì OLM tự đảo phương án.
- Cấm dấu `*` trước nhãn và dòng `Đáp án: A`: đó là cách đánh dấu của Azota, OLM không nhận ra (`OLM-02`).
- Mỗi đáp án trả lời ngắn tối đa **4 ký tự số** (`0`–`9`, `-`, `,`, `.`). Số quá lớn hoặc quá nhỏ: đổi đơn vị, hoặc ghi lũy thừa của 10 ở cuối câu hỏi (`OLM-05`): `[[..]]` chứa giá trị đã chia cho $10^{x}$; câu hỏi kết thúc bằng `$(10^{x})$`, rồi tới đơn vị trong ngoặc. Ví dụ điện tích $2{,}5 \cdot 10^{-6}$ C: câu hỏi viết `… điện tích của tụ $(10^{-6})$ (C).`, đáp án `[[2,5||2.5]]`.

## 7. Bảng kiểm và lỗi

### 7.1 Bảng kiểm

- [ ] File đề mở đầu bằng khối metadata đúng mục 1 (`META-01` … `META-03`).
- [ ] Đủ câu, không nhảy số (chỗ lệch đã có `**[???]**`); số câu đúng `numbering` (liên tục toàn đề, hoặc đặt lại `1..N` theo phần, PART kèm `from 1 to N`); chỗ trống bài đục lỗ luôn đánh lại `(1)`, `(2)` …
- [ ] Câu chùm đúng `groups`: `on` thì `**[DIV]**`, `**[DIV][FIX]**` là đoạn thường, không có `#`, và mọi nhóm mở được đóng bằng `**[ONE]**` ngay sau câu con cuối; `off` thì đã tách và chép dữ kiện chung; Tiếng Anh luôn có `PART`, và `[DIV]` … `[ONE]` chỉ quanh nhóm câu dùng chung một bài đọc.
- [ ] Nhãn đúng: chỉ gạch chân chữ cái nhãn của đáp án đúng `**[A]{.underline}.**`, không gạch chân dấu chấm, không có `*`, `Đáp án: A` hay `#` sau nhãn; câu Đúng – Sai có `[TF]`; câu trả lời ngắn có `**Trả lời:** [[...]]`, tối đa 4 ký tự số; lời giải mở đầu `**[HDG] Giải thích:**`; đúng một dấu cách sau mọi nhãn (`Câu 1.`, `A.`).
- [ ] `✔`, `✘` đúng ký tự Unicode, dòng phân tích không lặp nhãn; lời giải đúng `solution_detail`; dòng `**Dịch:**` đúng `translation`; khối câu hỏi tương đương chỉ có khi `equivalent_question: true`.
- [ ] Chỉ nhãn in đậm, nội dung không in đậm; file `.md` không còn thẻ HTML (`<u>`, `<b>`, `<i>`, `<br>`, `<p align>`, `<code>`).
- [ ] Công thức đồng bộ toàn đề (câu hỏi, phương án, `Tóm tắt:`, lời giải và 4 dòng `✔`/`✘`), không còn công thức viết chữ chay, không có `\ce{}`.
- [ ] Đủ câu, đủ ảnh, nội dung khớp đề nguồn (`PKG-02`).

### 7.2 Bảng lỗi

| Mã | Lỗi | Cách sửa |
|---|---|---|
| `META-01` | File đề không mở đầu bằng khối metadata | Thêm khối metadata ở dòng 1 (mục 1) |
| `META-02` | Thiếu hoặc để trống khóa bắt buộc, có khóa lạ hay khóa cũ (`stage`, `code`), hoặc giá trị sai dạng (`version` không phải `x.y.z`; `platform`, `exam`, `status`, `lang` ngoài các giá trị cho phép; danh sách `subject` sai dạng) | Sửa theo bảng trường ở mục 1; khóa cũ thì xóa dòng |
| `META-03` | `platform` khác nền tảng dùng để kiểm đề | Ghi đúng nền tảng của đề |
| `OLM-01` | Sai cấu trúc `[DIV]`, `[DIV][FIX]`, `[ONE]` hoặc sai chế độ câu chùm | `on`: thẻ là đoạn thường in đậm, không có `#`; mọi nhóm mở đóng bằng `**[ONE]**`. `off`: tách độc lập, chép dữ kiện chung vào từng câu |
| `OLM-02` | Gạch chân sai nhãn, in đậm nội dung, hoặc dùng cú pháp Azota | Chỉ in đậm nhãn; chỉ gạch chân chữ cái nhãn đúng `**[A]{.underline}.**`, không gạch chân dấu chấm; bỏ `*` và dòng `Đáp án: A` |
| `OLM-03` | Thiếu thẻ OLM (`[TF]`, `[[...]]`, `[HDG]`) hoặc sai nhãn phần, nhãn câu | Câu Đúng – Sai có `[TF]`; câu trả lời ngắn có `**Trả lời:** [[...]]`; lời giải mở đầu `**[HDG] Giải thích:**`; `# PHẦN 1` dùng số Ả Rập; `Câu [STT].` dùng dấu chấm |
| `OLM-04` | Dùng `X`, `x`, `✓`, `✗`, emoji, hoặc lặp nhãn `A.`, `B.` trong dòng phân tích | Dùng `✔` (U+2714), `✘` (U+2718); chỉ trích nội dung phương án |
| `OLM-05` | Đáp án trả lời ngắn quá 4 ký tự số | Đổi đơn vị, hoặc ghi `$(10^{x})$` trước đơn vị ở cuối câu hỏi và chia đáp án cho $10^{x}$ (mục 6) |
| `OLM-06` | Chỗ trống bài đục lỗ không đánh lại số, hoặc bài sắp xếp dùng `a)`, `b)` | Đánh lại `(1)`, `(2)` … kèm `from 1 to N` cho từng bài; bài sắp xếp dùng `a.`, `b.` hoặc `(a)`, `(b)` |
| `FMT-01` | Còn thẻ HTML hoặc công thức viết chữ chay | Viết bằng cú pháp `.md` của plugin: `**..**`, `*..*`, `[..]{.underline}`, `$..$` |
| `PKG-02` | Thiếu câu, thiếu ảnh, lệch nội dung so với đề nguồn | Đối chiếu bảng kiểm mục 7.1 với đề nguồn |
