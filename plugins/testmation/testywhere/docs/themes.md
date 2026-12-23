# Themes for the Testywhere page

A theme changes the **colors, fonts, background picture, pictures, icons, sounds and interface
text** of the Testywhere page, like a game's resource pack. Anyone can make
one. The format is the one of the Template-To-Test (TTT) Testywhere theme packs (`format: 1`), with
the files renamed for the plugin: `theme.json` (TTT: `pack.json`), `theme.png` (TTT: `pack.png`)
and the icon `themes` (TTT: `packs`). A pack made for TTT still works in the plugin unchanged: when
a theme has no `theme.json`, its `pack.json` is read, and the same for `pack.png` and `packs`. The
plugin adds one optional file, `strings.json`, for the text on the page.

What is different from TTT:

- **The page's own theme is chosen when the page is built.** `testywhere build` puts one theme inside
  the `.html` file, with every picture, font and sound, so the page works offline. It is the bottom
  layer of the look.
- **Theme packs over it, as in TTT.** The **Gói giao diện** button of every page (top bar; phone
  menu) opens the TTT window: add a theme `.zip` (choose it or drop it), turn packs on and off, move
  them up and down (the higher pack wins where two change the same thing), delete them, set the
  sound volume. Packs are kept in the browser (IndexedDB `testywhere-themes`) and used by every
  Testywhere page opened in it; the `.html` file is never changed. The page reads a pack with the
  rules of `theme check` (the same file names, `theme.json` or `pack.json` values, `strings.json`
  keys and limits): what is not usable is left out and listed in the pack's notes, CSS and programs
  are never used, SVG pictures are cleaned. Still run `theme check` before sharing a theme.
- **A theme never holds code or a network address**. `theme check` refuses CSS files, files
  that run, SVG pictures with code or with links outside the picture, and network addresses or HTML
  markup in `theme.json` and `strings.json` (section 9).

## 1. Using a theme

Only the theme's name is needed: "make the Testywhere page with the theme `the_world`". The agent runs
`testywhere build --theme the_world`; without `--theme`, the setting `testywhere.theme` (default
`default`) chooses the theme. For a theme with sub-themes (section 2), `<theme>/<sub-theme>` picks
one: `testywhere build --theme the_world/the_end`; the theme name alone starts with its first one.

The plugin looks for a name in two places, in this order:

| Kind | Where | Example |
|---|---|---|
| Built into the plugin | a folder in the plugin's `testywhere/themes/` | `testywhere/themes/default/`, `testywhere/themes/the_world/` |
| A user's theme | a `.zip` file in `~/.testmation/themes/` (the data folder; `TESTMATION_HOME` moves it) | `~/.testmation/themes/xanh-la.zip` |

Older versions kept the user's themes in `~/.testmation/packs/`; the plugin moves that folder to
`~/.testmation/themes/` by itself.

The name used to find a theme is the folder name of a built-in theme, or the file name of a user's
`.zip` without `.zip`. It has lowercase letters without accents, digits, `_` and `-`, starts with a
letter or digit and has at most 32 characters (`^[a-z0-9][a-z0-9_-]{0,31}$`; Windows device names
such as `con` or `nul` are not allowed). A user's theme never takes the place of a built-in theme with
the same name. The `name` inside `theme.json` is the name shown to people and may be anything.

The plugin comes with two themes, each with a light and a dark scheme:

- `default`: two sub-themes. `testmation` (TestMation, the first) is the page's own look from TTT:
  blue accents on cool grey with its study-pattern backgrounds; its `strings.json` lists **every**
  interface text the page has, with its default. `leaf` (Leaf) is TTT's sample theme: teal
  on warm paper, with every picture, icon and sound; start a new theme from a copy of it.
- `the_world` (The World): three pixel-art sub-themes, each with pixel-art icons, fonts, sounds and some interface text
  of its own: `overworld` (grass and deepslate, the first), `the_end` (End stone and the Void) and
  `the_nether` (quartz, blackstone and lava).

Names of older versions still work, and a saved choice is moved to the new name at startup:
the earlier names of The World and its worlds become `the_world`, `the_world/the_end` and
`the_world/the_nether`, `default/xanh_duong` is
`default/testmation` and `default/xanh_la` is `default/leaf`.

Each built-in theme has a `README.txt` that describes it.

Commands (run by the agent through `tm.py`):

