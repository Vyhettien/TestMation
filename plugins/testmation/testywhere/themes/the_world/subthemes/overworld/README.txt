THE WORLD: OVERWORLD (sub-theme overworld of the built-in theme the_world) - how to use it in the TestMation plugin

The plugin's Overworld theme, taken from a Template-To-Test pixel-art theme. It has
light and dark modes.

To use it: give the theme "the_world/overworld" when you ask the agent to build a Testywhere page
(command: testywhere build --theme the_world/overworld). This world is a sub-theme of The World
theme: the page holds all three worlds, and the student switches between them in the
"Gói giao diện" window.

To customize it: create a new theme (command: theme new <name>) or copy this folder elsewhere,
edit the files, then check it with theme check <theme folder> and install it with
theme install <theme folder>.

The theme includes:
- Overworld daytime (light) and Deepslate night (dark) palettes.
- Preview picture theme.png, grass block logo, light/dark covers, light/dark backgrounds, result
  badges (Diamond / Gold / Wooden trophy).
- Pixel-art icons of blocky-world items (workbench, glowing eye, torch, Spyglass,
  Book and Quill, Note Block, Clock...).
- Open-source fonts (SIL Open Font License 1.1) with full Vietnamese support: see fonts/README.txt
  and fonts/OFL.txt.
- 11 sound effects and cheerful background music.
- strings.json: a few page texts reworded to fit the theme.

Full guide: testywhere/docs/themes.md in the plugin folder.
