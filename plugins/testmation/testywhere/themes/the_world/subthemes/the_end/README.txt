THE WORLD: THE END (sub-theme the_end of the built-in theme the_world) - how to use it in the TestMation plugin

The End theme, taken from a Template-To-Test pixel-art theme. It has light
and dark modes.

To use it: give the theme "the_world/the_end" when you ask the agent to build a Testywhere page
(command: testywhere build --theme the_world/the_end). This world is a sub-theme of The World
theme: the page holds all three worlds, and the student switches between them in the
"Gói giao diện" window.

To customize it: create a new theme (command: theme new <name>) or copy this folder elsewhere,
edit the files, then check it with theme check <theme folder> and install it with
theme install <theme folder>.

The theme includes:
- End City and End Stone palette in soft cream (light), The Void and Obsidian Pillar palette (dark).
- Preview picture theme.png (portal frame with a glowing eye), 3D logo, covers with a purple
  city and obsidian pillars, backgrounds and result badges (dark egg /
  glowing eye / teal pearl).
- 20 pixel-art icons in a The End style (glowing End Rod, Purpur tower, End Crystal, purple
  enchanted book, Purpur note block...).
- 6 open-source fonts (SIL OFL) with full Vietnamese support: see fonts/README.txt and fonts/OFL.txt.
- 11 sound effects and a mystical, spacey 24-second looping background music.

Full guide: testywhere/docs/themes.md in the plugin folder.
