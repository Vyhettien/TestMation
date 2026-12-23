---
template: azota
version: 0.12.23
platform: azota
file: exam
exam: mixed
name: Mixed
settings: [numbering, groups, solution_detail, equivalent_question, azota_answer_style, essay_numeric]
---

# Loại đề Mixed (`mixed`)

Đề GDPT 2025 có ba phần: trắc nghiệm nhiều lựa chọn, Đúng–Sai, trả lời ngắn (đề môn Tiếng Anh dùng `mixed_en`). Chỗ nào file này nói khác `platform.md` thì theo file này.

## 1. Metadata

Front matter: `exam: mixed`, `name` theo `template.json`, `settings` là các khóa của mục 2. Đề sinh ra ghi `exam: mixed` (platform.md mục 1).

## 2. Setting

Setting chỉ đổi trong `settings.json` của mẫu (`testmation config set <khóa> <giá trị>` hoặc skill `tm-setting`), không sửa mẫu.

| Khóa | Kiểu | Lựa chọn | Mặc định | Tác dụng |
|---|---|---|---|---|
| `numbering` | chuỗi | 3: `platform`, `per_part`, `continuous` | `platform` | `platform`, `per_part`: mỗi `# PHẦN` bắt đầu lại từ `Câu 1`. `continuous`: liên tục từ `Câu 1` ở phần đầu tiên có trong đề |
| `groups` | chuỗi | 3: `platform`, `on`, `off` | `platform` | `platform`, `off`: tách độc lập, chép lại dữ kiện chung vào từng câu con. `on`: `# Câu hỏi chùm [STT].`, số tăng dần từ 1 trong cả đề (platform.md mục 5.5) |
| `solution_detail` | chuỗi | 2: `full`, `brief` | `full` | `full`: PHẦN I, II có bốn dòng `✔`/`✘`; PHẦN III có `**Tóm tắt:**`. `brief`: bỏ các dòng đó |
| `equivalent_question` | bool | 2: `true`, `false` | `false` | `true`: thêm khối câu hỏi tương đương (platform.md mục 5.4) |
| `azota_answer_style` | số | 2: `1`, `2` | `1` | Chỉ PHẦN I. `1`: dòng `Đáp án: A`. `2`: phương án đúng viết `\***A.**`, bỏ dòng `Đáp án: A`. PHẦN II, III như nhau ở cả hai cách |
| `essay_numeric` | chuỗi | 2: `short_answer`, `skip` | `short_answer` | Câu tự luận có đáp số. `short_answer`: chuyển hết sang PHẦN III (trả lời ngắn). `skip`: không đưa vào đề; ghi từng câu vào `report.md` (mục `Cần xem lại`, kèm chữ của đề gốc) |

Không áp dụng: `translation` (đề không có câu tiếng Anh).

## 3. Cấu trúc đề

- Đề có tối đa ba phần, theo đúng thứ tự: `# PHẦN I: TRẮC NGHIỆM NHIỀU LỰA CHỌN`, `# PHẦN II: TRẮC NGHIỆM ĐÚNG – SAI`, `# PHẦN III: TRẮC NGHIỆM TRẢ LỜI NGẮN`. Tiêu đề phần bắt buộc dùng số La Mã và viết đúng như trên.
- Phần nào đề nguồn không có (ví dụ đề Lịch sử chỉ có `PHẦN I` và `PHẦN II`) thì không viết tiêu đề phần đó, không để tiêu đề phần rỗng; đánh số liên tục thì bắt đầu từ `Câu 1` ở phần đầu tiên có trong đề.
- Đánh số, câu hỏi chùm, chữ ngoài câu hỏi: theo platform.md mục 3.

## 4. Bố cục

