# tm-testywhere-theme: example, a green theme with a dark scheme

Read this for a worked run of making, checking and installing a theme.

The user says "làm một chủ đề màu xanh lá, có nền tối" (make a green theme with a dark scheme).

1. Make the theme:

   ```
   python "<plugin folder>/tm.py" theme new xanh-la
   ```

2. In `xanh-la/theme.json`, set these keys and keep every other key:

   ```json
   {
     "name": "Xanh lá",
     "description": "Màu xanh lá, có nền sáng và nền tối.",
     "colors": {
       "light": { "bg": "#f1f8f1", "surface": "#fbfdfb", "surface2": "#e4f2e5", "text": "#1b2e1f",
                  "muted": "#55705a", "line": "#cde3cf", "primary": "#2e7d32", "on_primary": "#ffffff" },
       "dark":  { "bg": "#0c1a10", "surface": "#142619", "surface2": "#1b3221", "text": "#e8f5e9",
                  "muted": "#9cc3a2", "line": "#2a4a32", "primary": "#66bb6a", "on_primary": "#0b2410" }
     }
   }
   ```

3. The SVG pictures in `xanh-la/images/` use the default teal colors. In each of them, replace
   `#0f766e` with `#2e7d32` (the light primary color) and replace `#2dd4bf` with `#66bb6a` (the
   dark one).
4. Check, install and list:

   ```
   python "<plugin folder>/tm.py" theme check xanh-la
   python "<plugin folder>/tm.py" theme install xanh-la
   python "<plugin folder>/tm.py" theme list
   ```

   `theme check` must say the theme is valid with "(dark scheme: yes)" ("hỗ trợ nền tối: có"), and
   `theme list` shows `xanh-la: Xanh lá` with dark scheme "yes" among the installed themes.
5. Tell the user the theme `xanh-la` is installed, where its folder is, and offer to make a Local
   Test page with it (`SKILL.md`, section 8).
