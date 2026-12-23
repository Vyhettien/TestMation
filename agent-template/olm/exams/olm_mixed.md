---
template: olm
version: 0.12.23
platform: olm
file: exam
exam: mixed
name: Mixed
settings: [numbering, groups, solution_detail, equivalent_question, essay_numeric]
---

# Loại đề Mixed (`mixed`)

Đề thi tốt nghiệp THPT từ năm 2025 (GDPT 2018), mọi môn trừ Tiếng Anh (Tiếng Anh là `mixed_en`). Theo `platform.md`; chỗ file này ghi khác thì theo file này.

## 1. Metadata

Front matter: `exam: mixed`, `name: Mixed` (tên trong `template.json`), `settings` là các khóa ở mục 2. Đề sinh ra ghi `exam: mixed` (platform.md mục 1).

## 2. Setting

Setting chỉ đổi trong `settings.json` của mẫu (`testmation config set <khóa> <giá trị>` hoặc skill `tm-setting`), không sửa file này.

| Khóa | Kiểu | Lựa chọn | Mặc định | Tác dụng |
|---|---|---|---|---|
| `numbering` | lựa chọn | 3: `platform`, `continuous`, `per_part` | `platform` | `platform` = `continuous`: `Câu 1` … `Câu N` xuyên qua `PHẦN 1` – `PHẦN 3`. `per_part`: mỗi `# PHẦN` bắt đầu lại từ `Câu 1`. |
| `groups` | lựa chọn | 3: `platform`, `on`, `off` | `platform` | `platform` = `on`: câu chùm `[DIV]` hoặc `[DIV][FIX]` … `[ONE]` nằm trong phần chứa các câu con của nó. `off`: tách câu độc lập, chép dữ kiện chung vào từng câu con. |
| `solution_detail` | lựa chọn | 2: `full`, `brief` | `full` | `full`: `PHẦN 1`, `PHẦN 2` có 4 dòng `✔`/`✘`; `PHẦN 3` có `**Tóm tắt:**`. `brief`: bỏ 4 dòng `✔`/`✘` ở `PHẦN 1`, `PHẦN 2`; ở `PHẦN 3` bỏ dòng `**Tóm tắt:**` và dòng dữ kiện ngay dưới nó. |
| `equivalent_question` | bật/tắt | 2: `true`, `false` | `false` | `true`: thêm khối câu hỏi tương đương (platform.md mục 5.4). `false`: không. |
| `essay_numeric` | lựa chọn | 2: `short_answer`, `skip` | `short_answer` | Câu tự luận có đáp số. `short_answer`: chuyển thành câu trả lời ngắn, đặt ở `PHẦN 3` (mục 6). `skip`: không đưa vào đề; ghi từng câu vào `report.md` (mục `Cần xem lại`, kèm chữ của đề gốc). |

Không áp dụng: `translation` (đề không có câu Tiếng Anh), `azota_answer_style`.

## 3. Cấu trúc đề

Tối đa ba phần, đúng thứ tự dưới đây, mỗi phần một tiêu đề Heading 1 viết đúng như bảng. Phần nào đề nguồn không có (ví dụ đề Lịch sử chỉ có `PHẦN I` và `PHẦN II`) thì không viết tiêu đề phần đó, không để tiêu đề phần rỗng; phần có trong đề giữ đúng tiêu đề của loại câu đó trong bảng.

| Tiêu đề phần | Loại câu | Đánh dấu đáp án |
|---|---|---|
| `# PHẦN 1: TRẮC NGHIỆM NHIỀU LỰA CHỌN` | 4 phương án, 1 đáp án đúng | `**[A]{.underline}.**` |
| `# PHẦN 2: TRẮC NGHIỆM ĐÚNG – SAI` | Câu dẫn và 4 nhận định `A.` … `D.` | `[TF]` ở tiêu đề câu; gạch chân chữ cái nhãn của mỗi nhận định đúng |
| `# PHẦN 3: TRẮC NGHIỆM TRẢ LỜI NGẮN` | Câu có đáp số | `**Trả lời:** [[...]]`, tối đa 4 ký tự số (`OLM-05`) |

- `PHẦN I`, `PHẦN II`, `PHẦN III` của đề nguồn đổi sang `PHẦN 1`, `PHẦN 2`, `PHẦN 3` (`OLM-03`); nhận định `a)` … `d)` đổi sang `A.` … `D.`.
- Đầu đề, dòng `HẾT`, dòng hướng dẫn của phần (`PHẦN I. Thí sinh trả lời từ câu 1 đến câu 18 …`): bỏ; lời dẫn nhóm câu (`Sử dụng các thông tin sau cho Câu 3 và Câu 4:`) giữ nguyên chữ, chỉ sửa số câu theo số đang dùng (platform.md mục 3.2).

## 4. Bố cục