| Command | What it does |
|---|---|
| `theme check <folder, .zip or name>` | Checks a theme and lists every reason it is refused, and notes on files it will not use |
| `theme list`, `theme new <name>`, `theme install <folder or .zip>`, `theme remove <name>` | List, create, install and remove themes |

### Themes with sub-themes

A theme may hold several looks, its **sub-themes**, that the student picks from on the page. Each
sub-theme is a whole theme of its own (its `theme.json`, pictures, icons, fonts, sounds,
`strings.json`), in the folder `subthemes/<id>/`:

```
the_world/
  theme.json        name, description, author, version, subthemes (the order)
  theme.png         the theme's picture
  README.txt
  subthemes/
    overworld/      a whole theme: theme.json, theme.png, images/, icons/, fonts/, sounds/, strings.json
    the_end/
    the_nether/
```

- The top `theme.json` holds only `format`, `name`, `description`, `author`, `version` and
  `subthemes`, the list of the ids in the order they are shown; ids it leaves out come after, by
  name. Colors, style and the other options belong to each sub-theme (`theme check` warns about
  the others and leaves them out).
- At the top only `theme.png` is used; a sub-theme without its own `theme.png` shows it. Other
  files at the top are left out with a warning.
- A sub-theme id follows the rule of a theme name (`^[a-z0-9][a-z0-9_-]{0,31}$`); a theme has at
  most 12 sub-themes.
- `theme check` checks every sub-theme and names it in each reason (`Sub-theme the_end: ...`).
- `testywhere build --theme the_world/the_end` starts the page with `the_end`; the page carries
  every sub-theme of the theme, and the student switches between them in the "Gói giao diện"
  window (the choice is kept for that page). A `.zip` with sub-themes added in that window has the
  same picker.
- The dashboard's Theme Studio shows a "Theme con" picker on the card of such a theme; Theme
  Studio starts a theme of one's own from one sub-theme (a plain theme with that sub-theme's files).

## 2. Making a theme

1. Ask the agent `theme new <name>`: it copies `testywhere/themes/default/subthemes/leaf/` with
   every interface text into a new folder. (Copying that folder by hand works too.)
2. Open `theme.json` in Notepad and change `name` (the name people see), `description`, `author` and
   the colors.
3. Replace files in `images/`, `icons/`, `sounds/` and `fonts/` with your own. **Keep each file
   name**; the extension may change (`logo.svg` may become `logo.png`).
4. Delete every file you do not want to change: that part keeps the page's default look.
5. To change text on the page, edit `strings.json` and keep only the lines you change.
6. Check the theme: `theme check <folder>`. Fix every refusal; read the notes.
7. Install it (`theme install <folder>`), then ask for the page with the theme's name.

To share a theme, zip what is **inside** the theme folder (`theme.json`, `images`, ...): in Windows 11,
select everything, right-click, **Compress to → ZIP file**. Zipping the theme folder itself also works,
as long as the `.zip` holds one `theme.json`.

### What is in a theme

```
xanh-la/              (or the content of xanh-la.zip)
├─ theme.json         required: name, colors, options
├─ theme.png          the theme's picture (square, about 128 px)
├─ strings.json       optional (plugin only): text on the page
├─ images/            background, logo, cover, result pictures
├─ icons/             button icons
├─ fonts/             fonts
└─ sounds/            sound effects and background music
```

`theme.png` (or another picture extension of section 4, such as `theme.svg`; `pack.png` in a TTT
pack) is the theme's picture; the plugin keeps it with the theme and the dashboard shows it.

File names are matched without regard to case (`Images/Logo.PNG` is `images/logo.png`). `.txt` and
`.md` files (such as `README.txt`) are notes for people and are skipped, as are files the system adds (`Thumbs.db`,
`desktop.ini`, files and folders whose name starts with `.`, `__MACOSX/`); in a theme folder, files
and folders whose name starts with `.` (such as `.git/`) also do not count toward the limits of
section 9. A file with a wrong name,
in a wrong folder or with an extension its folder does not take is not used: `theme check` passes and
lists it in a note ("Not used: …"). When two files fill the same place (`logo.png` and `logo.svg`),
the first in alphabetical order is used and the other is listed in a note.

## 3. `theme.json`

A full example (delete any part you do not need):

