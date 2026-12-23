# tm-tex-img: samples

Read this file on every run, before you write the `.tex` source (`SKILL.md`, section 3).

Each sample is a whole `.tex` file that compiles with pdfLaTeX and with LuaLaTeX. Start
from the one closest to the request.

Sample 1, a graph with PGFPlots ("vẽ đồ thị hàm số $y = x^2 - 2x - 3$"), saved as
`do_thi_bac_hai.tex`:

```latex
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
\usepackage{pgfplots}
\pgfplotsset{compat=1.18}
\usetikzlibrary{babel}
\begin{document}
\begin{tikzpicture}
\begin{axis}[
  width=8cm, height=7cm,
  axis lines=middle,
  xlabel={$x$}, ylabel={$y$},
  xmin=-2.5, xmax=4.5, ymin=-5, ymax=6,
  xtick=\empty, ytick=\empty,
  title={Đồ thị hàm số $y = x^2 - 2x - 3$},
]
\addplot[domain=-2:4, samples=100, thick] {x^2 - 2*x - 3};
\addplot[only marks, mark=*, mark size=1.5pt] coordinates {(-1,0) (3,0) (1,-4) (0,-3)};
\draw[dashed] (axis cs:1,0) -- (axis cs:1,-4) -- (axis cs:0,-4);
% Labels placed by hand, on the side where the curve leaves room.
% $ 1$ (with a space) because Claude Code reads a dollar sign followed by a digit as an argument.
\node[below left] at (axis cs:0,0) {$O$};
\node[below left] at (axis cs:-1,0) {$-1$};
\node[above] at (axis cs:1,0) {$ 1$};
\node[below right] at (axis cs:3,0) {$ 3$};
\node[above right] at (axis cs:0,-3) {$-3$};
\node[left] at (axis cs:0,-4) {$-4$};
\node[below right] at (axis cs:1,-4) {Đỉnh $I(1;-4)$};
\end{axis}
\end{tikzpicture}
\end{document}
```

Sample 2, a variation table with tkz-tab ("lập bảng biến thiên của hàm số"), saved as
`bang_bien_thien.tex`:

```latex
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
\usepackage{tkz-tab}
\usetikzlibrary{babel}
\begin{document}
\begin{tikzpicture}
\tkzTabInit[lgt=1.5, espcl=2.5]{$x$ / 1, $y'$ / 1, $y$ / 2}{$-\infty$, $ 1$, $+\infty$}
\tkzTabLine{, -, z, +, }
\tkzTabVar{+/ $+\infty$, -/ $-4$, +/ $+\infty$}
\node[above] at (current bounding box.north) {Bảng biến thiên của hàm số $y = x^2 - 2x - 3$};
\end{tikzpicture}
\end{document}
```

Sample 3, a geometry figure with TikZ ("vẽ tam giác ABC vuông tại A, đường cao AH"),
saved as `tam_giac_vuong.tex`:

```latex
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
\usetikzlibrary{angles, babel}
\begin{document}
\begin{tikzpicture}[scale=1.2]
\coordinate (B) at (0,0);
\coordinate (C) at (5,0);
\coordinate (A) at (1.8,2.4);
\coordinate (H) at (1.8,0);
\draw[thick] (A) -- (B) -- (C) -- cycle;
\draw (A) -- (H);
\pic[draw, angle radius=2.5mm] {right angle = B--A--C};
\pic[draw, angle radius=2.5mm] {right angle = A--H--C};
\node[above] at (A) {$A$};
\node[below left] at (B) {$B$};
\node[below right] at (C) {$C$};
\node[below] at (H) {$H$};
\node[below=6mm] at (2.5,0) {Tam giác $ABC$ vuông tại $A$, đường cao $AH$};
\end{tikzpicture}
\end{document}
```