Mỗi dòng trong các khung ```markdown của file này là một đoạn; khi viết file `.md`, cách hai đoạn bằng một dòng trống (trừ các dòng của một bảng hoặc một khối mã).

Chữ trong `[...]` là chỗ điền nội dung. Mỗi mẫu viết ở Cách 1, lời giải đầy đủ; dòng dưới mẫu nêu cách viết theo setting khác.

### 4.1 PHẦN I: Trắc nghiệm nhiều lựa chọn

```markdown
# PHẦN I: TRẮC NGHIỆM NHIỀU LỰA CHỌN
## **Câu [STT]:** [Nội dung câu hỏi]
[Tư liệu, ảnh, code ... nếu có]
**A.** [Phương án A]
**B.** [Phương án B]
**C.** [Phương án C]
**D.** [Phương án D]
**Lời giải**
Đáp án: A
**Giải thích:**
[Các bước làm, dẫn chứng]
**✔** “[Phương án A]”: **ĐÚNG.** [Lý do]
**✘** “[Phương án B]”: **SAI.** [Lý do]
**✘** “[Phương án C]”: **SAI.** [Lý do]
**✘** “[Phương án D]”: **SAI.** [Lý do]
```

Cách 2: phương án đúng viết `\***A.** [Phương án A]` và bỏ dòng `Đáp án: A`; các dòng còn lại giữ nguyên. `brief`: bỏ bốn dòng `✔`/`✘`.

### 4.2 PHẦN II: Trắc nghiệm Đúng – Sai

```markdown
# PHẦN II: TRẮC NGHIỆM ĐÚNG – SAI
## **Câu [STT]:** [Nội dung câu dẫn]
[Tư liệu, ảnh, code ... nếu có]
\***a)** [Nhận định đúng]
**b)** [Nhận định sai]
\***c)** [Nhận định đúng]
**d)** [Nhận định sai]
**Lời giải**
**Giải thích:**
[Các bước làm]
**✔** “[Nhận định a]”: **ĐÚNG.** [Lý do]
**✘** “[Nhận định b]”: **SAI.** [Lý do]
**✔** “[Nhận định c]”: **ĐÚNG.** [Lý do]
**✘** “[Nhận định d]”: **SAI.** [Lý do]
```

Ở cả hai cách, nhận định đúng viết `\***a)**`, lời giải không có dòng `Đáp án:`. `brief`: bỏ bốn dòng `✔`/`✘`.

### 4.3 PHẦN III: Trắc nghiệm trả lời ngắn

```markdown
# PHẦN III: TRẮC NGHIỆM TRẢ LỜI NGẮN
## **Câu [STT]:** [Nội dung câu hỏi] ([đơn vị nếu có])
[Tư liệu, ảnh, code ... nếu có]
**Lời giải**
Đáp án: [tối đa 4 ký tự] | [Đáp án tương đương]
**Tóm tắt:**
[Dữ kiện → Cần tìm]
**Giải thích:**
[Công thức và các bước giải]
$$[Công thức căn giữa]$$
[Thay số, chốt đáp án, lưu ý cạm bẫy]
```

Ở cả hai cách đều có dòng `Đáp án:`. `brief`: bỏ dòng `**Tóm tắt:**` và dòng dữ kiện ngay dưới nó.

### 4.4 Câu hỏi chùm (`groups: on`)

```markdown
# Câu hỏi chùm [STT].
[Lời dẫn của đề gốc, số câu sửa theo số đang dùng, ví dụ: Sử dụng các thông tin sau cho Câu [X] và Câu [X + 1]:]
[Dữ kiện chung: tư liệu, ảnh, bảng]
## **Câu [X]:** [Nội dung câu hỏi con 1]
**A.** [Phương án A]
**B.** [Phương án B]
**C.** [Phương án C]
**D.** [Phương án D]
**Lời giải**
Đáp án: A
**Giải thích:**
[Các bước làm, dẫn chứng]
**✔** “[Phương án A]”: **ĐÚNG.** [Lý do]
**✘** “[Phương án B]”: **SAI.** [Lý do]
**✘** “[Phương án C]”: **SAI.** [Lý do]
**✘** “[Phương án D]”: **SAI.** [Lý do]
## **Câu [X + 1]:** [Nội dung câu hỏi con 2]
[Phương án hoặc nhận định, rồi lời giải, theo mẫu của phần chứa nhóm]
```

`groups: off` (mặc định), hoặc nhóm có câu đơn đứng sau trong cùng phần: không có tiêu đề nhóm; bỏ lời dẫn nêu số câu, chép dữ kiện chung vào từng câu con, ngay dưới tiêu đề câu.

### 4.5 Tư liệu văn bản

Dòng tên, dòng nguồn chỉ viết khi đề gốc có, chép đúng chữ của đề gốc (áp dụng cả mục 4.6).

```markdown
## **Câu [STT]:** [Nội dung câu hỏi]
::: {custom-style="TM Center"}
**[TÊN TƯ LIỆU]**
:::
[Nội dung, mỗi đoạn một dòng]
::: {custom-style="TM Right"}
*(Nguồn: [Tên nguồn])*
:::
**A.** [Phương án A]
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

