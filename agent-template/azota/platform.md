---
template: azota
version: 0.12.23
platform: azota
file: platform
---

# Mẫu Azota: quy ước chung

Cách viết đề nạp lên Azota cho mọi loại đề của mẫu (`exams/*.md`; `sample.md` viết đúng các quy ước này); chỗ nào file loại đề nói khác thì theo file loại đề.

## 1. Metadata

Front matter của file này: `template`, `version`, `platform` giống nhau ở mọi file của mẫu; `file: platform` (file loại đề ghi `file: exam` cùng `exam`, `name`, `settings`).

Mọi file đề sinh ra (`<tên đề>.md`) bắt buộc mở đầu bằng khối metadata (dòng 1 là `---`), một dòng trống sau `---` đóng:

```markdown
---
template: azota
version: 0.12.23
platform: azota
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

`testmation check` báo lỗi (sửa hết trước khi build) khi:

| Mã | Lỗi |
|---|---|
| `META-01` | File không mở đầu bằng khối metadata |
| `META-02` | Thiếu hoặc để trống khóa bắt buộc, có khóa lạ hay khóa cũ (`stage`, `code`), hoặc giá trị sai dạng (`version` không là `x.y.z`; `platform`, `exam`, `status`, `lang` ngoài các giá trị trên; danh sách `subject` sai dạng) |
| `META-03` | `platform` khác nền tảng dùng để kiểm tra đề |

## 2. Setting

Setting chỉ đổi trong file thiết lập của mẫu (`settings.json`, bằng `testmation config set <khóa> <giá trị>` hoặc skill `tm-setting`), không sửa mẫu. Mỗi setting áp dụng thống nhất cho cả đề.

| Khóa | Kiểu | Lựa chọn | Mặc định | Tác dụng |
|---|---|---|---|---|
| `numbering` | chuỗi | 3: `platform`, `per_part`, `continuous` | `platform` | Đánh số câu. `per_part`: đặt lại từ `Câu 1` ở mỗi `# PHẦN` (tiếng Anh: `Question 1` ở mỗi `# PART`). `continuous`: liên tục từ `Câu 1` tới hết đề |
| `groups` | chuỗi | 3: `platform`, `on`, `off` | `platform` | Câu hỏi chùm (mục 5.5). `on`: giữ nhóm. `off`: tách thành câu độc lập |
| `solution_detail` | chuỗi | 2: `full`, `brief` | `full` | Mức chi tiết lời giải (mục 5.3). `full`: đầy đủ. `brief`: ngắn gọn |
| `equivalent_question` | bool | 2: `true`, `false` | `false` | `true`: thêm khối câu hỏi tương đương vào lời giải (mục 5.4). `false`: không |
| `azota_answer_style` | số | 2: `1`, `2` | `1` | Đánh dấu đáp án câu nhiều lựa chọn (mục 4.1). `1` (Cách 1): dòng `Đáp án: A` trong lời giải. `2` (Cách 2): dấu `*` ngay trước nhãn của phương án đúng |
| `translation` | bool | 2: `true`, `false` | `true` | Câu tiếng Anh (`mixed_en`, phần tiếng Anh của `hsa`, `vact`). `true`: lời giải có dòng `**Dịch:**`. `false`: bỏ dòng `**Dịch:**`, phần còn lại của lời giải giữ nguyên |
| `essay_numeric` | chuỗi | 2: `short_answer`, `skip` | `short_answer` | Chỉ `mixed`: câu tự luận có đáp số. `short_answer`: chuyển thành câu trả lời ngắn. `skip`: không đưa vào đề, ghi vào `report.md` |

Giá trị `platform` của `numbering` và `groups` nghĩa là theo mặc định của Azota (`per_part`, `off`) cho mọi loại đề; file loại đề không đặt mặc định riêng.

## 3. Cấu trúc đề

### 3.1 Tiêu đề và thứ tự