```json
{
  "format": 1,
  "name": "Xanh lá",
  "description": "One line about the theme.",
  "author": "Your name",
  "version": "1.0",
  "colors": {
    "light": { "bg": "#f3f1e7", "surface": "#fbfaf4", "text": "#24332b", "primary": "#0f766e" },
    "dark":  { "bg": "#101613", "surface": "#18211c", "text": "#eef5ef", "primary": "#2dd4bf" }
  },
  "style": { "radius": 18, "font_size": 18, "font_size_mobile": 16 },
  "fonts": { "variable": false },
  "background": { "opacity_light": 0.55, "opacity_dark": 0.45, "animate": true, "fit": "cover", "blur": 0 },
  "icons": { "tint": true },
  "result": { "high": 8, "mid": 5 },
  "sounds": { "time_warning_at": [300, 60], "volume": { "click": 0.6, "music": 0.5 } }
}
```

JSON syntax: names and text go in double quotes `"…"`, items are separated by commas, the last item
of a block has **no** comma, and `//` comments are not allowed. For a comment, use a key that starts
with an underscore, for example `"_note": "main color"`; such keys are skipped everywhere.

### About the theme

| Key | Meaning |
|---|---|
| `format` | Version of the theme format: `1`. Any other value refuses the theme. Left out, it is read as `1` with a note. |
| `name` | The name people see, at most 60 characters. Left out, the folder or `.zip` name is used. |
| `description`, `author`, `version` | Shown with the theme; optional. At most 240, 60 and 20 characters. |

Longer text is shortened, with a note.

### Colors: `colors.light` and `colors.dark`

`colors.light` is the color set of the light scheme, `colors.dark` the one of the dark scheme.
**A theme supports the dark scheme when it has `colors.dark`** (with at least one valid color): the
page then shows the light/dark button; without it, the button is hidden. Keep `dark` a dark
background with light text and `light` the opposite, because some details (code boxes, alerts)
follow the scheme.

A color is written `#rrggbb`, `#rgb` (also with alpha: `#rgba`, `#rrggbbaa`), `rgb(…)`, `rgba(…)`,
`hsl(…)`, `hsla(…)` or an English CSS color name (`teal`). Any other value is left out, with a note.

| Key | Used for |
|---|---|
| `bg` | Page background |
| `surface` | Cards, the top bar, secondary buttons |
| `surface2` | Input boxes, answer options, sunken areas in a card |
| `text` | Main text |
| `muted` | Secondary text, captions |
| `line` | Borders |
| `primary` | Main color: main buttons, switches, highlighted borders |
| `on_primary` | Text on the main color |
| `primary_soft` | Light tint of the main color (labels, selected areas) |
| `primary_ink` | Text on `primary_soft` |
| `accent` | Second highlight color (default: `primary`) |
| `pick`, `on_pick`, `pick_soft` | The answer option being chosen |
| `ok`, `ok_soft` | Right |
| `bad`, `bad_soft` | Wrong |
| `part`, `part_soft` | Partly right; part headings |

Without the `…_soft` colors, `primary_ink` and `accent`, the page mixes them from the matching main
color, so a small theme needs only `bg`, `surface`, `surface2`, `text`, `muted`, `line` and `primary`.
`_` and `-` are the same in color keys (`on_primary` or `on-primary`).

### Style: `style`

| Key | Meaning | Range |
|---|---|---|
| `radius` | Corner rounding of cards (px) | 0 – 40 |
| `font_size` | Base font size on a computer (px) | 12 – 26 |
| `font_size_mobile` | Base font size in the phone layout (px) | 12 – 24 |

### Background picture: `background`

| Key | Meaning |
|---|---|
| `opacity_light`, `opacity_dark` | How strong the background picture is in each scheme, from 0 (hidden) to 1 (full) |
| `animate` | `true`: the background drifts slowly. `false`: it stays still |
| `fit` | `"cover"` fills the page, `"contain"` shows the whole picture, `"tile"` repeats it |
| `blur` | Blurs the background picture (px), 0 – 40 |

### Other options

| Key | Meaning |
|---|---|
| `fonts.variable` | `true` when `fonts/body` is a variable font (one file with every weight) |
| `icons.tint` | `true` (default): icons take the text color, which suits one-color icons. `false`: icons keep their own colors |
| `result.high`, `result.mid` | Score thresholds (out of 10) for the result picture and sound. Default: `high` from 8, `mid` from 5, `low` below 5 |
| `sounds.time_warning_at` | Seconds left at which the warning sound plays (at most 6 values, 1 – 86400). Default `[300, 60]` |
| `sounds.volume` | Volume of each sound, from 0 to 1, by the sound names of section 7 |

