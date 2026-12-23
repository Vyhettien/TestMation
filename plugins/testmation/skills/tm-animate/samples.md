# tm-animate: samples

Read this file before you write a frame source (`SKILL.md`, section 4).

Each sample is a whole source file for `animate`. Start from the one closest to the
request.

Sample 1, TeX: a point moving on a circle ("cho điểm M chạy trên đường tròn"), saved as
`diem_M_tren_duong_tron.tex` and made with
`python "<plugin folder>/tm.py" animate "<folder>/diem_M_tren_duong_tron.tex" --frames 36 --fps 12`:

```latex
\providecommand{\tmframe}{1}
\providecommand{\tmframes}{1}
\documentclass[border=4pt]{standalone}
\usepackage{iftex}
\ifPDFTeX
  \usepackage[T5]{fontenc}
  \usepackage[utf8]{inputenc}
\else
  \usepackage{fontspec}
\fi
\usepackage[vietnamese]{babel}
\usepackage{amsmath}
\usepackage{tikz}
\usetikzlibrary{babel}
\begin{document}
\begin{tikzpicture}
% The same frame for every picture, so nothing jumps.
\path[use as bounding box] (-3.2,-2.8) rectangle (3.2,3.3);
% One full turn over all frames; the last frame stops just before the first.
\pgfmathsetmacro{\goc}{360*(\tmframe-1)/\tmframes}
\draw[->] (-2.7,0) -- (2.7,0) node[below] {$x$};
\draw[->] (0,-2.6) -- (0,2.6) node[left] {$y$};
\draw[thick] (0,0) circle (2);
\node[below left] at (0,0) {$O$};
\draw[red, thick] (0,0) -- (\goc:2);
\fill[red] (\goc:2) circle (2pt);
\node[red, fill=white, inner sep=1pt] at (\goc:2.4) {$M$};
\node at (0,3) {Điểm $M$ chạy trên đường tròn $(O)$};
\end{tikzpicture}
\end{document}
```

Sample 2, Matplotlib: a tangent line moving along a parabola ("tiếp tuyến chạy trên
parabol"), saved as `tiep_tuyen_parabol.py` and made with
`python "<plugin folder>/tm.py" animate "<folder>/tiep_tuyen_parabol.py" --frames 30`:

```python
import os

import matplotlib.pyplot as plt
import numpy as np

frame = int(os.environ.get("TM_FRAME", "1"))
frames = int(os.environ.get("TM_FRAMES", "1"))
# M moves from x = -2 at frame 1 to x = 2 at the last frame.
t = -2 + 4 * (frame - 1) / max(frames - 1, 1)

x = np.linspace(-2.5, 2.5, 200)
fig, ax = plt.subplots(figsize=(6.4, 4.8))
ax.plot(x, x**2, color="black", label="Parabol $y = x^2$")
ax.plot(x, 2 * t * (x - t) + t**2, color="tab:red", linestyle="--", label="Tiếp tuyến tại $M$")
ax.plot([t], [t**2], "o", color="tab:red")
ax.annotate("$M$", (t, t**2), textcoords="offset points", xytext=(8, -14))
# Fixed limits and labels: every frame has the same size.
ax.set_xlim(-2.5, 2.5)
ax.set_ylim(-1, 6.5)
ax.set_title("Tiếp tuyến của parabol tại điểm M")
ax.legend(loc="upper center")
ax.grid(True, linestyle=":")
```