- Cấp 1 (`#`): tiêu đề phần `# PHẦN [số]: [TÊN PHẦN]` (cách viết số theo loại đề; `mixed_en` không có tiêu đề phần); tiêu đề nhóm `# Câu hỏi chùm [STT].` (mục 5.5); tiêu đề PART `# PART [STT]: [Lời dẫn của đề gốc]` (mục 5.6).
- Cấp 2 (`##`), mỗi câu một tiêu đề: `## **Câu [STT]:** [Nội dung câu hỏi]` (sau số là dấu hai chấm); câu tiếng Anh `## **Question [STT].** [Nội dung câu hỏi]` (sau số là dấu chấm).
- Thứ tự trong một câu: tiêu đề câu, rồi tư liệu, ảnh, bảng, khối code (nếu có), rồi phương án hoặc nhận định, cuối cùng là lời giải.

### 3.2 Đánh số câu

Theo `numbering` (mục 2). Đặt lại theo PART thì sửa khoảng số trong lời dẫn PART cho khớp (`from 1 to N`).

### 3.3 Chữ nằm ngoài câu hỏi

**Chữ nằm ngoài câu hỏi của đề nguồn:**

- **Đầu đề và cuối đề** (tên bộ, sở, kì thi, môn, thời gian làm bài, mã đề, dòng họ tên, số báo danh, dòng `HẾT` hoặc `THE END`, lời dặn thí sinh và giám thị ở cuối đề): bỏ, vì không thuộc câu hỏi nào.
- **Dòng hướng dẫn của phần** (ví dụ `PHẦN I. Thí sinh trả lời từ câu 1 đến câu 18. Mỗi câu hỏi thí sinh chỉ chọn một phương án.`): tiêu đề `# PHẦN` ở trên thay cho dòng này, không chép lại. Lời dẫn của nhóm câu tiếng Anh thành tiêu đề `# PART` (mục 5.6).
- **Lời dẫn của nhóm câu** (ví dụ `Sử dụng các thông tin sau cho Câu 3 và Câu 4:`, `Dùng thông tin sau để trả lời câu 5 và câu 6:`): giữ nguyên chữ của đề gốc, chỉ sửa số câu trong đó theo số đang dùng (ví dụ ở phần trả lời ngắn của đề đánh số liên tục, `cho Câu 1 và Câu 2` thành `cho Câu 23 và Câu 24`). Câu hỏi chùm bật: lời dẫn là đoạn đầu tiên ngay dưới tiêu đề nhóm `# Câu hỏi chùm [STT].`, trước dữ kiện chung; đề gốc viết lời dẫn và dữ kiện liền một đoạn thì giữ một đoạn. Câu hỏi chùm tắt, và nhóm phải tách theo mục 5.5: bỏ phần lời dẫn nêu số câu, chỉ chép dữ kiện vào từng câu con.
- **Dữ kiện dùng cho cả đề** (ví dụ dòng `Cho biết:` các hằng số ở đầu đề Vật lí) không phải đầu đề: giữ nguyên văn và chép vào mỗi câu dùng tới, ngay dưới tiêu đề câu, như tư liệu của câu.

## 4. Bố cục

Mỗi dòng trong các khung ```markdown của file này là một đoạn; khi viết file `.md`, cách hai đoạn bằng một dòng trống (trừ các dòng của một bảng hoặc một khối mã).

Chữ trong `[...]` là chỗ điền nội dung.

### 4.1 Câu nhiều lựa chọn

```markdown
**A.** [Phương án A]
**B.** [Phương án B]
**C.** [Phương án C]
**D.** [Phương án D]
**Lời giải**
Đáp án: A
```

Cách 2 (`azota_answer_style: 2`): phương án đúng viết `\***A.** [Phương án A]` (một dấu `*` thật ngay trước nhãn in đậm); lời giải không có dòng `Đáp án:`.

### 4.2 Câu Đúng–Sai

Ở cả hai cách: nhận định đúng viết `\***a)**`, nhận định sai `**b)**`; lời giải không có dòng `Đáp án:`.

```markdown
\***a)** [Nhận định đúng]
**b)** [Nhận định sai]
\***c)** [Nhận định đúng]
**d)** [Nhận định sai]
**Lời giải**
```

### 4.3 Bốn dòng ✔/✘

Mẫu ứng với đáp án A; câu Đúng–Sai thay bằng nhận định a, b, c, d.

```markdown
**✔** “[Phương án A]”: **ĐÚNG.** [Lý do]
**✘** “[Phương án B]”: **SAI.** [Lý do]
**✘** “[Phương án C]”: **SAI.** [Lý do]
**✘** “[Phương án D]”: **SAI.** [Lý do]
```

### 4.4 Câu hỏi chùm

```markdown
# Câu hỏi chùm [STT].
[Dữ kiện chung: tư liệu, ảnh, bài đọc]
## **Câu [STT]:** [Câu con 1]
[Phương án hoặc nhận định, rồi lời giải, theo mẫu của phần tương ứng]
## **Câu [STT + 1]:** [Câu con 2]
[...]
```

### 4.5 PART đục lỗ (gap-filling)

Mẫu PART (mục 4.5–4.7) theo Cách 1, lời giải đầy đủ, `translation: true`. Cách 2: như mục 4.1. `translation: false`: bỏ dòng `**Dịch:**`.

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
```

