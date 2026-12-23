# tm-testywhere-theme: edit the theme

Read this before you change the colors, dark scheme, fonts, pictures, icons, sounds or text
of a theme folder (`SKILL.md`, section 4).

The new folder holds every part of the default theme. Change only what the user asked for.
Deleting a file, or a key of `theme.json`, keeps the page's default look for that part. Keep
`theme.json` and `strings.json` valid JSON: text in double quotes, no comma after the last item
of a block, no `//` comments (a key that starts with `_`, such as `"_note"`, is a comment).
Section numbers below are those of `<plugin folder>/testywhere/docs/themes.md`.

## Colors

Colors are in `theme.json` (docs section 3): `colors.light` is the light scheme, `colors.dark`
the dark scheme. Write each color as `#rrggbb`. Change at least `bg` (page), `surface` (cards),
`surface2` (input boxes, options), `text`, `muted`, `line` and `primary` (main buttons), with
`on_primary` (text on the main color) readable on `primary`; the page mixes the other shades from
them. A theme supports the dark scheme when its `theme.json` has `colors.dark`: the page then shows
the light/dark button. For a light-only theme, delete `colors.dark`. Keep the dark scheme a dark
background with light text and the light scheme the opposite. Also set `name` (the name people
see, any text) and `description`; `style`, `background`, `icons`, `result` and `sounds` hold the
other options (corner rounding, font size, how the background picture shows, ...).

## Fonts

Fonts go into `fonts/` (docs section 6) as `woff2`, `woff`, `ttf` or `otf`, named by their use:
`fonts/body.woff2` (main font), `body_bold`, `body_italic`, `body_bold_italic`, `heading`,
`mono`. Use only a font file the user gives you or points to, whose license lets it be shared
(fonts that come with Windows usually do not): ask the user when you are not sure. Keep the
license file with it (for example an `OFL.txt` file in `fonts/`) and choose a font with every
Vietnamese letter. Never point to a font on the web.

## Pictures and icons

Pictures go into `images/` and icons into `icons/` (docs sections 4 and 5), as `png`, `jpg`,
`jpeg`, `webp`, `gif`, `svg` or `avif`. Keep each file name; only the extension may change
(`images/logo.svg` may become `images/logo.png`). The places are fixed: `images/background.png`
(the page background, about 1920 × 1080), `images/logo.svg`, `images/cover.png`,
`images/result_high.png`, `images/result_mid.png`, `images/result_low.png`, and icons such as
`icons/home.svg` (24 × 24). Add `_light` or `_dark` to a picture name for a version of one scheme
(`images/background_dark.svg`); the page uses the scheme's own version when there is one, so
the default theme's `images/background_light.svg` and `images/background_dark.svg` win over a new
`images/background.png`: replace or delete them. An SVG picture is text: you may change its colors, or draw a
simple one yourself, as long as it holds no code and no link outside itself (see the Rules of `SKILL.md`). With
`icons.tint` set to `true`, icons take the text color; set it to `false` for many-colored icons.
`theme.png` is the theme's own picture.

## Sounds

Sounds go into `sounds/` (docs section 7) as `mp3`, `ogg`, `wav`, `m4a`, `aac`, `opus`, `webm`
or `flac`, named by when they play: `sounds/click.wav`, `select`, `correct`, `wrong`, `start`,
`submit`, `result_high`, `result_mid`, `result_low`, `time_warning`, `sounds/music.mp3`. The
copied default sounds may stay; add only sound files the user gives you. A theme without sound files plays no sound, and the page
then shows no sound button. Volumes are in `sounds.volume` of `theme.json`.

## Interface text

The text on the page is in `strings.json` (docs section 8). The copy holds every key with its
default text; keep only the lines you change. Words in braces, such as `{done}` and `{total}`,
are where the page puts numbers: keep exactly the ones of the default text. Text is plain text:
no HTML tags, no addresses.