### 4.7 Khối code (Tin học)

````markdown
```
[Dòng code 1]
[Dòng code 2]
```
````

### 4.8 Câu hỏi tương đương (`equivalent_question: true`)

Đặt ngay sau dòng cuối của lời giải (sau bốn dòng `✔`/`✘`, hoặc sau dòng giải thích cuối khi `brief`), chỉ ở câu có tính toán hoặc có cách giải tổng quát.

```markdown
**Hướng dẫn giải các câu tương đương**
**Cách thông thường:** [Dữ kiện có sẵn và dữ kiện cần tính; công thức cần dùng; các bước giải; cạm bẫy khi đọc đề]
$$[Công thức chính, nếu câu có]$$
**Cách ngắn gọn:** [Cách giải ngắn hơn, chỉ khi thật sự có]
```

## 5. Quy ước

- Đơn vị (nếu có) của câu trả lời ngắn ghi trong ngoặc ở cuối nội dung câu hỏi.
- Công thức theo platform.md mục 5.7, ở mọi môn có công thức. Quy tắc đi theo nội dung, không theo tên môn: phép tính, biểu thức viết bằng `$...$` ở mọi môn. Địa lí, Lịch sử: số liệu, tỉ lệ phần trăm, năm trong đề và trong bảng viết như đề gốc, không dùng `$...$`; chỉ phép tính trong lời giải (ví dụ tính tỉ lệ, tốc độ tăng trưởng) viết bằng `$...$`. Tin học: theo ngoại lệ mã chương trình của platform.md.

## 6. Quy tắc riêng

### 6.1 Câu tự luận

- Câu tự luận có đáp số: theo `essay_numeric` (mục 2).
- Câu tự luận có đáp án không phải là số (bài nghị luận, bài chứng minh …) không chuyển thành câu trả lời ngắn và không đưa vào đề: ghi từng câu vào `report.md` (mục `Cần xem lại`, kèm chữ của đề gốc). Đề chỉ gồm những câu như vậy (ví dụ đề Ngữ văn) thì không làm được trên nền tảng này: ghi rõ điều đó trong `report.md` và trong câu trả lời cuối. Với `essay_numeric: skip`, đề không còn câu nào cũng xử lý như vậy.

### 6.2 Đáp án PHẦN III (`AZO-04`)

- Đáp án tối đa 4 ký tự, chỉ gồm chữ số `0`–`9`, dấu `-`, dấu `,` và dấu `.`; nhiều cách viết tương đương ngăn bằng ` | `, ví dụ `Đáp án: 2,5 | 2.5`.
- Số quá lớn hoặc quá nhỏ: đổi đơn vị, hoặc ghi `$(10^{x})$` trước đơn vị ở cuối câu hỏi và ghi ở dòng `Đáp án:` giá trị đã chia cho $10^{x}$, để đáp án còn trong 4 ký tự (platform.md mục 5.2).

## 7. Bảng kiểm và lỗi

### 7.1 Bảng kiểm

- [ ] Mỗi tiêu đề phần có trong đề viết đúng chữ như mục 3, số La Mã `I`, `II`, `III`, đúng thứ tự; không có tiêu đề phần rỗng.
- [ ] Không còn câu tự luận: câu có đáp số đã chuyển sang PHẦN III (`short_answer`) hoặc đã ghi vào `report.md` (`skip`); câu không có đáp số đã ghi vào `report.md`.
- [ ] Mọi đáp án PHẦN III tối đa 4 ký tự, đúng tập ký tự được dùng (`AZO-04`).
- [ ] Câu Đúng–Sai đủ bốn nhận định a, b, c, d; nhận định đúng có `\***` ở cả hai cách.

### 7.2 Bảng lỗi

Không có mã riêng; dùng `AZO-xx` của platform.md mục 7.2.