### 4.6 PART sắp xếp (arrangement)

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

### 4.7 PART đọc hiểu (reading comprehension)

```markdown
# PART [STT]: Read the following passage and mark the letter A, B, C, or D ...
::: {custom-style="TM Center"}
**[TIÊU ĐỀ BÀI ĐỌC]**
:::
[Bài đọc, mỗi đoạn một dòng; giữ nguyên **từ in đậm**, [từ gạch chân]{.underline}, ký hiệu [I] … [IV]]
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

### 4.8 Tư liệu: văn bản, bảng số liệu, khối code

Dòng tên tư liệu, tên bảng, dòng đơn vị và dòng nguồn trong các mẫu dưới đây chỉ viết khi đề gốc có, và chép đúng chữ của đề gốc; đề gốc không có dòng nào thì bỏ dòng đó, không tự đặt ra.

Tư liệu văn bản: tên căn giữa, in đậm; mỗi đoạn nội dung một dòng; dòng nguồn căn phải, in nghiêng.

```markdown
::: {custom-style="TM Center"}
**[TÊN TƯ LIỆU]**
:::
[Nội dung, mỗi đoạn một dòng]
::: {custom-style="TM Right"}
*(Nguồn: [Tên nguồn])*
:::
```

Bảng số liệu: tên bảng căn giữa, in đậm; dòng đơn vị và dòng nguồn căn phải, in nghiêng; ô tiêu đề cột và cột đầu in đậm; các cột căn giữa.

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

Khối code: mỗi dòng code giữ thành một dòng, không viết gộp dòng.

````markdown
```
[Dòng code 1]
[Dòng code 2]
```
````

## 5. Quy ước

### 5.1 Nhãn và chữ

- Phương án `**A.**`, `**B.**`, `**C.**`, `**D.**`; nhận định của câu Đúng–Sai `**a)**`, `**b)**`, `**c)**`, `**d)**`.
- Đúng một dấu cách sau mọi nhãn (`Câu 1:`, `Question 1.`, `A.`, `a)`).
- Chỉ in đậm nhãn. Nội dung câu hỏi, phương án, nhận định không in đậm (`AZO-02`). Chữ in đậm vốn có trong đề gốc thì giữ, trừ khi cả nội dung một câu, một phương án hay một nhận định in đậm: khi đó viết chữ thường.
- Mỗi thành phần (tiêu đề câu, đoạn tư liệu, ảnh, phương án, nhận định, từng dòng lời giải) là một đoạn riêng; không ngắt dòng bên trong một đoạn.
- Giữ nguyên văn đề và ký hiệu của đề nguồn, kể cả từ in đậm và từ gạch chân trong bài đọc (in đậm viết `**...**`, gạch chân viết `[...]{.underline}`).

### 5.2 Đáp án

- Câu nhiều lựa chọn: theo `azota_answer_style` (mục 4.1). Câu Đúng–Sai: mục 4.2.
- Câu trả lời ngắn, câu điền đáp án: không có phương án; ở cả hai cách, đáp án ghi ở dòng `Đáp án: [giá trị]` ngay dưới dòng `**Lời giải**`. Nhiều cách viết tương đương của cùng một đáp án ngăn bằng dấu `|` có dấu cách hai bên, ví dụ `Đáp án: 2,5 | 2.5`. Độ dài và ký tự được dùng theo loại đề (Mixed: tối đa 4 ký tự; HSA: được nhiều ký tự).
- Số quá lớn hoặc quá nhỏ: đổi đơn vị, hoặc ghi lũy thừa của 10 ở cuối câu hỏi: dòng `Đáp án:` chứa giá trị đã chia cho $10^{x}$; câu hỏi kết thúc bằng `$(10^{x})$`, rồi tới đơn vị trong ngoặc. Ví dụ điện tích $2{,}5 \cdot 10^{-6}$ C: câu hỏi viết `… điện tích của tụ $(10^{-6})$ (C).`, đáp án `Đáp án: 2,5 | 2.5` (`AZO-04`).

### 5.3 Lời giải

Lời giải nằm ngay sau phương án hoặc nhận định cuối cùng (câu trả lời ngắn: ngay sau nội dung câu). Các dòng theo thứ tự:

| Dòng | Có ở |
|---|---|
| `**Lời giải**` (in đậm, không có dấu hai chấm) | Mọi câu |
| `Đáp án: A` | Câu nhiều lựa chọn, Cách 1 |
| `Đáp án: [giá trị]` | Câu trả lời ngắn, câu điền đáp án |
| `**Tóm tắt:**`, rồi dòng `[Dữ kiện → Cần tìm]` | Câu trả lời ngắn, `solution_detail: full` |
| `**Giải thích:**`, rồi các dòng giải | Mọi câu |
| `**Dịch:** [bản dịch tiếng Việt]`, dòng đầu tiên sau `**Giải thích:**` | Câu tiếng Anh, `translation: true`, cả hai mức chi tiết |
| Bốn dòng `✔`/`✘` (mục 4.3) | Câu nhiều lựa chọn và câu Đúng–Sai, `solution_detail: full` |
| Khối câu hỏi tương đương (mục 5.4) | `equivalent_question: true` |

- Giải thích: các bước làm, dẫn chứng, mỗi ý một đoạn; công thức đứng riêng, căn giữa viết `$$...$$` trên một dòng riêng. Chỉ giải thích câu đang viết; không viết lan man sang câu khác.
- Câu tiếng Anh: sau dòng `**Dịch:**` (hoặc ngay sau `**Giải thích:**` khi `translation: false`) là dẫn chứng ngữ pháp, ngữ nghĩa hoặc trích câu chứa thông tin trả lời.
- Bốn dòng `✔`/`✘`: mỗi phương án (nhận định) một dòng, đủ bốn dòng. Bốn dòng theo thứ tự phương án A, B, C, D, ở mọi loại câu (câu đơn, câu con của nhóm, câu của PART tiếng Anh). Câu nhiều lựa chọn có đúng một dòng `✔` ở phương án đúng, ba dòng còn lại `✘`. Câu Đúng–Sai: theo thứ tự a, b, c, d; nhận định đúng dùng `**✔** “...”: **ĐÚNG.**`, nhận định sai dùng `**✘** “...”: **SAI.**`. Chỉ dùng `✔` (U+2714) và `✘` (U+2718); không dùng `X`, `x`, `✓`, `✗` hay emoji (`AZO-03`).
- `solution_detail: brief`: bỏ bốn dòng `✔`/`✘`; câu trả lời ngắn bỏ dòng `**Tóm tắt:**` và dòng dữ kiện ngay dưới nó. Giữ dòng `**Lời giải**`, dòng `Đáp án:` (nếu câu có), dòng `**Giải thích:**` với phần giải thích cốt lõi, và dòng `**Dịch:**` (khi `translation: true`).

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

### 5.5 Câu hỏi chùm

- **Bật** (`groups: on`): dùng tiêu đề nhóm cấp 1 `# Câu hỏi chùm [STT].` (mục 4.4), chỉ một cách viết này trong cả đề; `[STT]` là số tăng dần từ 1 trong cả đề, theo thứ tự xuất hiện, không đặt lại ở mỗi phần, nên tên nhóm không trùng (`AZO-06`). Dữ kiện chung (tư liệu, ảnh, bài đọc) đặt một lần ngay dưới tiêu đề nhóm, rồi tới các câu con.
- **Nhóm kết thúc ở đâu:** nhóm không có dòng đóng. Một nhóm kéo dài tới tiêu đề cấp 1 kế tiếp (tiêu đề phần, tiêu đề nhóm khác hoặc tiêu đề PART): mọi câu nằm giữa hai tiêu đề đó thuộc nhóm. Vì vậy, khi câu hỏi chùm bật, mọi nhóm có câu đơn đứng sau ở bất kỳ chỗ nào trong cùng phần (kể cả khi giữa nhóm và câu đơn còn nhóm khác, vì nhóm đó cũng phải tách) đều viết như khi tắt câu hỏi chùm (tách các câu con, chép dữ kiện chung vào từng câu), và ghi vào `report.md` (mục `Cần xem lại`) từng nhóm đã tách và lý do. Chỉ các nhóm đứng sau câu đơn cuối cùng của phần mới giữ tiêu đề nhóm.
- **Tắt** (`groups: off`): tách mỗi câu con thành một câu độc lập và chép lại dữ kiện chung vào từng câu (dưới tiêu đề câu, trước phương án). Không để lại câu nào còn dùng chung dữ kiện chưa tách (`AZO-01`). Dòng lời dẫn của nhóm (`**Dựa vào thông tin ... trả lời các câu từ [X] đến [Y]**`) không chép vào câu đã tách, vì khoảng câu `từ [X] đến [Y]` không còn đúng với một câu đứng riêng; chỉ chép tư liệu, ảnh, bảng, bài đọc.
- Phần tiếng Anh luôn chia nhóm bằng `# PART [STT]: [Lời dẫn của đề gốc]`, dù câu hỏi chùm bật hay tắt (`AZO-01`).