A number outside its range is moved into the range, and a value of the wrong kind (text where a
number is expected) is left out; both with a note. An option the page does not know is left out with
a note.

## 4. Pictures: folder `images`

Extensions: `png`, `jpg`, `jpeg`, `webp`, `gif`, `svg`, `avif`.

| File name | Where it shows | Hint |
|---|---|---|
| `background` | Background of the whole page | 1920 × 1080, a light pattern |
| `logo` | Next to the exam name in the top bar | Square or wide, shown 28 px high |
| `cover` | Top of the settings screen, above the exam name | About 4 : 1, at most 230 px high |
| `result_high` | Result screen, high score | Square, shown about 92 px high |
| `result_mid` | Result screen, middle score | as above |
| `result_low` | Result screen, low score | as above |
| `result` | Used when one of the three above is missing | as above |

Every picture may have a version for one scheme: add `_light` or `_dark` to the name
(`background_light.png`, `background_dark.png`, `logo_dark.svg`, …). The page uses the scheme's own
version when there is one, and the plain one otherwise.

## 5. Icons: folder `icons`

Same extensions as pictures; a square 24 × 24 `svg` is best. `testywhere/themes/default/subthemes/leaf/icons/` holds every
default icon to edit.

| File name | Used for |
|---|---|
| `search` | Search a question |
| `home` | Back to the settings screen |
| `reset` | Start the test again |
| `retry` | Practise the wrong questions again |
| `keyboard` | Keyboard shortcuts |
| `bulb` | Detailed solutions |
| `menu` | Menu button on a phone |
| `grid` | Question list |
| `eye` | Preview questions |
| `shuffle` | Draw a random sub-test |
| `moon`, `sun` | Switch light / dark scheme |
| `phone`, `desktop` | Switch phone / computer layout |
| `passage` | Open the reading passage |
| `play` | Continue the test |
| `clock` | Time spent, on the result screen |
| `themes` | TTT's theme button (`packs` in a TTT pack); accepted, but the plugin's page has no such button |
| `sound_on`, `sound_off` | Sound on / off button |

## 6. Fonts: folder `fonts`

Extensions: `woff2`, `woff`, `ttf`, `otf`.

| File name | Used for |
|---|---|
| `body` | Main font of the whole page |
| `body_bold` | Bold of the main font; without it the browser makes the font bold |
| `body_italic`, `body_bold_italic` | Italic, bold italic |
| `heading` | Exam name and headings |
| `mono` | Code |

Formulas keep the page's math font. Only put fonts in a theme that you may share, keep their license
with them (for example an `OFL.txt` in `fonts/`), and choose fonts with every Vietnamese letter.

## 7. Sounds: folder `sounds`

Extensions: `mp3`, `ogg`, `wav`, `m4a`, `aac`, `opus`, `webm`, `flac`. Effects should last under a
second. When a theme has sounds, the page shows a sound on/off button.

| File name | Plays when |
|---|---|
| `click` | Any button is pressed |
| `select` | An answer option is chosen (`click` when missing) |
| `correct` | A right answer in Practice mode |
| `wrong` | A wrong answer in Practice mode |
| `start` | The test starts |
| `submit` | The test is handed in, or Summary is pressed in Practice mode |
| `result_high`, `result_mid`, `result_low` | The result shows, by score |
| `result` | Used when one of the three above is missing |
| `time_warning` | The clock reaches a value of `sounds.time_warning_at` |
| `music` | Background music, looping during the test, stopping at the result |

One press plays one sound: right / wrong replaces the choice sound, start / submit replaces the click.

## 8. Text on the page: `strings.json`

`strings.json` is optional and only the plugin reads it. It is one `{ … }` block of
`"key": "text"` lines; `testywhere/themes/default/subthemes/testmation/strings.json` lists every key with its default text. Keep only
the lines you change, for example:

```json
{
  "_note": "Only the text I change; the rest comes from the default theme.",
  "setup.start": "Vào thi",
  "test.answered": "Xong {done}/{total} câu",
  "result.excellent": "Tuyệt vời 🌙"
}
```

- Words in braces, such as `{done}` and `{total}`, are where the page puts numbers: keep exactly the
  ones of the default text.
