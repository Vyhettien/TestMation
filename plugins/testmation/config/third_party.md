# Third-party packages and licenses

The plugin is licensed AGPL-3.0-or-later (repository `LICENSE`). Its Python packages are
downloaded by `uv` into the user's TestMation environment during `tm-setup`; none of them is
stored in this repository.

Versions are the ones pinned in `uv.lock` (checked 2026-12-08). Licenses come
from each package's metadata unless noted otherwise.

## Runtime (installed for every user)

| Package | Version | License | Note |
|---|---|---|---|
| `pypandoc_binary` | 1.17 | MIT | Bundles the Pandoc 3.14 program, which is GPL-2.0-or-later (Pandoc project). Never declared together with `pypandoc`. |
| `panflute` | 3.0.0 | BSD-3-Clause | Pulls in `click` (BSD-3-Clause) and `pyyaml` (MIT). |
| `Pillow` | 13.0.0 | MIT-CMU | |
| `pypdfium2` | 5.15.2 | BSD-3-Clause, Apache-2.0 | Bundles the PDFium library; the package lists further dependency licenses. |

## Optional groups

| Group | Package | Version | License | Note |
|---|---|---|---|---|
| `figures` | `matplotlib` | 3.11.2 | Matplotlib license (PSF-based) | Pulls in `numpy` (BSD-3-Clause and others), `contourpy`, `cycler`, `kiwisolver` (BSD), `fonttools` (MIT), `pyparsing` (MIT), `python-dateutil` (BSD-3-Clause), `packaging` (Apache-2.0 OR BSD-2-Clause). |
| `tex` | `pytinytex` | 0.5.1 | MIT | Downloads TinyTeX and TeX packages at the user's request; those carry their own licenses. |

## Embedded in the Testywhere page

`testywhere/testywhere.html` carries this library inside the page, so the page
works with no network. Its license notice stays in the embedded code.

| Library | Version | License | Note |
|---|---|---|---|
| MathJax (`tex-svg-full` component) | 3.2.2 | Apache-2.0 | Only turns TeX into MathML; the browser draws the MathML. Includes the mhchem parser (Apache-2.0). Taken from the TTT Testywhere page. |

## Fonts in the built-in themes

The built-in themes (`testywhere/themes/`) come from the Template-To-Test (TTT) Testywhere theme
packs: `default` from `Goi_Mau`, and the three sub-themes of `the_world` from TTT's three pixel-art world packs
(`subthemes/overworld`, `subthemes/the_end` and `subthemes/the_nether`). `default` has no font. The three worlds of `the_world` ship the same six fonts
(byte-identical files). Every font is an unmodified
file whose license was read from the font's own name table (name IDs 0, 13 and 14); the full SIL
Open Font License 1.1 text with these copyright lines is in `fonts/OFL.txt` of each world of
`the_world`, which travels with the theme. A font whose license cannot be established is not shipped in
a built-in theme.