Mỗi dòng trong các khung ```markdown của file này là một đoạn; khi viết file `.md`, cách hai đoạn bằng một dòng trống (trừ các dòng của một bảng hoặc một khối mã).

Mỗi dòng của mẫu là một đoạn; `[...]` là chỗ điền; lời giải viết ở mức `full`.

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

`brief`: bỏ 4 dòng `✔`/`✘`.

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

`brief`: bỏ 4 dòng `✔`/`✘`.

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

`brief`: bỏ dòng `**Tóm tắt:**` và dòng dữ kiện ngay dưới nó. Câu tự luận có đáp số (`essay_numeric: short_answer`) viết theo mẫu này.

### 4.4 Câu chùm

```markdown
**[DIV]**
[Lời dẫn của nhóm, nếu đề gốc có, số câu theo số đang dùng]
[Dữ kiện chung: tư liệu, ảnh, bảng số liệu]
## **Câu [STT].** [Câu con thứ nhất]
[Phương án hoặc nhận định hoặc dòng Trả lời, rồi lời giải, theo mẫu 4.1 – 4.3]
## **Câu [STT + 1].** [Câu con thứ hai]
[...]
**[ONE]**
```

Nhóm cố định thứ tự (chuỗi câu dùng kết quả của câu trước): thay `**[DIV]**` bằng `**[DIV][FIX]**`. Nhóm nằm trong phần chứa các câu con của nó. `groups: off`: không dùng khối này; mỗi câu con thành câu độc lập, chép lại dữ kiện chung ngay dưới tiêu đề câu.

### 4.5 Tư liệu văn bản

Dòng tên tư liệu, tên bảng, dòng đơn vị và dòng nguồn ở mục 4.5 – 4.6 chỉ viết khi đề gốc có, chép đúng chữ của đề gốc.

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

### 4.6 Bảng số liệu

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

### 4.7 Khối mã (Tin học)

~~~markdown
```
[Dòng mã thứ nhất]
[Dòng mã thứ hai]
```
~~~

## 5. Quy ước

- **Lời giải:** `PHẦN 1`, `PHẦN 2`: `**[HDG] Giải thích:**`, các bước làm hoặc dẫn chứng, rồi 4 dòng `✔`/`✘` theo thứ tự phương án A → D. `PHẦN 3`: `**[HDG] Giải thích:**`, `**Tóm tắt:**`, dòng dữ kiện → cần tìm, công thức và các bước, công thức chính đặt riêng một dòng `$$..$$`, thay số, chốt đáp án, lưu ý cạm bẫy. Mức: `solution_detail` (mục 2).
- **Công thức:** dùng ở mọi môn có công thức (Toán, Vật lí, Hóa học, Sinh học, Tin học …), ở mọi vị trí của đề và lời giải; không dùng ở môn không có công thức như Ngữ văn. Quy tắc đi theo nội dung, không theo tên môn: phép tính, biểu thức viết bằng `$..$` ở mọi môn. Địa lí, Lịch sử: số liệu, tỉ lệ phần trăm, năm trong đề và trong bảng viết như đề gốc, không dùng `$..$`; chỉ phép tính trong lời giải (ví dụ tính tỉ lệ, tốc độ tăng trưởng) viết bằng `$..$`. Tin học: theo ngoại lệ mã chương trình của platform.md mục 5.8.

## 6. Quy tắc riêng

- **Câu tự luận có đáp số** (`essay_numeric: short_answer`): chuyển thành câu trả lời ngắn ở `PHẦN 3`; đáp số ghi trong `**Trả lời:** [[...]]`, tối đa 4 ký tự số, dài hơn thì đổi đơn vị hoặc ghi `$(10^{x})$` trước đơn vị ở cuối câu hỏi và ghi trong `[[...]]` giá trị đã chia cho $10^{x}$ (platform.md mục 6; `OLM-05`); đơn vị ghi trong ngoặc ở cuối câu hỏi. Lời giải giữ đủ bài giải của câu tự luận, viết theo mẫu lời giải của câu trả lời ngắn (có `**Tóm tắt:**` ở mức `full`). `essay_numeric: skip`: không đưa vào đề, ghi vào `report.md` như câu dưới đây.
- Câu tự luận có đáp án không phải là số (bài nghị luận, bài chứng minh …) không chuyển thành câu trả lời ngắn và không đưa vào đề: ghi từng câu vào `report.md` (mục `Cần xem lại`, kèm chữ của đề gốc). Đề chỉ gồm những câu như vậy (ví dụ đề Ngữ văn) thì không làm được trên nền tảng này: ghi rõ điều đó trong `report.md` và trong câu trả lời cuối.

## 7. Bảng kiểm và lỗi

### 7.1 Bảng kiểm

- [ ] Mỗi tiêu đề phần có trong đề viết đúng chữ như mục 3, số Ả Rập, đúng thứ tự; không có tiêu đề phần rỗng.
- [ ] Mọi câu ở `PHẦN 2` có `[TF]` và 4 nhận định `A.` … `D.`.
- [ ] Mọi câu ở `PHẦN 3` có `**Trả lời:** [[...]]`, mỗi đáp án tối đa 4 ký tự số (`OLM-05`).
- [ ] Câu tự luận có đáp số đúng `essay_numeric` (`short_answer`: chỉ nằm ở `PHẦN 3`; `skip`: không có trong đề, đã ghi vào `report.md`); câu tự luận không có đáp số đã ghi vào `report.md`.

### 7.2 Bảng lỗi

Theo platform.md mục 7.2.