### 5.6 Phần tiếng Anh (PART)

Dùng cho `mixed_en` và phần tiếng Anh của `hsa`, `vact`; file loại đề nêu các nhóm PART của loại đề đó.

- Mỗi nhóm câu là một PART: `# PART [STT]: [Lời dẫn của đề gốc]`, tên PART lấy theo lời dẫn của đề gốc; PART luôn có, kể cả khi `groups: off` (`AZO-01`). Mỗi câu: `## **Question [STT].** [Nội dung câu hỏi]`.
- Đánh dấu đáp án như câu nhiều lựa chọn (mục 4.1). Không dùng công thức LaTeX cho chữ tiếng Anh.
- Lời giải: dòng `**Dịch:**` theo `translation` (mục 5.3), rồi dẫn chứng; lời giải đầy đủ có thêm bốn dòng `✔`/`✘`.
- **Đục lỗ** (mục 4.5): chỗ trống của mỗi bài đọc đặt lại từ `(1)`, `(2)` …, không giữ số câu toàn đề (`AZO-05`); chỗ trống giữ nguyên dạng `______`, không gạch chân; lời dẫn PART ghi `numbered blanks from 1 to [N]`, với N là số chỗ trống của bài; mỗi câu con trích nguyên câu của bài đọc chứa chỗ trống đã đặt lại số; trong dòng `**Dịch:**`, từ được điền vào in đậm.
- **Sắp xếp** (mục 4.6): không có bài đọc chung; mỗi câu là một đoạn hội thoại, lá thư hay đoạn văn bị xáo trộn. Các câu lẻ đánh dấu `a.`, `b.`, `c.` hoặc `(a)`, `(b)`, `(c)`, mỗi câu lẻ một dòng (không dùng `a)`, `b)`: mục 6). Dòng nguồn của câu (ví dụ `(Adapted from Global Success)`), nếu đề gốc có, viết như dòng nguồn của tư liệu (căn phải, in nghiêng) và luôn đặt sau câu lẻ cuối cùng (sau cả dòng ký tên của lá thư), trước phương án A, dù đề gốc in dòng này sau phương án D. Đề gốc không có thì không viết. Bộ quy tắc gốc không nêu dòng này; mẫu viết nó như mọi dòng nguồn của tư liệu, giống mẫu OLM.
- **Đọc hiểu** (mục 4.7): bài đọc giữ nguyên từ in đậm, từ gạch chân và các ký hiệu vị trí `[I]`, `[II]`, `[III]`, `[IV]` nếu có; dòng `**Dịch:**` dịch đoạn văn liên quan, sau đó trích câu chứa thông tin trả lời; dòng nguồn của bài đọc (ví dụ `(Adapted from ...)`), nếu đề gốc có, đặt ngay sau bài đọc, căn phải, in nghiêng.