| Theme file | Font | Version | Copyright | Source | License |
|---|---|---|---|---|---|
| `testywhere/themes/the_world/subthemes/overworld/fonts/body.ttf` | Chakra Petch Regular | 1.000 | 2018 The Chakra Petch Project Authors (Cadson Demak) | https://github.com/m4rc1e/Chakra-Petch | SIL OFL 1.1 |
| `testywhere/themes/the_world/subthemes/overworld/fonts/body_bold.ttf` | Chakra Petch Bold | 1.000 | 2018 The Chakra Petch Project Authors (Cadson Demak) | https://github.com/m4rc1e/Chakra-Petch | SIL OFL 1.1 |
| `testywhere/themes/the_world/subthemes/overworld/fonts/body_italic.ttf` | Chakra Petch Italic | 1.000 | 2018 The Chakra Petch Project Authors (Cadson Demak) | https://github.com/m4rc1e/Chakra-Petch | SIL OFL 1.1 |
| `testywhere/themes/the_world/subthemes/overworld/fonts/body_bold_italic.ttf` | Chakra Petch Bold Italic | 1.000 | 2018 The Chakra Petch Project Authors (Cadson Demak) | https://github.com/m4rc1e/Chakra-Petch | SIL OFL 1.1 |
| `testywhere/themes/the_world/subthemes/overworld/fonts/heading.ttf` | VT323 Regular | 2.000 | 2011 The VT323 Project Authors (Peter Hull) | https://fonts.google.com/specimen/VT323 | SIL OFL 1.1 |
| `testywhere/themes/the_world/subthemes/overworld/fonts/mono.ttf` | JetBrains Mono Regular | 2.211 | 2020 The JetBrains Mono Project Authors | https://github.com/JetBrains/JetBrainsMono | SIL OFL 1.1 ("JetBrains Mono" is a trademark of JetBrains s.r.o.) |
| `testywhere/themes/the_world/subthemes/the_end/fonts/body.ttf` | Chakra Petch Regular | 1.000 | 2018 The Chakra Petch Project Authors (Cadson Demak) | https://github.com/m4rc1e/Chakra-Petch | SIL OFL 1.1 |
| `testywhere/themes/the_world/subthemes/the_end/fonts/body_bold.ttf` | Chakra Petch Bold | 1.000 | 2018 The Chakra Petch Project Authors (Cadson Demak) | https://github.com/m4rc1e/Chakra-Petch | SIL OFL 1.1 |
| `testywhere/themes/the_world/subthemes/the_end/fonts/body_italic.ttf` | Chakra Petch Italic | 1.000 | 2018 The Chakra Petch Project Authors (Cadson Demak) | https://github.com/m4rc1e/Chakra-Petch | SIL OFL 1.1 |
| `testywhere/themes/the_world/subthemes/the_end/fonts/body_bold_italic.ttf` | Chakra Petch Bold Italic | 1.000 | 2018 The Chakra Petch Project Authors (Cadson Demak) | https://github.com/m4rc1e/Chakra-Petch | SIL OFL 1.1 |
| `testywhere/themes/the_world/subthemes/the_end/fonts/heading.ttf` | VT323 Regular | 2.000 | 2011 The VT323 Project Authors (Peter Hull) | https://fonts.google.com/specimen/VT323 | SIL OFL 1.1 |
| `testywhere/themes/the_world/subthemes/the_end/fonts/mono.ttf` | JetBrains Mono Regular | 2.211 | 2020 The JetBrains Mono Project Authors | https://github.com/JetBrains/JetBrainsMono | SIL OFL 1.1 ("JetBrains Mono" is a trademark of JetBrains s.r.o.) |
| `testywhere/themes/the_world/subthemes/the_nether/fonts/body.ttf` | Chakra Petch Regular | 1.000 | 2018 The Chakra Petch Project Authors (Cadson Demak) | https://github.com/m4rc1e/Chakra-Petch | SIL OFL 1.1 |
| `testywhere/themes/the_world/subthemes/the_nether/fonts/body_bold.ttf` | Chakra Petch Bold | 1.000 | 2018 The Chakra Petch Project Authors (Cadson Demak) | https://github.com/m4rc1e/Chakra-Petch | SIL OFL 1.1 |
| `testywhere/themes/the_world/subthemes/the_nether/fonts/body_italic.ttf` | Chakra Petch Italic | 1.000 | 2018 The Chakra Petch Project Authors (Cadson Demak) | https://github.com/m4rc1e/Chakra-Petch | SIL OFL 1.1 |
| `testywhere/themes/the_world/subthemes/the_nether/fonts/body_bold_italic.ttf` | Chakra Petch Bold Italic | 1.000 | 2018 The Chakra Petch Project Authors (Cadson Demak) | https://github.com/m4rc1e/Chakra-Petch | SIL OFL 1.1 |
| `testywhere/themes/the_world/subthemes/the_nether/fonts/heading.ttf` | VT323 Regular | 2.000 | 2011 The VT323 Project Authors (Peter Hull) | https://fonts.google.com/specimen/VT323 | SIL OFL 1.1 |
| `testywhere/themes/the_world/subthemes/the_nether/fonts/mono.ttf` | JetBrains Mono Regular | 2.211 | 2020 The JetBrains Mono Project Authors | https://github.com/JetBrains/JetBrainsMono | SIL OFL 1.1 ("JetBrains Mono" is a trademark of JetBrains s.r.o.) |

The pictures, icons and sounds of every built-in theme are credited to Template-To-Test (`author` in
each `theme.json`); the theme notes describe the sounds as synthesized for the theme.

## Development only (never installed for users)

| Package | Version | License |
|---|---|---|
| `pytest` | 9.2.0 | MIT |

All runtime and optional packages install from prebuilt wheels on Windows for Python 3.13 and
3.15 (checked with `uv sync --frozen --no-build --all-extras`).
