THE WORLD: THE NETHER (sub-theme the_nether of the built-in theme the_world) - how to use it in the TestMation plugin

The Nether theme, taken from a Template-To-Test pixel-art theme. It has
light and dark modes.

To use it: give the theme "the_world/the_nether" when you ask the agent to build a Testywhere page
(command: testywhere build --theme the_world/the_nether). This world is a sub-theme of The World
theme: the page holds all three worlds, and the student switches between them in the
"Gói giao diện" window.

To customize it: create a new theme (command: theme new <name>) or copy this folder elsewhere,
edit the files, then check it with theme check <theme folder> and install it with
theme install <theme folder>.

The theme includes:
- Quartz Fortress palette (light) and Blackstone cave and Lava palette (dark).
- Preview picture theme.png (Crimson Nylium / Netherrack block), 3D logo, covers with a Nether
  Fortress and a Nether Portal, backgrounds and result badges (dark ingot / fire rod /
  quartz).
- 20 pixel-art icons in a Nether style (blue Soul Torch, red brick fortress, Magma Eye, red book,
  Crimson note block...).
- 6 open-source fonts (SIL OFL) with full Vietnamese support: see fonts/README.txt and fonts/OFL.txt.
- 11 sound effects and a deep, warm 24-second looping Nether ambient background music.

Full guide: testywhere/docs/themes.md in the plugin folder.