- Text is plain text: no HTML tags, no addresses.
- A key the page does not have, an empty text, a text over 500 characters, or a text whose braces do
  not match the default is left out, with a note.
- A key that starts with `_` is a comment.

### The page in English: `strings.en.json`

The page's buttons and messages can be in English: `testywhere build --language en`, or the setting
`testywhere.language` set to `en` (the dashboard has it under Settings). The exam text stays as it was
written. An English page takes every text from
`testywhere/themes/default/subthemes/testmation/strings.en.json` and leaves out the theme's
Vietnamese `strings.json`; a theme changes English text with its own `strings.en.json`, written and
checked like `strings.json` (same keys, same braces). The sub-themes of `the_world` have one each.

## 9. What `theme check` refuses

A refused theme cannot be used or installed; `theme check` lists every reason. A theme is refused when:

- there is no `theme.json` (nor a TTT `theme.json`), or it has another name such as `theme.json.txt`,
  or `theme.json` has a
  syntax error (also `NaN` or `Infinity`, which are not JSON), is not a `{ … }` block, or is not UTF-8
  text; the same for `strings.json`;
- `format` is not `1`;
- it holds a CSS file (`.css`, `.scss`, `.sass`, `.less`) or a file that runs (`.js`, `.html`,
  `.exe`, `.bat`, `.ps1`, `.py`, `.sh`, `.pif`, `.command`, `.mht`, `.xsl`, `.jnlp`, `.desktop`, an
  Office file with macros such as `.docm` or `.xlam`, …), wherever it is in the theme, also in a
  `__MACOSX` folder;
- an `svg` picture holds code (`<script>`, an `on…` attribute such as `onclick`, a `javascript:`
  address, `<foreignObject>`, an animation of a link, a `<!DOCTYPE>`) or links outside itself (an
  `href`, `url(…)` or `image-set(…)` that does not start with `#`, `@import`, a
  `<?xml-stylesheet …?>` line, or any other network address anywhere in the file, even in a comment
  or its metadata, and also when written with CSS escapes such as `u\72l(` or `https\3a\2f\2f`); a
  picture may point inside itself (`url(#gradient)`, `href="#shape"`) and embed a `png`, `jpeg`,
  `gif`, `webp` or `avif` picture as a `data:` address, and in `url(…)` also a font (`data:font/…`,
  as drawing programs write in `@font-face`). XML namespace declarations
  (`xmlns="http://www.w3.org/2000/svg"`) are not links;
- `theme.json` or `strings.json` has a network address (`https://…`, `www.…`, `mailto:…`, `//host.vn`,
  `//host/path`, a network share `\\server\share`, an IP address such as `192.168.1.10`) or HTML
  markup, in any text, comment or color; a four-part number in `version` (`1.0.0.1`) is a version,
  not an address;
- it breaks a limit: the `.zip` file over **80 MB**, one file over **40 MB**, over **600** files, or
  over **120 MB** in all once unpacked;
- the `.zip` file is damaged, password-protected, holds a link instead of a file, holds two entries
  with the same name, or has a path that leads outside the theme (`../`, `C:/…`);
- it has nothing usable: no color or style in `theme.json` and no file the page uses.

Everything else is a note, not a refusal (as in TTT): files with a wrong name or place, a second
file for the same place, an `svg` picture that cannot be read (it is left out), invalid colors,
numbers out of range, unknown options and unusable lines of `strings.json`.

## 10. Troubleshooting

| What you see | Usual cause |
|---|---|
| "There is no theme.json in the theme" | `theme.json` is missing, or has another name such as `theme.json.txt` |
| "theme.json has a syntax error" | A missing double quote, a comma after the last item of a block, or a `//` comment |
| A picture does not change | Wrong file name or folder: read the "Not used" notes of `theme check` |
| Changing `light` colors does nothing | The page is in the dark scheme and the theme has no `colors.dark` for that color |
| Icons become one-color blocks | Many-colored icons with `icons.tint` set to `true`: set it to `false` |
| "The .zip file is damaged" | The download did not finish, or the file was edited by hand: zip the theme folder again |
| "The SVG picture … holds code" or "links outside itself" | Export the picture again from a drawing program as a plain SVG, without scripts or linked files |
| "… has a network address" | Remove web addresses from `theme.json` and `strings.json`, including comments |
| No sound | The sound is off (speaker button) |