### 5.7 Tư liệu, công thức, hình ảnh, chỗ bất thường

- Tư liệu (mục 4.8) đặt dưới tiêu đề câu (hoặc dưới tiêu đề nhóm khi dùng chung), trước phương án.
- Viết bằng công thức LaTeX cho mọi công thức, biểu thức, biến số, phân số, lũy thừa, chỉ số, căn thức, tích phân, vectơ, khoảng, đoạn và ký hiệu toán – lý – hóa (`$x$`, `$e^x$`, `$x^\alpha$`, `$v = 5\text{ m/s}$`, `$\mathrm{H_2O}$`), ở mọi vị trí: đề bài, phương án, nhận định, `**Tóm tắt:**`, `**Giải thích:**` và cả bốn dòng `✔`/`✘`. Áp dụng đồng bộ cả đề. Công thức trong dòng viết `$...$`; công thức đứng riêng, căn giữa viết `$$...$$` trên một dòng riêng.
- Không dùng công thức cho chữ thường, số đếm, năm, thời gian thông thường (`2025`, `50 phút`, `Câu 1`), và cho môn không có công thức (Ngữ văn, Tiếng Anh …); môn nào của HSA, V-ACT được viết công thức thì xem file loại đề. Không viết công thức bằng chữ chạy (`e^x`, `a/b`, `√`, `∫` gõ thẳng vào chữ) (`FMT-01`); ngoại lệ duy nhất: dòng `Đáp án:` (mục 6).
- **Quy ước ký hiệu, mã chương trình (Tin học):** theo quy tắc chung của plugin (dấu phẩy thập phân, đơn vị, vectơ, góc, khoảng, hóa học, mã chương trình nhắc lại ngoài khối mã), giống nhau trên mọi nền tảng; mẫu này không ghi lại.
- Danh sách lệnh LaTeX được dùng, cú pháp `.md` cho Pandoc, định dạng Word: theo quy tắc chung của plugin.
- Hình ảnh: ảnh nào được đưa vào đề, ảnh nào bỏ và ảnh đặt ở đâu theo quy tắc chung của plugin (`DAT-05`), giống nhau trên mọi nền tảng; file loại đề HSA, V-ACT ghi thêm ảnh riêng cần lấy hoặc bỏ.
- Chỗ bất thường: khi nào đánh dấu và viết dòng đánh dấu thế nào theo quy tắc chung của plugin (`DAT-01` … `DAT-06`), giống nhau trên mọi nền tảng; chỗ nào số câu nhảy là bình thường (ví dụ mã chủ đề của HSA) do file loại đề nói.

