# tm-plot: samples

Read this file on every run, before you write the `.py` source (`SKILL.md`, section 3).

Each sample is a whole `.py` file. Start from the one closest to the request.

Sample 1, a bar chart from a table ("vẽ biểu đồ cột từ bảng số liệu này"), saved as
`bieu_do_cot_hoc_sinh.py`:

```python
import matplotlib.pyplot as plt

lop = ["12A1", "12A2", "12A3", "12A4", "12A5"]
hoc_sinh_gioi = [18, 12, 15, 9, 21]

fig, ax = plt.subplots(figsize=(6.4, 4.8))
cot = ax.bar(lop, hoc_sinh_gioi, color="0.55", edgecolor="black", width=0.6)
ax.bar_label(cot, padding=3)
ax.set_title("Số học sinh giỏi của các lớp khối 12")
ax.set_xlabel("Lớp")
ax.set_ylabel("Số học sinh")
ax.set_ylim(0, 25)
ax.spines[["top", "right"]].set_visible(False)
```

Sample 2, a line chart with two series ("vẽ biểu đồ đường nhiệt độ các tháng"), saved as
`bieu_do_nhiet_do.py`:

```python
import matplotlib.pyplot as plt

thang = list(range(1, 13))
ha_noi = [16.4, 17.0, 20.2, 23.7, 27.3, 28.8, 28.9, 28.2, 27.2, 24.6, 21.4, 18.2]
tp_hcm = [25.8, 26.7, 27.9, 28.9, 28.3, 27.5, 27.1, 27.1, 26.8, 26.7, 26.4, 25.7]

fig, ax = plt.subplots(figsize=(6.4, 4.8))
ax.plot(thang, ha_noi, marker="o", color="black", label="Hà Nội")
ax.plot(thang, tp_hcm, marker="s", linestyle="--", color="black", label="TP. Hồ Chí Minh")
ax.set_title("Nhiệt độ trung bình các tháng trong năm")
ax.set_xlabel("Tháng")
ax.set_ylabel("Nhiệt độ (°C)")
ax.set_xticks(thang)
ax.grid(True, linestyle=":")
ax.legend()
```