## 6. Quy tắc riêng

Azota nhận câu, phương án và đáp án từ chữ trong file Word, nên:

- Dấu `*` trước nhãn đúng (`\***A.**`, `\***a)**`) phải còn nguyên trong file Word; không được xóa. Không trộn hai cách: cả đề dùng một cách, và một câu không bao giờ vừa có `\***A.**` vừa có `Đáp án: A` (`AZO-02`). Dòng `Đáp án: ...` viết chữ thường, không in đậm.
- Dòng `Đáp án:` là chữ thường, không dùng `$...$`: phân số, số thập phân viết đúng như thí sinh gõ (`1/2`, `2,5`) để Azota so khớp đáp án, ví dụ `Đáp án: 1/2 | 0,5 | 0.5`; quy tắc công thức (`FMT-01`) không áp dụng cho dòng này.
- Trong ngoặc kép “ ” của dòng `✔`/`✘` chỉ trích nội dung của phương án hoặc nhận định, không lặp nhãn `A.`, `a)`, để Azota không tách nhầm (`AZO-03`).
- Câu lẻ của bài sắp xếp không dùng `a)`, `b)`: Azota dễ nhận nhầm sang câu Đúng–Sai (`AZO-05`).
- Bộ quy tắc gốc bọc mọi công thức bằng `$$...$$` khi dán thẳng vào trình Tự soạn đề thi trên web Azota, vì trình đó không nhận `$...$`. Cách đó không áp dụng cho file của plugin: đích là file Word, nên luôn viết như mục 5.7.

## 7. Bảng kiểm và lỗi

### 7.1 Bảng kiểm

- [ ] Có khối metadata đúng mục 1.
- [ ] Đủ câu như đề nguồn, đúng thứ tự, không nhảy số (câu lệch, chữ mờ đã gắn `**[???]**`; ảnh thiếu đã có dòng chèn ảnh); số câu đúng `numbering`, kể cả `Question` của phần tiếng Anh (đặt lại theo PART thì lời dẫn có `from 1 to N` khớp); chỗ trống của bài đục lỗ luôn đặt lại `(1)`, `(2)` ….
- [ ] Câu hỏi chùm đúng `groups`: bật thì chỉ dùng `# Câu hỏi chùm [STT].`, số tăng dần từ 1 trong cả đề, không còn câu đơn đứng sau nhóm trong cùng phần; tắt thì đã tách hết và đã chép dữ kiện chung; tiếng Anh luôn có `# PART`.
- [ ] Nhãn Azota đúng: Cách 1 có `Đáp án: A` chữ thường, hoặc Cách 2 có `\***A.**`, không trộn; câu Đúng–Sai viết `\***a)**` cho nhận định đúng; đáp án trả lời ngắn đúng giới hạn của loại đề; đúng một dấu cách sau mọi nhãn; chỉ nhãn in đậm.
- [ ] Lời giải đúng `solution_detail`; dòng `**Dịch:**` đúng `translation`; dòng `✔`/`✘` đúng ký tự, không lặp nhãn; phần câu hỏi tương đương chỉ có khi `equivalent_question: true`.
- [ ] Công thức đồng bộ cả đề (đề bài, phương án, `**Tóm tắt:**`, `**Giải thích:**`, dòng `✔`/`✘`); không còn công thức viết bằng chữ chạy; không có `\ce{}`.

### 7.2 Bảng lỗi

| Mã | Lỗi | Cách sửa |
|---|---|---|
| `AZO-01` | Sai chế độ câu hỏi chùm: tắt mà còn câu dùng chung dữ kiện chưa tách; bật mà không dùng đúng `# Câu hỏi chùm [STT].`, hoặc còn câu đơn đứng sau nhóm trong cùng phần; phần tiếng Anh không chia bằng `# PART` | Tắt: tách độc lập và chép dữ kiện chung vào từng câu. Bật: giữ `# Câu hỏi chùm [STT].` (tiếng Anh luôn `# PART [STT]`); nhóm có câu đơn đứng sau trong cùng phần thì tách như khi tắt |
| `AZO-02` | In đậm nội dung, mất dấu `*`, hoặc trộn Cách 1 và Cách 2 | Chỉ in đậm nhãn; giữ nguyên `\***A.**`, `\***a)**`; không để `\***A.**` và `Đáp án: A` cùng một câu |
| `AZO-03` | Dùng `X`, `x`, `✓`, `✗`, emoji; lặp nhãn trong dòng `✔`/`✘` | Dùng `✔` (U+2714), `✘` (U+2718); chỉ trích nội dung phương án |
| `AZO-04` | Đáp án Phần III của đề Mixed dài quá 4 ký tự | Đổi đơn vị, hoặc ghi `$(10^{x})$` trước đơn vị ở cuối câu hỏi và chia đáp án cho $10^{x}$ (mục 5.2) |
| `AZO-05` | Chỗ trống bài đục lỗ chưa đặt lại; bài sắp xếp dùng `a)`, `b)` | Đặt lại `(1)`, `(2)` … kèm `from 1 to N` cho từng bài; bài sắp xếp dùng `a.`, `b.` hoặc `(a)`, `(b)` |
| `AZO-06` | Trùng tên nhóm, ví dụ hai lần `# Câu hỏi chùm 1.` | Đặt tên nhóm duy nhất, tăng dần trong đề |
| `FMT-01` | Còn sót cú pháp thô (thẻ HTML) hoặc công thức viết bằng chữ chạy | Viết theo cú pháp file `.md` của plugin; công thức viết bằng `$...$` |
| `PKG-02` | Thiếu câu, thiếu ảnh, lệch nội dung so với đề nguồn | Đối soát lại theo bảng kiểm ở mục 7.1 |

Mã `META-01` … `META-03`: mục 1. Mã riêng của HSA (`HSA-01` … `HSA-03`) và V-ACT (`VACT-01`, `VACT-02`) nằm trong file loại đề.
